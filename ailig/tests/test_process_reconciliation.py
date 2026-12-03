from __future__ import annotations
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from ailig.process_reconciliation import DurableProcessSupervisor
from ailig.real_process_adapter import RealProcessAdapter
from ailig.task_backend_trust import build_task_backend_trust_policy
from ailig.task_running_journals import TaskRunningJournals
from ailig.task_start_request import build_task_start_request
from ailig.tests.test_real_process_adapter import PUBLIC,signer
import ailig.tests.test_task_start_request as fixtures
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class ProcessReconciliationTests(unittest.TestCase):
 def test_supervisor_persists_live_unmanaged_then_terminal_unobserved(self):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,consumption);command=(sys.executable,"-c","import time; time.sleep(30)");policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  with tempfile.TemporaryDirectory(prefix="ailig-supervisor-") as root:
   journals=TaskRunningJournals(Path(root)/"journal");adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command]);running=adapter.start(request,claim,policy,journals,command,started_elapsed_ms=20);supervisor=DurableProcessSupervisor(Path(root)/"journal",Path(root)/"supervisor")
   try:
    live=supervisor.reconcile();self.assertEqual(("live-unmanaged",False),(live["entries"][0]["action"],live["entries"][0]["reattachable"]));self.assertEqual(live,supervisor.load())
    path=Path(root)/"report.json";path.write_bytes(canonical_bytes(live));checked=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","task-process-reconciliation",str(path)],check=True,capture_output=True);self.assertTrue(json.loads(checked.stdout)["valid"])
    running.stop();gone=supervisor.reconcile();self.assertEqual(("gone","terminal-unobserved"),(gone["entries"][0]["state"],gone["entries"][0]["action"]))
   finally:
    if running.process.poll() is None:running.stop()
