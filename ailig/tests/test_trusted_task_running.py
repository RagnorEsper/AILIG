from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
import ailig.tests.test_mutation_recovery_simulation_attestation as crypto
import ailig.tests.test_task_start_request as fixtures
from ailig.task_backend_attestation import build_task_backend_start_attestation
from ailig.task_backend_trust import build_task_backend_trust_policy,evaluate_task_backend_attestation
from ailig.task_running import build_task_backend_start_evidence,build_trusted_task_running_receipt
from ailig.task_running_journals import TaskRunningJournals
from ailig.task_start_request import build_task_start_request
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TrustedTaskRunningTests(unittest.TestCase):
 def artifacts(self,trusted=True):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,consumption);evidence=build_task_backend_start_evidence(request,claim,backend_instance_sha256="1"*64,process_identity_sha256="2"*64,control_channel_sha256="3"*64,observation_sha256="4"*64,started_elapsed_ms=20);public="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a";signed={"schema":"ailig.task-backend-start-attestation/0.1","evidence":evidence,"algorithm":"ed25519","public_key":public,"read_only":True};_,signature=crypto.sign(canonical_bytes(signed));attestation=build_task_backend_start_attestation(evidence,public,signature.hex());policy=build_task_backend_trust_policy(policy_id="backend.production",executor_id="executor.local",trusted_public_keys=[public if trusted else "0"*64]);evaluation=evaluate_task_backend_attestation(policy,attestation);return request,claim,attestation,evaluation
 def test_running_v2_requires_matching_trusted_evaluation_and_has_rust_parity(self):
  request,claim,attestation,evaluation=self.artifacts();receipt=build_trusted_task_running_receipt(request,claim,attestation,evaluation);self.assertEqual(("ailig.task-running-receipt/0.2",True,True),(receipt["schema"],receipt["start"],receipt["trusted"]))
  with tempfile.TemporaryDirectory(prefix="ailig-running-v2-") as root:
   paths=[Path(root)/name for name in ("request.json","claim.json","attestation.json","evaluation.json")]
   for path,value in zip(paths,(request,claim,attestation,evaluation),strict=True):path.write_bytes(canonical_bytes(value))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-trusted-task-running-receipt",*[str(path) for path in paths]],check=True,capture_output=True);self.assertEqual(canonical_bytes(receipt),rust.stdout.strip())
 def test_untrusted_evaluation_cannot_create_running_v2(self):
  request,claim,attestation,evaluation=self.artifacts(trusted=False)
  with self.assertRaisesRegex(ValueError,"matching trusted"):build_trusted_task_running_receipt(request,claim,attestation,evaluation)
 def test_trusted_chain_is_persisted_and_recovered_in_order(self):
  request,claim,attestation,evaluation=self.artifacts();evidence=attestation["evidence"];receipt=build_trusted_task_running_receipt(request,claim,attestation,evaluation)
  with tempfile.TemporaryDirectory(prefix="ailig-running-v2-journal-") as root:
   journal=TaskRunningJournals(Path(root)/"python");journal.record_request(request);journal.record_evidence(evidence)
   with self.assertRaisesRegex(ValueError,"attestation is unavailable"):journal.record_receipt(receipt)
   journal.record_attestation(attestation);journal.record_evaluation(evaluation);journal.record_receipt(receipt);recovered=journal.recover()[0]
   self.assertEqual(("running",attestation["attestation_sha256"],evaluation["evaluation_sha256"]),(recovered["status"],recovered["attestation"]["attestation_sha256"],recovered["evaluation"]["evaluation_sha256"]))
   paths=[Path(root)/f"{name}.json" for name in ("request","evidence","attestation","evaluation","receipt")]
   for path,value in zip(paths,(request,evidence,attestation,evaluation,receipt),strict=True):path.write_bytes(canonical_bytes(value))
   rust_root=Path(root)/"rust"
   for kind,path in zip(("request","evidence","attestation","evaluation","receipt"),paths,strict=True):subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-task-running-artifact",kind,str(path),str(rust_root)],check=True,capture_output=True)
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-task-running-artifacts",str(rust_root)],check=True,capture_output=True)
   self.assertEqual(canonical_bytes(journal.recover()),rust.stdout.strip())
