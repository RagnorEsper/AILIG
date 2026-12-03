from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.task_process_outcome import build_task_process_outcome
from ailig.task_running_journals import TaskRunningJournals
from ailig.tests import test_trusted_task_running as trusted_running_tests
from ailig.task_running import build_trusted_task_running_receipt
from ailig.validator import ValidationError,canonical_bytes,validate_task_process_outcome
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskProcessOutcomeTests(unittest.TestCase):
 def receipt(self):
  request,claim,attestation,evaluation=trusted_running_tests.TrustedTaskRunningTests().artifacts();return build_trusted_task_running_receipt(request,claim,attestation,evaluation)
 def test_terminal_states_have_python_rust_parity(self):
  receipt=self.receipt()
  for termination,code in (("completed",0),("failed",7),("cancelled",-15),("deadline",-9)):
   with self.subTest(termination=termination):
    outcome=build_task_process_outcome(receipt,termination=termination,exit_code=code,observed_elapsed_ms=80)
    self.assertTrue(outcome["terminal"]);self.assertEqual(termination,outcome["termination"])
    with tempfile.TemporaryDirectory(prefix="ailig-process-outcome-") as root:
     path=Path(root)/"receipt.json";path.write_bytes(canonical_bytes(receipt))
     rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-process-outcome",str(path),termination,str(code),"80"],check=True,capture_output=True)
     self.assertEqual(canonical_bytes(outcome),rust.stdout.strip())
 def test_inconsistent_or_legacy_outcome_fails_closed(self):
  receipt=self.receipt()
  with self.assertRaisesRegex(ValueError,"disagree"):build_task_process_outcome(receipt,termination="completed",exit_code=1,observed_elapsed_ms=80)
  outcome=build_task_process_outcome(receipt,termination="failed",exit_code=1,observed_elapsed_ms=80);outcome["success"]=True
  with self.assertRaisesRegex(ValidationError,"state mismatch"):validate_task_process_outcome(outcome)
 def test_outcome_requires_and_closes_exact_durable_running_receipt(self):
  request,claim,attestation,evaluation=trusted_running_tests.TrustedTaskRunningTests().artifacts();receipt=build_trusted_task_running_receipt(request,claim,attestation,evaluation);outcome=build_task_process_outcome(receipt,termination="completed",exit_code=0,observed_elapsed_ms=80)
  with tempfile.TemporaryDirectory(prefix="ailig-outcome-journal-") as root:
   journal=TaskRunningJournals(Path(root)/"python")
   with self.assertRaisesRegex(ValueError,"receipt is unavailable"):journal.record_outcome(outcome)
   for method,value in ((journal.record_request,request),(journal.record_evidence,attestation["evidence"]),(journal.record_attestation,attestation),(journal.record_evaluation,evaluation),(journal.record_receipt,receipt),(journal.record_outcome,outcome)):method(value)
   self.assertEqual(("completed",outcome["outcome_sha256"]),(journal.recover()[0]["status"],journal.recover()[0]["outcome"]["outcome_sha256"]))
   rust_root=Path(root)/"rust"
   for kind,value in (("request",request),("evidence",attestation["evidence"]),("attestation",attestation),("evaluation",evaluation),("receipt",receipt),("outcome",outcome)):
    path=Path(root)/f"{kind}.json";path.write_bytes(canonical_bytes(value));subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-task-running-artifact",kind,str(path),str(rust_root)],check=True,capture_output=True)
   recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-task-running-artifacts",str(rust_root)],check=True,capture_output=True)
   self.assertEqual(canonical_bytes(journal.recover()),recovered.stdout.strip())
