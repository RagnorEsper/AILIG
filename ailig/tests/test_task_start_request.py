from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
import ailig.tests.test_task_queue_claim as claim_fixtures
from ailig.task_queue_claim import build_task_queue_claim
from ailig.task_queue_claim_inventory import build_task_queue_claim_inventory
from ailig.task_start_request import build_task_start_request
from ailig.validator import canonical_bytes,canonical_hash
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskStartRequestTests(unittest.TestCase):
 def artifacts(self,elapsed=20):
  entry,selection,capacity=claim_fixtures.TaskQueueClaimTests().artifacts();claim=build_task_queue_claim(entry,selection,capacity,sequence=0,previous_claim_sha256=None,claimed_elapsed_ms=13,lease_duration_ms=100);inventory=build_task_queue_claim_inventory([claim],observed_epoch_sha256="e"*64,observed_elapsed_ms=elapsed);unsigned={"schema":"ailig.ticket-consumption/0.1","ticket_sha256":"a"*64,"decision_sha256":"b"*64,"principal":"principal."+"c"*32,"namespace":"executor.local","capability":"task.start","consumed_at":1};consumption={**unsigned,"consumption_sha256":canonical_hash(unsigned)};return claim,inventory,consumption
 def test_authorized_request_does_not_claim_execution_and_has_rust_parity(self):
  claim,inventory,consumption=self.artifacts();request=build_task_start_request(claim,inventory,consumption);self.assertEqual((True,False,False),(request["authorized"],request["start"],request["apply"]))
  with tempfile.TemporaryDirectory(prefix="ailig-start-request-") as root:
   paths=[Path(root)/name for name in ("claim.json","inventory.json","consumption.json")]
   for path,value in zip(paths,(claim,inventory,consumption),strict=True):path.write_bytes(canonical_bytes(value))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-start-request",*[str(path) for path in paths]],check=True,capture_output=True);self.assertEqual(canonical_bytes(request),rust.stdout.strip())
 def test_expired_claim_or_wrong_scope_is_rejected(self):
  claim,expired,consumption=self.artifacts(elapsed=113)
  with self.assertRaisesRegex(ValueError,"active claim"):build_task_start_request(claim,expired,consumption)
  claim,active,consumption=self.artifacts();consumption=dict(consumption);consumption["namespace"]="other"
  with self.assertRaises(ValueError):build_task_start_request(claim,active,consumption)
