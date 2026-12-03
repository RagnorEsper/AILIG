"""Owned persistent provider for one operator-approved create-new intent.

Register only ApprovedCreateHandle.execute as a guest tool. The operator
constructor/configuration is a separate trusted control plane, not a guest API.
"""
import copy
import json
from pathlib import Path
import queue
import subprocess
import tempfile
import threading

from ailig import hosted_create_0_4 as create
from ailig.canonical import canonical_bytes
from ailig.hosted_clock_0_4 import _exact, _hex

MAX_REQUEST=4096
MAX_RESPONSE=4_194_304+4096


def validate_policy(a):
    create.validate_artifact(a)
    limits=a['limits']
    for key,maximum in (('max_call_depth',16),('max_operations',10_000),('max_trace_entries',256),
                        ('max_argument_bytes',65_536),('max_live_value_bytes',65_536)):
        if limits[key]>maximum: raise ValueError('create provider execution budget exceeds policy')
    if limits['max_trace_entries']*limits['max_live_value_bytes']>1_048_576 or a['target']['max_bytes']>65_536:
        raise ValueError('create provider capacity exceeds policy')


def _receive(process,responses,stopped):
    try:
        while not stopped.is_set():
            line=process.stdout.readline(MAX_RESPONSE+2)
            if not line: break
            if len(line)>MAX_RESPONSE+1 or not line.endswith(b'\n'): break
            value=json.loads(line)
            while not stopped.is_set():
                try: responses.put(value,timeout=0.1);break
                except queue.Full: pass
    except (ValueError,OSError,RecursionError):
        pass
    finally:
        while not stopped.is_set():
            try: responses.put(None,timeout=0.1);break
            except queue.Full: pass
        try:process.stdout.close()
        except OSError:pass


class ApprovedCreateHandle:
    """Guest callable: execute the already frozen approval; no arguments to rebind."""
    __slots__=('_invoke',)
    def __init__(self,invoke): self._invoke=invoke
    def execute(self): return self._invoke()


