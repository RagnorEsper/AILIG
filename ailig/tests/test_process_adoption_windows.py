from __future__ import annotations
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
import ailig.tests.test_mutation_recovery_simulation_attestation as crypto
from ailig.process_adoption_trust import build_task_adopted_control_receipt,build_task_process_adoption_attestation,evaluate_task_process_adoption_attestation
from ailig.process_adoption_windows import adopt_windows_process
from ailig.process_adoption_journal import TaskProcessAdoptionJournal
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
@unittest.skipUnless(sys.platform=="win32","Windows handle adoption")
class ProcessAdoptionWindowsTests(unittest.TestCase):
 def test_authorized_handle_is_opened_and_identity_revalidated_without_raw_handle_evidence(self):
  claim,inventory,original=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,original);command=(sys.executable,"-c","import time; time.sleep(30)");policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  unsigned={"schema":"ailig.ticket-consumption/0.1","ticket_sha256":"1"*64,"decision_sha256":"2"*64,"principal":"principal."+"3"*32,"namespace":"executor.local","capability":"task.process.adopt","consumed_at":2};consumption={**unsigned,"consumption_sha256":canonical_hash(unsigned)}
  with tempfile.TemporaryDirectory(prefix="ailig-windows-adopt-") as root:
   journals=TaskRunningJournals(Path(root)/"journal");running=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command]).start(request,claim,policy,journals,command,started_elapsed_ms=20)
   try:
    reconciliation=DurableProcessSupervisor(Path(root)/"journal",Path(root)/"supervisor").reconcile();adoption_request=build_task_process_adoption_request(reconciliation,running.receipt,consumption)
    adoption_journal=TaskProcessAdoptionJournal(Path(root)/"adoptions")
    with adopt_windows_process(adoption_request,running.identity,adoption_journal) as adopted:
     evidence=adopted.evidence;self.assertEqual((True,True,False),(evidence["identity_revalidated"],evidence["adopted"],evidence["read_only"]));self.assertNotIn("handle",evidence)
     path=Path(root)/"evidence.json";path.write_bytes(canonical_bytes(evidence));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","task-process-adoption-evidence",str(path)],check=True,capture_output=True);self.assertTrue(json.loads(rust.stdout)["valid"])
     self.assertEqual("adopted",adoption_journal.recover()[0]["status"]);self.assertFalse(adoption_journal.record_request(adoption_request));self.assertFalse(adoption_journal.record_evidence(evidence))
     signed={"schema":"ailig.task-process-adoption-attestation/0.1","evidence":evidence,"algorithm":"ed25519","public_key":PUBLIC,"read_only":True};_,signature=crypto.sign(canonical_bytes(signed));attestation=build_task_process_adoption_attestation(evidence,PUBLIC,signature.hex());evaluation=evaluate_task_process_adoption_attestation(policy,adoption_request,attestation);control_receipt=build_task_adopted_control_receipt(adoption_request,attestation,evaluation)
     self.assertTrue(adoption_journal.record_attestation(attestation));self.assertTrue(adoption_journal.record_evaluation(evaluation));self.assertTrue(adoption_journal.record_receipt(control_receipt));self.assertEqual("controlled",adoption_journal.recover()[0]["status"])
     altered=dict(running.identity);altered["start_token"]=str(int(altered["start_token"])+1);altered_unsigned={key:value for key,value in altered.items() if key!="identity_sha256"};altered["identity_sha256"]=canonical_hash(altered_unsigned)
     forged=dict(adoption_request);forged["process_identity_sha256"]=altered["identity_sha256"];forged_unsigned={key:value for key,value in forged.items() if key!="adoption_request_sha256"};forged["adoption_request_sha256"]=canonical_hash(forged_unsigned)
     with self.assertRaisesRegex(RuntimeError,"changed after handle open"):adopt_windows_process(forged,altered)
     terminate_unsigned={"schema":"ailig.ticket-consumption/0.1","ticket_sha256":"8"*64,"decision_sha256":"9"*64,"principal":adoption_request["principal"],"namespace":adoption_request["executor_id"],"capability":"task.process.terminate","consumed_at":3};termination_consumption={**terminate_unsigned,"consumption_sha256":canonical_hash(terminate_unsigned)};consumed=Path(root)/"authorization"/"consumed-tickets";consumed.mkdir(parents=True);(consumed/f"{termination_consumption['ticket_sha256']}.json").write_bytes(canonical_bytes(termination_consumption))
     wrong_unsigned={**terminate_unsigned,"ticket_sha256":"a"*64,"capability":"task.process.start"};wrong={**wrong_unsigned,"consumption_sha256":canonical_hash(wrong_unsigned)}
     with self.assertRaisesRegex(ValueError,"authorization mismatch"):adopted.terminate_outcome(running.receipt,control_receipt,wrong,Path(root)/"authorization",journals,adoption_journal,observed_elapsed_ms=80,exit_code=7)
     outcome=adopted.terminate_outcome(running.receipt,control_receipt,termination_consumption,Path(root)/"authorization",journals,adoption_journal,observed_elapsed_ms=80,exit_code=7);self.assertEqual("cancelled",outcome["termination"]);self.assertEqual("cancelled",adoption_journal.recover()[0]["status"])
   finally:
    if running.process.poll() is None:running.stop()
