"""Compare independent Flow frontends and replay without live authorities."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig import g_flow_0_5 as source, hosted_flow_0_4 as flow, hosted_resources_0_5 as resources
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.tests.test_hosted_create_0_4 import BIN

EXAMPLES = Path(__file__).resolve().parents[1]/"examples"


class RustFlowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src,self.imports,self.receipt = [Path(tmp.name)/s for s in ("src","bindings","receipt")]

    def cli(self,*args,code=0):
        result = subprocess.run([BIN,"flow-0.5",*args],capture_output=True,timeout=30)
        if code is None:
            self.assertNotEqual(result.returncode,0)
            self.assertNotIn(b"panicked",result.stderr)
            return
        self.assertEqual(result.returncode,code,result.stderr or result.stdout)
        return json.loads(result.stdout)

    def compare(self,text,bindings=None):
        p = source.compile(text,bindings)
        self.src.write_bytes(text.encode())
        self.imports.write_bytes(canonical_bytes(bindings or {}))
        self.assertEqual(self.cli("check",self.src,self.imports),p)
        return p

    def verify(self,r,valid=True):
        self.receipt.write_bytes(canonical_bytes(r))
        actual = self.cli("replay",self.src,self.imports,self.receipt,code=0 if valid else None)
        if valid:
            self.assertEqual(actual,r)

    def test_base(self):
        for profile in ("pure","hosted","systems","freestanding"):
            for body in ("const 9\npush\nadd 2\npush\nsum\nmul 4\nsub 2",
                         "const 18446744073709551615\nadd 1","get 0","pop",
                         "repeat 2\nadd 1\nend\nif_eq 2\nmax 42\nelse\nmin 1\nend"):
                p = self.compare(f"ailig flow 0.5\nprofile {profile}\nfn main\n{body}\nend")
                r = source.run(p)
                self.assertEqual(self.cli("run",self.src,code=int(r["status"]=="base_error")),r)
                self.verify(r)
        text = (EXAMPLES/"m7_base.flow").read_text()
        for variant in (text,text.replace("alloc 16","alloc 8"),text.replace("  free","  free\nfree"),
                        text.replace("load_le","load_be").replace("store_le","store_be")):
            p = self.compare(variant)
            self.verify(source.run(p))

    def test_hosted(self):
        bindings = flow.example(EXAMPLES)["imports"]
        bindings["out"] = dict(kind="create",artifact=self.part("create","artifact"),
                               arguments=self.part("create","arguments"))
        text = (EXAMPLES/"m7_hosted.flow").read_text().replace("fn main","import out create\nfn main").replace("  sum","  sum\n  effect out")
        p = self.compare(text,bindings)
        r = flow._run(p,lambda name,item:self.part({"timer":"clock","input":"file","out":"create"}[name],"replay"))
        self.assertEqual(r["value"],10)
        self.assertEqual(r["program_sha256"],
                         "66b21f3152ac284e337f80473c9508d3d1fd9fb00b4437ee3b39fe186b949ffc")
        self.assertEqual(r["receipt_sha256"],
                         "55daff0723833516a0fcf89a0c0d9963739e6ddaf17eacc80508427711d45ccb")
        self.verify(r)
        for change in ("order","extra","missing","value","kernel"):
            bad = deepcopy(r)
            events = bad["events"]
            if change=="order":
                events.reverse()
            elif change=="extra":
                events.append(events[-1])
            elif change=="missing":
                events.pop()
            elif change=="value":
                bad["value"] += 1
            else:
                events[0]["receipt"]["status"]="failed"
            self.verify(self.rehash(bad),False)

    @staticmethod
    def part(name,part):
        return json.loads((EXAMPLES/f"hosted_{name}_{part}_0_4.json").read_bytes())

    @staticmethod
    def rehash(r):
        r.pop("receipt_sha256")
        r["receipt_sha256"] = canonical_hash(r)
        return r

    def test_resources(self):
        bindings = dict(job=resources.binding("process","job"),
                        channel=resources.binding("network","channel",40))
        p = self.compare((EXAMPLES/"m7_resources.flow").read_text(),bindings)
        # Frozen canonical vectors catch drift even if both implementations change.
        self.assertEqual(canonical_hash(p),
                         "637cee53d083113c8fed729580c41eef621ed949ea5779d7f5565009c572d089")
        receipts = {
            None: "5ff6e8cc7b19a45672a8051f0e9a7f76eb72d02091f194b7903117b78a3510dd",
            'short_reply': "7c9210c801b3604f89754d942b0e316c33a358eb9fb87a1ae1115280fe7adf78",
            'timeout': "f18411b803eb62f1f3b12a69b39a16fbec9a06bb6fc18df04fb0ce5969ac269e",
            'revoked': "d65ac8a3b350ea8907772c926045b950dccda857150188b5dc19c42271f13e8f",
            'cancelled': "c9ab77d8a551a188d89070d9929c6d12954eb8c59a62ca6d033cc34b51acdcac",
            'consumed': "b9a8d8e36a202fd83785ea7bfb6a7b16484da88bdbb59939a41dfa925b563d78",
        }
        for error, digest in receipts.items():
            def observe(name,item):
                if name=="job":
                    return resources._receipt(item["artifact"],0,None)
                return resources._receipt(item["artifact"],None if error else 41,error)
            r = flow._run(p,observe)
            self.assertEqual(r["receipt_sha256"], digest)
            self.verify(r)
            bad = deepcopy(r)
            inner = bad["events"][0]["receipt"]
            inner["artifact_sha256"] = "0"*64
            self.rehash(inner)
            self.verify(self.rehash(bad),False)
        bindings["job"]["artifact"]["argv"] = []
        self.imports.write_bytes(canonical_bytes(bindings))
        self.cli("check",self.src,self.imports,code=None)

    def test_rejected(self):
        for op in ("alloc 1","const 01","sub -1","effect job","call main","get 256",
                   "const 18446744073709551616","repeat 64\npush\npush\nend",
                   "if_eq 0\npush\nelse\ncall absent\nend"):
            text=f"ailig flow 0.5\nprofile pure\nfn main\n{op}\nend"
            with self.assertRaises(ValueError):
                source.compile(text)
            self.src.write_text(text)
            self.cli("check",self.src,code=None)

    def test_verified_dispatch_and_uncertainty(self):
        from unittest.mock import patch
        from ailig import flow_verified_0_5 as verified
        text = "ailig flow 0.5\nprofile hosted\nimport job process\nfn main\neffect job\nend"
        job = resources.binding("process","worker")
        bindings = {"job":job}
        program = source.compile(text,bindings)
        journal = flow.Journal(self.src.parent/"charges.db",2)
        import sys
        with resources.Process(job,(sys.executable,"-I","-S","-c","pass"),cwd=self.src.parent) as process:
            def dispatch(approval):
                return verified.execute(text,bindings,{"job":process},journal=journal,
                    session="one",binary=BIN,approved_sha256=approval)
            with self.assertRaises(PermissionError):
                dispatch("0"*64)
            original = subprocess.run
            def mismatch(argv,**kwargs):
                if argv[2]=="replay":
                    return subprocess.CompletedProcess(argv,0,b"{}")
                return original(argv,**kwargs)
            with patch("subprocess.run",side_effect=mismatch),self.assertRaises(verified.UnconfirmedFlow):
                dispatch(canonical_hash(program))
            self.assertEqual(len(journal.recover("one")),1)
            self.assertEqual(journal.recover("one")[0]["receipt"]["value"],0)

    def test_live_approved_create(self):
        from ailig import flow_verified_0_5 as verified
        from ailig.tests.test_hosted_create_provider_0_4 import fixture, SESSION, NONCE
        text = "ailig flow 0.5\nprofile hosted\nimport publish create\nfn main\neffect publish\nend"
        a,args = fixture()
        bindings = {"publish":dict(kind="create",artifact=a,arguments=args)}
        program = source.compile(text,bindings)
        directory = self.src.parent
        root,state = directory/"out",directory/"state"
        root.mkdir()
        state.mkdir()
        journal = flow.Journal(directory/"quota.db",1)
        with flow.OperatorCreateProvider(a,args,capability="workspace",root=root,
                private_state=state,binary=BIN,session=SESSION,nonce=NONCE,
                approved_intent_sha256=flow.create.intent_sha256(a,args,SESSION,NONCE)) as provider:
            result = verified.execute(text,bindings,{"publish":provider},journal=journal,
                session="approved",binary=BIN,approved_sha256=canonical_hash(program))
        self.assertEqual(result["status"],"succeeded")
        self.assertEqual((root/"result.txt").read_bytes(),b"hello!")
        self.assertEqual(len(journal.recover("approved")),1)

    def test_native_dispatch_denial_and_recovery(self):
        text = (EXAMPLES/"m7_hosted.flow").read_text()
        bindings = flow.example(EXAMPLES)["imports"]
        program = self.compare(text,bindings)
        journal = self.src.parent/"journal"
        self.cli("init-journal",journal,"4")
        root = self.src.parent/"read"
        root.mkdir()
        (root/"input.txt").write_bytes(b"hello")
        common = [self.src,self.imports,journal,"a"*32]
        args = ["--allow-clock","timer","timer","clock.monotonic-ns","b"*32,
                "--allow-read","input","workspace",root,"c"*32]
        approved = ["--approved-sha256",canonical_hash(program)]
        self.cli("dispatch",*common,*approved,*args[:5],code=None)
        self.cli("dispatch",*common,"--approved-sha256","0"*64,*args,code=None)
        self.assertFalse((journal/("session-"+"a"*32)).exists())
        result = self.cli("dispatch",*common,*approved,*args)
        self.assertEqual(result["value"],10)
        self.assertEqual(flow.replay(program,result),result)
        self.cli("dispatch",*common,*approved,*args,code=None)
        self.cli("dispatch",*common[:-1],"d"*32,*approved,*args,code=None)
        (root/"input.txt").unlink()
        self.assertEqual(self.cli("recover",*common),result)
        self.src.write_text(text.replace("  sum","  length"))
        self.cli("recover",*common,code=None)
