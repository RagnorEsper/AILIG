from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

from ailig import hosted_flow_0_4 as flow
from ailig.tests.test_hosted_create_provider_0_4 import fixture, BIN, SESSION, NONCE

EXAMPLES = Path(__file__).resolve().parents[1]/"examples"


class FlowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"quota.db"
        self.program = flow.example(EXAMPLES)
        self.timer = self.program["imports"]["timer"]
        self.short = dict(self.program,imports={"timer":self.timer},
                          functions={"main":[{"op":"effect","import":"timer"}]})
        self.clock = flow.clock.ClockAuthority(self.timer["artifact"]["artifact_sha256"],
            {"timer":["clock.monotonic-ns"]},epoch="a"*32)
        self.grants = {"timer":self.clock}

    def test_live(self):
        self.assertEqual(flow.smoke(EXAMPLES,BIN)["charges"],4)

    def test_untaken_branch_and_cycles_checked_first(self):
        branch = self.program["functions"]["sample"][1]
        for bad in [{"op":"call","function":"main"},{"op":"effect","import":"unknown"},
                    {"op":"effect","import":"timer","grant":True}]:
            branch["else"] = [bad]
            with self.assertRaises(ValueError):
                flow.validate(self.program)
        for count in (True,0,65,64):
            p = flow.example(EXAMPLES)
            p["functions"]["main"][0]["count"] = count
            with self.assertRaises(ValueError):
                flow.validate(p)
        with self.assertRaises(ValueError):
            flow.validate(dict(self.short,profile="pure"))

    def test_persistent_quota_and_replay(self):
        journal = flow.Journal(self.path,1)
        result = journal.execute(self.short,self.grants,"first")
        self.clock.revoke("timer")
        self.assertEqual(flow.replay(self.short,result),result)
        reopened = flow.Journal(self.path,1)
        self.assertEqual(reopened.recover("first")[0]["receipt"],result["events"][0]["receipt"])
        with self.assertRaises(PermissionError):
            reopened.execute(self.short,self.grants,"second")
        with self.assertRaises(ValueError):
            flow.Journal(self.path,2)
        result["events"][0]["import"] = "other"
        with self.assertRaises(ValueError):
            flow.replay(self.short,result)

    def test_unknown_result_consumes_quota(self):
        journal = flow.Journal(self.path,2)
        with patch.object(flow.clock,"execute",side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                journal.execute(self.short,self.grants,"lost")
        self.assertIsNone(flow.Journal(self.path,2).recover("lost")[0]["receipt"])
        with self.assertRaises(sqlite3.IntegrityError):
            journal.execute(self.short,self.grants,"lost")
        self.clock.revoke("timer")
        r = journal.execute(self.short,self.grants,"revoked")
        self.assertEqual(r["status"],"failed")
        self.assertEqual(r["events"][0]["receipt"]["terminal_failure"]["code"],"revoked")

    def test_cancellation_denial_deadline(self):
        journal = flow.Journal(self.path,1)
        with self.assertRaises(PermissionError):
            journal.execute(self.short,{},"denied")
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            journal.execute(self.short,self.grants,"cancelled",cancel=cancel)
        with patch.object(flow.time,"monotonic_ns",side_effect=[0,2000000]):
            with self.assertRaises(TimeoutError):
                journal.execute(self.short,self.grants,"late",timeout_ms=1)
        self.assertEqual(journal.recover("late"),[])

    def test_concurrent_quota(self):
        j = flow.Journal(self.path,1)
        def run(session):
            try:
                return j.execute(self.short,self.grants,session)["status"]
            except PermissionError:
                return "denied"
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(run,["one","two"])),["denied","succeeded"])

    def test_frozen_create_and_offline_replay(self):
        artifact,args = fixture()
        root,state = self.path.parent/"out",self.path.parent/"state"
        root.mkdir()
        state.mkdir()
        j = flow.Journal(self.path,1)
        program = dict(self.short,imports={"publish":dict(kind="create",artifact=artifact,arguments=args)},
                       functions={"main":[{"op":"effect","import":"publish"}]})
        intent = flow.create.intent_sha256(artifact,args,SESSION,NONCE)
        with flow.OperatorCreateProvider(artifact,args,capability="workspace",root=root,
                private_state=state,binary=BIN,session=SESSION,nonce=NONCE,
                approved_intent_sha256=intent) as provider:
            result = j.execute(program,{"publish":provider},"approved")
        target = root/"result.txt"
        self.assertEqual(target.read_bytes(),b"hello!")
        target.unlink()
        flow.replay(program,result)
        self.assertFalse(target.exists())
