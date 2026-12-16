"""One-use, host-bound process and connected TCP imports for Flow 0.5."""
from pathlib import Path
import re
import select
import socket
import subprocess
import threading
import time

from ailig.canonical import canonical_bytes, canonical_hash

KINDS = ("process", "network")
FAILURES = ("timeout", "cancelled", "revoked", "consumed", "io_error", "short_reply", "terminated")


def _unsigned(n, maximum=2**64-1):
    if type(n) is not int or not 0 <= n <= maximum:
        raise ValueError("invalid resource integer")
    return n


def binding(kind, capability, request=None):
    if kind not in KINDS or type(capability) is not str or not re.fullmatch("[a-z][a-z0-9_]{0,47}",capability):
        raise ValueError("invalid resource binding")
    if kind == "network":
        _unsigned(request)
    elif request is not None:
        raise ValueError("process accepts no guest input")
    body = dict(schema="ailig.resource/0.5", kind=kind, capability=capability,
                request=request, result="u64")
    return dict(kind=kind,artifact=dict(body,artifact_sha256=canonical_hash(body)),arguments=[])


def validate(item):
    a = item["artifact"]
    if type(a) is not dict or canonical_bytes(item) != canonical_bytes(
            binding(item["kind"],a.get("capability"),a.get("request"))):
        raise ValueError("invalid resource contract")


def _receipt(artifact, value, error):
    if error is None:
        _unsigned(value, 0xffffffff if artifact["kind"]=="process" else 2**64-1)
    elif error not in FAILURES or value is not None:
        raise ValueError("invalid resource outcome")
    if ((error == "terminated" and artifact["kind"] != "process") or
            (error == "short_reply" and artifact["kind"] != "network")):
        raise ValueError("failure incompatible with resource")
    body = dict(schema="ailig.resource-receipt/0.5",artifact_sha256=artifact["artifact_sha256"],
                arguments=[],value=value,error=error,status="failed" if error else "succeeded")
    return dict(body,receipt_sha256=canonical_hash(body))


def validate_receipt(artifact, receipt):
    if type(receipt) is not dict or canonical_bytes(receipt) != canonical_bytes(_receipt(artifact,receipt.get("value"),receipt.get("error"))):
        raise ValueError("resource receipt mismatch")


class _Stop(Exception):
    pass


