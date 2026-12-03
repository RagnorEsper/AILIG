from __future__ import annotations
import json,sys,tempfile,unittest,subprocess
from pathlib import Path
from ailig.real_process_adapter import ProcessDeadlineWatchdog,RealProcessAdapter
from ailig.task_backend_trust import build_task_backend_trust_policy
from ailig.task_running_journals import TaskRunningJournals
from ailig.task_start_request import build_task_start_request
from ailig.tests.test_real_process_adapter import PUBLIC,signer
import ailig.tests.test_task_start_request as fixtures
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class ProcessWatchdogTests(unittest.TestCase):
 def test_independent_watchdog_closes_running_process_and_incomplete_inventory(self):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,consumption);command=(sys.executable,"-c","import time; time.sleep(30)")
  policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC]);adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
  with tempfile.TemporaryDirectory(prefix="ailig-watchdog-") as root:
   journal=TaskRunningJournals(root);running=adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
   try:
    self.assertEqual(1,len(journal.incomplete()));self.assertEqual("running",journal.reconcile_incomplete()[0]["state"])
    rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inspect-incomplete-task-processes",root],check=True,capture_output=True)
    self.assertEqual(1,len(json.loads(rust.stdout)))
    outcome=ProcessDeadlineWatchdog(running,delay_seconds=0.05,observed_elapsed_ms=80).start().wait(timeout=5)
    self.assertEqual(("deadline",True),(outcome["termination"],outcome["deadline_exceeded"]));self.assertEqual([],journal.incomplete());self.assertEqual([],journal.reconcile_incomplete())
    rust_after=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inspect-incomplete-task-processes",root],check=True,capture_output=True)
    self.assertEqual([],json.loads(rust_after.stdout))
   finally:
    if running.process.poll() is None:running.stop()
