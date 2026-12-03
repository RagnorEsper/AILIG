from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
import ailig.tests.test_task_start_request as fixtures
from ailig.task_running import build_task_backend_start_evidence,build_task_running_receipt
from ailig.task_running_journals import TaskRunningJournals
from ailig.task_start_request import build_task_start_request
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskRunningTests(unittest.TestCase):
 def test_backend_evidence_composes_running_receipt_with_rust_parity(self):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,consumption);evidence=build_task_backend_start_evidence(request,claim,backend_instance_sha256="1"*64,process_identity_sha256="2"*64,control_channel_sha256="3"*64,observation_sha256="4"*64,started_elapsed_ms=20);receipt=build_task_running_receipt(request,claim,evidence);self.assertEqual(("running",True,False),(receipt["state"],receipt["start"],receipt["apply"]))
  with tempfile.TemporaryDirectory(prefix="ailig-running-") as root:
   paths=[Path(root)/name for name in ("request.json","claim.json","evidence.json")]
   for path,value in zip(paths,(request,claim,evidence),strict=True):path.write_bytes(canonical_bytes(value))
   rust_e=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-backend-start-evidence",str(paths[0]),str(paths[1]),"1"*64,"2"*64,"3"*64,"4"*64,"20"],check=True,capture_output=True);self.assertEqual(canonical_bytes(evidence),rust_e.stdout.strip());rust_r=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-running-receipt",*[str(path) for path in paths]],check=True,capture_output=True);self.assertEqual(canonical_bytes(receipt),rust_r.stdout.strip())
 def test_evidence_outside_lease_is_rejected(self):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,consumption)
  with self.assertRaisesRegex(ValueError,"outside claim lease"):build_task_backend_start_evidence(request,claim,backend_instance_sha256="1"*64,process_identity_sha256="2"*64,control_channel_sha256="3"*64,observation_sha256="4"*64,started_elapsed_ms=113)
 def test_running_artifacts_are_persisted_in_order(self):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();request=build_task_start_request(claim,inventory,consumption);evidence=build_task_backend_start_evidence(request,claim,backend_instance_sha256="1"*64,process_identity_sha256="2"*64,control_channel_sha256="3"*64,observation_sha256="4"*64,started_elapsed_ms=20);receipt=build_task_running_receipt(request,claim,evidence)
  with tempfile.TemporaryDirectory(prefix="ailig-running-journals-") as root:
   journal=TaskRunningJournals(Path(root)/"python")
   with self.assertRaisesRegex(ValueError,"request is unavailable"):journal.record_evidence(evidence)
   self.assertTrue(journal.record_request(request));self.assertFalse(journal.record_request(request));self.assertTrue(journal.record_evidence(evidence));self.assertTrue(journal.record_receipt(receipt));self.assertEqual("running",journal.recover()[0]["status"])
   paths=[Path(root)/name for name in ("request.json","evidence.json","receipt.json")]
   for path,value in zip(paths,(request,evidence,receipt),strict=True):path.write_bytes(canonical_bytes(value))
   rust_root=Path(root)/"rust"
   for kind,path in zip(("request","evidence","receipt"),paths,strict=True):subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-task-running-artifact",kind,str(path),str(rust_root)],check=True,capture_output=True)
   recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-task-running-artifacts",str(rust_root)],check=True,capture_output=True);self.assertEqual("running",json.loads(recovered.stdout)[0]["status"])