class _Once:
    def __init__(self, item, timeout_ms):
        validate(item)
        if item["kind"] != self.kind or not _unsigned(timeout_ms,60000):
            raise ValueError("wrong provider or timeout")
        self._artifact = item["artifact"]["artifact_sha256"]
        self._timeout = timeout_ms*1000000
        self._lock = threading.Lock()
        self._revoked = threading.Event()
        self._used = False

    def revoke(self):
        self._revoked.set()
        with self._lock:
            if not self._used:
                self._dispose()
                self._used = True

    def _dispose(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.revoke()

    def execute(self, item, deadline, cancel):
        validate(item)
        a = item["artifact"]
        if a["artifact_sha256"] != self._artifact:
            raise PermissionError("different resource grant")
        with self._lock:
            if self._revoked.is_set():
                return _receipt(a,None,"revoked")
            if self._used:
                return _receipt(a,None,"consumed")
            self._used = True
        end = min(deadline,time.monotonic_ns()+self._timeout)

        def budget():
            if self._revoked.is_set():
                raise _Stop("revoked")
            if cancel is not None and cancel.is_set():
                raise _Stop("cancelled")
            left = end-time.monotonic_ns()
            if left <= 0:
                raise _Stop("timeout")
            return min(0.02,left/1e9)

        try:
            budget()
            value = self._run(a,budget)
            budget()
            return _receipt(a,value,None)
        except _Stop as exc:
            return _receipt(a,None,str(exc))
        except (OSError,subprocess.SubprocessError):
            return _receipt(a,None,"io_error")
        finally:
            self._dispose()


class Process(_Once):
    """Host chooses a trusted, non-spawning executable and a fixed argument tuple."""
    kind = "process"

    def __init__(self,item,argv,*,cwd,timeout_ms=5000):
        super().__init__(item,timeout_ms)
        if (type(argv) is not tuple or not 1 <= len(argv) <= 32
                or any(type(s) is not str or len(s)>4096 or "\0" in s for s in argv)
                or not Path(argv[0]).is_absolute() or not Path(cwd).is_absolute()
                or Path(argv[0]).suffix.lower() in (".bat",".cmd")):
            raise ValueError("explicit host command required")
        self._argv,self._cwd = argv,Path(cwd)

    def _run(self,a,budget):
        with subprocess.Popen(self._argv,cwd=self._cwd,env={},shell=False,close_fds=True,
                              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as child:
            try:
                while True:
                    try:
                        status = child.wait(timeout=budget())
                        if status < 0:
                            raise _Stop("terminated")
                        return status
                    except subprocess.TimeoutExpired:
                        continue
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait()


class Network(_Once):
    """Take ownership of a connected TCP socket. One big-endian u64 each way."""
    kind = "network"

    def __init__(self,item,stream,*,timeout_ms=5000):
        super().__init__(item,timeout_ms)
        if (type(stream) is not socket.socket or stream.family not in (socket.AF_INET,socket.AF_INET6)
                or stream.getsockopt(socket.SOL_SOCKET,socket.SO_TYPE) != socket.SOCK_STREAM):
            raise ValueError("TCP socket required")
        stream.getpeername()
        self._stream = socket.socket(stream.family,stream.type,stream.proto,fileno=stream.detach())

    def _dispose(self):
        self._stream.close()

    def _run(self,a,budget):
        stream = self._stream
        stream.setblocking(False)
        outgoing = a["request"].to_bytes(8,"big")
        answer = bytearray()
        while len(answer)<8:
            read,write,_ = select.select([] if outgoing else [stream],
                                         [stream] if outgoing else [],[],budget())
            budget()
            try:
                if write:
                    n = stream.send(outgoing)
                    if not n:
                        raise _Stop("io_error")
                    outgoing = outgoing[n:]
                elif read:
                    chunk = stream.recv(8-len(answer))
                    if not chunk:
                        raise _Stop("short_reply")
                    answer.extend(chunk)
            except BlockingIOError:
                continue
        return int.from_bytes(answer,"big")


def connected_pair():
    """Loopback fixture with no externally reachable listener."""
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.settimeout(5)
        listener.bind(("127.0.0.1",0))
        listener.listen(1)
        client = socket.create_connection(listener.getsockname(),timeout=5)
        try:
            peer,address = listener.accept()
            if address != client.getsockname():
                peer.close()
                raise OSError("unexpected test connection")
            peer.settimeout(5)
            return client,peer
        except BaseException:
            client.close()
            raise


def smoke(examples, binary=None):
    from ailig import g_flow_0_5 as source, hosted_flow_0_4 as flow
    import sys
    import tempfile
    job = binding("process","fixture")
    channel = binding("network","fixture",40)
    text = (examples/"m7_resources.flow").read_text()
    program = source.compile(text,dict(job=job,channel=channel))
    with tempfile.TemporaryDirectory() as tmp:
        db = flow.Journal(Path(tmp)/"charges.db",2)
        client,peer = connected_pair()
        with client,peer,Network(channel,client) as network, Process(
                job,(sys.executable,"-I","-S","-c","pass"),cwd=tmp) as process:
            peer.sendall((41).to_bytes(8,"big"))
            providers = dict(job=process,channel=network)
            if binary is None:
                result = db.execute(program,providers,"sample",timeout_ms=15000)
            else:
                from ailig import flow_verified_0_5 as verified
                result = verified.execute(text,program["imports"],providers,journal=db,
                    session="sample",binary=binary,approved_sha256=canonical_hash(program),timeout_ms=15000)
            request = peer.makefile("rb")
            with request:
                if request.read(8) != (40).to_bytes(8,"big"):
                    raise RuntimeError("wrong request")
        if flow.replay(program,result)["value"] != 42 or result["status"] != "succeeded":
            raise RuntimeError("resource smoke failed")
        return dict(status="passed",value=42)


if __name__ == "__main__":
    import json
    from ailig.hosted_resources_0_5 import smoke as installed_smoke
    prefix = Path(__file__).resolve().parents[1]
    print(json.dumps(installed_smoke(prefix/"examples",prefix/"bin/ailig")))
