from __future__ import annotations
import subprocess,sys,tempfile,unittest
from pathlib import Path
from ailig.process_reconciliation import DurableProcessSupervisor
from ailig.real_process_adapter import RealProcessAdapter
from ailig.task_backend_trust import build_task_backend_trust_policy
from ailig.task_process_adoption import build_task_process_adoption_request
from ailig.task_running_journals import TaskRunningJournals
from ailig.task_start_request import build_task_start_request
from ailig.tests.test_real_process_adapter import PUBLIC,signer
import ailig.tests.test_task_start_request as fixtures
from ailig.validator import canonical_bytes,canonical_hash
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskProcessAdoptionTests(unittest.TestCase):
 def test_live_unmanaged_adoption_request_is_authorized_but_not_adopted(self):
  claim,inventory,original=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,original);command=(sys.executable,"-c","import time; time.sleep(30)");policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  unsigned={"schema":"ailig.ticket-consumption/0.1","ticket_sha256":"1"*64,"decision_sha256":"2"*64,"principal":"principal."+"3"*32,"namespace":"executor.local","capability":"task.process.adopt","consumed_at":2};consumption={**unsigned,"consumption_sha256":canonical_hash(unsigned)}
  with tempfile.TemporaryDirectory(prefix="ailig-adoption-request-") as root:
   journals=TaskRunningJournals(Path(root)/"journal");running=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command]).start(request,claim,policy,journals,command,started_elapsed_ms=20)
   try:
    reconciliation=DurableProcessSupervisor(Path(root)/"journal",Path(root)/"supervisor").reconcile();adoption=build_task_process_adoption_request(reconciliation,running.receipt,consumption);self.assertEqual((True,False,False),(adoption["authorized"],adoption["adopted"],adoption["mutated"]))
    paths=[]
    for name,value in (("reconciliation",reconciliation),("receipt",running.receipt),("consumption",consumption)):
     path=Path(root)/f"{name}.json";path.write_bytes(canonical_bytes(value));paths.append(path)
    rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-process-adoption-request",*[str(path) for path in paths]],check=True,capture_output=True);self.assertEqual(canonical_bytes(adoption),rust.stdout.strip())
    wrong=dict(consumption);wrong["capability"]="task.start";wrong_unsigned={key:value for key,value in wrong.items() if key!="consumption_sha256"};wrong["consumption_sha256"]=canonical_hash(wrong_unsigned)
    with self.assertRaisesRegex(ValueError,"scope mismatch"):build_task_process_adoption_request(reconciliation,running.receipt,wrong)
    running.stop();gone=DurableProcessSupervisor(Path(root)/"journal",Path(root)/"supervisor").reconcile()
    with self.assertRaisesRegex(ValueError,"live unmanaged"):build_task_process_adoption_request(gone,running.receipt,consumption)
   finally:
    if running.process.poll() is None:running.stop()