class OperatorCreateProvider:
    """Trusted control plane. Never expose this constructor as a model tool.

    One approval, one issuer, bounded requests, no implicit restart/reapproval.
    Revocation does not take the request lock and kills only this owned process.
    """
    def __init__(self,a,arguments,*,capability,root,private_state,binary,session,nonce,
                 approved_intent_sha256,ttl_ms=60_000,max_requests=64,
                 request_timeout_ms=5000,startup_timeout_ms=10_000):
        a,arguments=copy.deepcopy((a,arguments))
        validate_policy(a)
        if (not _hex(session,32) or not _hex(nonce,32) or not _hex(approved_intent_sha256,64)
                or capability!=a['target']['capability'] or not all(Path(p).is_absolute() for p in (root,private_state,binary))):
            raise ValueError('invalid explicit provider authority')
        for value,maximum in ((ttl_ms,60_000),(max_requests,64),(request_timeout_ms,60_000),(startup_timeout_ms,60_000)):
            if type(value) is not int or not 1<=value<=maximum: raise ValueError('invalid provider budget')
        if len(canonical_bytes(a))+len(canonical_bytes(arguments))>1_048_576: raise ValueError('provider input too large')
        outcome=create.prepare(a,arguments)
        if outcome['status']!='succeeded' or create._intent(a,arguments,outcome,session,nonce)!=approved_intent_sha256:
            raise ValueError('exact operator preview required')
        # Independent pure replay only during trusted startup, never on guest requests.
        self._expected={status:canonical_bytes(create.replay(a,arguments,session,nonce,status))
                        for status in ('created','conflict','uncertain')}
        if any(len(r)>4_194_304 for r in self._expected.values()): raise ValueError('provider receipt too large')
        self._identity={'artifact_sha256':a['artifact_sha256'],'session':session,'nonce':nonce,'intent_sha256':approved_intent_sha256}
        self._request={'schema':'ailig.create-provider-request/0.4',**self._identity}
        self._io=threading.Lock();self._state=threading.Lock();self._reason=None
        self._remaining=max_requests;self._timeout=request_timeout_ms/1000
        self._responses=queue.Queue(maxsize=2);self._stopped=threading.Event();self._process=None
        self._temp=tempfile.TemporaryDirectory(prefix='ailig-approved-create-')
        try:
            ap=Path(self._temp.name)/'artifact.json';ap.write_bytes(canonical_bytes(a))
            args=Path(self._temp.name)/'arguments.json';args.write_bytes(canonical_bytes(arguments))
            command=[str(binary),'hosted-create','serve-approved',str(ap),str(args),'--approve-create',capability,
                     str(root),str(private_state),session,nonce,approved_intent_sha256,str(ttl_ms),str(max_requests)]
            self._process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self._reader=threading.Thread(target=_receive,args=(self._process,self._responses,self._stopped),daemon=True)
            self._reader.start()
            ready=self._responses.get(timeout=startup_timeout_ms/1000)
            if canonical_bytes(ready)!=canonical_bytes({'ready':True,**self._identity}): raise ValueError('invalid provider ready')
        except (OSError,ValueError,queue.Empty):
            self.close()
            raise create.UnconfirmedCreateError('provider startup unconfirmed; no automatic restart') from None

    def guest(self): return ApprovedCreateHandle(self._execute)

    def _stop(self,reason):
        if not hasattr(self,'_state'): return
        with self._state:
            if self._reason is None: self._reason=reason
        try:self._responses.put_nowait(None)
        except (queue.Full,AttributeError):pass
        process=self._process
        if process is not None and process.poll() is None:
            try:
                process.terminate();process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                try:process.kill();process.wait(timeout=1)
                except (OSError,subprocess.TimeoutExpired):pass
            except OSError:pass

    def revoke(self): self._stop('revoked')
    def cancel(self): self._stop('cancelled')

    def _execute(self):
        with self._io:
            with self._state:
                if self._reason is not None: raise create.UnconfirmedCreateError('provider unavailable; no automatic retry')
                if self._remaining==0: raise create.UnconfirmedCreateError('provider request budget exhausted')
                self._remaining-=1
            try:
                frame=canonical_bytes(self._request)+b'\n'
                if len(frame)>MAX_REQUEST:raise ValueError('invalid request length')
                self._process.stdin.write(frame);self._process.stdin.flush()
                value=self._responses.get(timeout=self._timeout)
                _exact(value,{'schema',*self._identity,'receipt','failure'})
                if (value['schema']!='ailig.create-provider-response/0.4'
                        or any(value[k]!=v for k,v in self._identity.items())):raise ValueError('foreign provider response')
                if value['failure'] is not None or not isinstance(value['receipt'],dict):raise ValueError('provider denied request')
                receipt=value['receipt'];status=receipt.get('status')
                if not isinstance(status,str) or canonical_bytes(receipt)!=self._expected.get(status):raise ValueError('invalid provider receipt')
                return receipt
            except (OSError,ValueError,queue.Empty):
                self._stop('unconfirmed')
                raise create.UnconfirmedCreateError('provider result unconfirmed; no automatic retry') from None

    def close(self):
        if not hasattr(self,'_state'):return
        self._stop('closed');self._stopped.set()
        if hasattr(self,'_reader'):self._reader.join(timeout=0.2)
        if self._process is not None:
            streams=[self._process.stdin]
            if not hasattr(self,'_reader') or not self._reader.is_alive():streams.append(self._process.stdout)
            for stream in streams:
                if stream is not None:
                    try:stream.close()
                    except OSError:pass
        self._expected.clear()
        if isinstance(self._responses,queue.Queue):
            while True:
                try:self._responses.get_nowait()
                except queue.Empty:break
        if hasattr(self,'_temp'):
            try:self._temp.cleanup()
            except OSError:pass
    def __enter__(self):return self
    def __exit__(self,*_):self.close()
    def __del__(self):
        try:self.close()
        except (OSError,AttributeError):pass
