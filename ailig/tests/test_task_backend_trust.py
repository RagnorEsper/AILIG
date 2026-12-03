from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
import ailig.tests.test_mutation_recovery_simulation_attestation as crypto
import ailig.tests.test_task_start_request as fixtures
from ailig.task_backend_attestation import build_task_backend_start_attestation
from ailig.task_backend_trust import build_task_backend_trust_policy,evaluate_task_backend_attestation
from ailig.task_running import build_task_backend_start_evidence
from ailig.task_start_request import build_task_start_request
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskBackendTrustTests(unittest.TestCase):
 def attestation(self):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,consumption);evidence=build_task_backend_start_evidence(request,claim,backend_instance_sha256="1"*64,process_identity_sha256="2"*64,control_channel_sha256="3"*64,observation_sha256="4"*64,started_elapsed_ms=20);public="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a";signed={"schema":"ailig.task-backend-start-attestation/0.1","evidence":evidence,"algorithm":"ed25519","public_key":public,"read_only":True};_,signature=crypto.sign(canonical_bytes(signed));return build_task_backend_start_attestation(evidence,public,signature.hex()),public
 def test_trusted_and_untrusted_evaluations_have_rust_parity(self):
  attestation,public=self.attestation();policy=build_task_backend_trust_policy(policy_id="backend.production",executor_id="executor.local",trusted_public_keys=[public]);trusted=evaluate_task_backend_attestation(policy,attestation);self.assertEqual(("trusted","trusted-key"),(trusted["status"],trusted["reason"]));untrusted=evaluate_task_backend_attestation(build_task_backend_trust_policy(policy_id="backend.other",executor_id="executor.local",trusted_public_keys=["0"*64]),attestation);self.assertEqual(("untrusted","untrusted-key"),(untrusted["status"],untrusted["reason"]))
  with tempfile.TemporaryDirectory(prefix="ailig-backend-trust-") as root:
   paths=[Path(root)/name for name in ("keys.json","policy.json","attestation.json")];paths[0].write_bytes(canonical_bytes([public]));paths[1].write_bytes(canonical_bytes(policy));paths[2].write_bytes(canonical_bytes(attestation));rust_policy=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-backend-trust-policy","backend.production","executor.local",str(paths[0])],check=True,capture_output=True);self.assertEqual(canonical_bytes(policy),rust_policy.stdout.strip());rust_eval=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","evaluate-task-backend-attestation",str(paths[1]),str(paths[2])],check=True,capture_output=True);self.assertEqual(canonical_bytes(trusted),rust_eval.stdout.strip())
