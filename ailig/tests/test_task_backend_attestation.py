from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
import ailig.tests.test_mutation_recovery_simulation_attestation as crypto
import ailig.tests.test_task_start_request as fixtures
from ailig.task_backend_attestation import build_task_backend_start_attestation
from ailig.task_running import build_task_backend_start_evidence
from ailig.task_start_request import build_task_start_request
from ailig.validator import ValidationError,canonical_bytes,validate_task_backend_start_attestation
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskBackendAttestationTests(unittest.TestCase):
 def test_external_backend_signature_validates_in_python_and_rust(self):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,consumption);evidence=build_task_backend_start_evidence(request,claim,backend_instance_sha256="1"*64,process_identity_sha256="2"*64,control_channel_sha256="3"*64,observation_sha256="4"*64,started_elapsed_ms=20);public="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a";signed={"schema":"ailig.task-backend-start-attestation/0.1","evidence":evidence,"algorithm":"ed25519","public_key":public,"read_only":True};actual,signature=crypto.sign(canonical_bytes(signed));self.assertEqual(public,actual.hex());attestation=build_task_backend_start_attestation(evidence,public,signature.hex())
  with tempfile.TemporaryDirectory(prefix="ailig-backend-attestation-") as root:
   path=Path(root)/"evidence.json";path.write_bytes(canonical_bytes(evidence));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-backend-start-attestation",str(path),public,signature.hex()],check=True,capture_output=True);self.assertEqual(canonical_bytes(attestation),rust.stdout.strip())
  altered=dict(attestation);altered["signature"]="0"*128
  with self.assertRaisesRegex(ValidationError,"verification failed"):validate_task_backend_start_attestation(altered)
