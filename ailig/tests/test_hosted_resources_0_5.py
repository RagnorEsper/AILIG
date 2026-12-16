from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import socket
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from ailig import g_flow_0_5 as source, hosted_flow_0_4 as flow, hosted_resources_0_5 as resource

EXAMPLES = Path(__file__).resolve().parents[1]/"examples"


class Resources(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = flow.Journal(self.root/"quota.db",8)
        self.net = resource.binding("network","echo",123)
        self.job = resource.binding("process","worker")

    def program(self,item):
        return source.compile("ailig flow 0.5\nprofile hosted\nimport x "+item["kind"]+
                              "\nfn main\neffect x\nend",{"x":item})

    def run_one(self,item,provider,session="first",**kwargs):
        return self.db.execute(self.program(item),{"x":provider},session,**kwargs)

    def process(self,code,timeout=5000):
        return resource.Process(self.job,(sys.executable,"-I","-S","-c",code),
                                cwd=self.root,timeout_ms=timeout)

    def test_installed_example(self):
        from ailig.tests.test_hosted_create_0_4 import BIN
        self.assertEqual(resource.smoke(EXAMPLES,BIN)["value"],42)

    def test_fixed_process_once_and_replay(self):
        with self.process("raise SystemExit(17)") as process:
            result = self.run_one(self.job,process)
            self.assertEqual(result["value"],17)
            self.assertEqual(self.run_one(self.job,process,"again")["failure"]["code"],"consumed")
        with patch("subprocess.Popen",side_effect=AssertionError):
            flow.replay(self.program(self.job),result)
        result["events"][0]["receipt"]["value"] = 0
        with self.assertRaises(ValueError):
            flow.replay(self.program(self.job),result)

    def test_process_timeout_reaps_child(self):
        import subprocess
        children = []
        original = subprocess.Popen
        def track(*args,**kwargs):
            children.append(original(*args,**kwargs))
            return children[-1]
        with self.process("import time; time.sleep(15)",150) as process, patch("subprocess.Popen",track):
            self.assertEqual(self.run_one(self.job,process)["failure"]["code"],"timeout")
        self.assertIsNotNone(children[0].poll())

    def test_denied_or_changed(self):
        with self.assertRaises(PermissionError):
            self.db.execute(self.program(self.job),{},"missing")
        with self.assertRaises(ValueError):
            resource.Process(self.job,("relative",),cwd=self.root)
        with self.assertRaises(ValueError):
            resource.binding("network","echo",True)
        p = self.program(self.job)
        p["imports"]["x"]["artifact"]["argv"] = []
        with self.assertRaises(ValueError):
            flow.validate(p)
        p = self.program(self.job)
        for change in ({"profile":"systems"},{"schema":"ailig.hosted-flow/0.4"}):
            with self.assertRaises(ValueError):
                flow.validate(dict(p,**change))
        with self.process("pass") as process, self.assertRaises(PermissionError):
            self.run_one(resource.binding("process","different"),process)
        self.assertEqual(self.db.recover("first"),[])

    def test_network_timeout_and_short_reply(self):
        for session in ("timeout","short_reply"):
            client,peer = resource.connected_pair()
            with peer,resource.Network(self.net,client,timeout_ms=200) as provider:
                self.assertEqual(client.fileno(),-1)
                if session=="short_reply":
                    peer.sendall(b"123")
                    peer.shutdown(socket.SHUT_WR)
                result = self.run_one(self.net,provider,session)
                self.assertEqual(result["failure"]["code"],session)
                self.assertEqual(self.db.recover(session)[0]["receipt"]["error"],session)
                self.assertEqual(provider._stream.fileno(),-1)
                flow.replay(self.program(self.net),result)

    def test_inflight_stop(self):
        for mode in ("cancelled","revoked"):
            client,peer = resource.connected_pair()
            cancel = threading.Event()
            with peer,resource.Network(self.net,client) as provider, ThreadPoolExecutor(1) as pool:
                pending = pool.submit(self.run_one,self.net,provider,mode,cancel=cancel)
                with peer.makefile("rb") as reader:
                    self.assertEqual(reader.read(8),(123).to_bytes(8,"big"))
                if mode=="cancelled":
                    cancel.set()
                    with self.assertRaises(InterruptedError):
                        pending.result(timeout=3)
                else:
                    provider.revoke()
                    self.assertEqual(pending.result(timeout=3)["failure"]["code"],mode)
                self.assertEqual(self.db.recover(mode)[0]["receipt"]["error"],mode)
                self.assertEqual(provider._stream.fileno(),-1)

    def test_revoke_before_use_and_bad_socket(self):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp, self.assertRaises(ValueError):
            resource.Network(self.net,udp)
        client,peer = resource.connected_pair()
        with peer,resource.Network(self.net,client) as network:
            network.revoke()
            self.assertEqual(self.run_one(self.net,network)["failure"]["code"],"revoked")
            self.assertEqual(peer.recv(1),b"")
