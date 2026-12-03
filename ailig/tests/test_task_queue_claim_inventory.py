from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
import ailig.tests.test_task_queue_claim as claim_fixtures
from ailig.task_queue_claim import build_task_queue_claim
from ailig.task_queue_claim_inventory import build_task_queue_claim_inventory
from ailig.validator import ValidationError,canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskQueueClaimInventoryTests(unittest.TestCase):
 def claim(self):
  entry,selection,capacity=claim_fixtures.TaskQueueClaimTests().artifacts();return build_task_queue_claim(entry,selection,capacity,sequence=0,previous_claim_sha256=None,claimed_elapsed_ms=13,lease_duration_ms=100)
 def test_inventory_classifies_active_expired_and_stale_with_rust_parity(self):
  claim=self.claim();active=build_task_queue_claim_inventory([claim],observed_epoch_sha256="e"*64,observed_elapsed_ms=112);expired=build_task_queue_claim_inventory([claim],observed_epoch_sha256="e"*64,observed_elapsed_ms=113);stale=build_task_queue_claim_inventory([claim],observed_epoch_sha256="f"*64,observed_elapsed_ms=1)
  self.assertEqual({"active":1,"expired":0,"stale-epoch":0},active["status_counts"]);self.assertEqual("expired",expired["entries"][0]["status"]);self.assertEqual("stale-epoch",stale["entries"][0]["status"])
  with tempfile.TemporaryDirectory(prefix="ailig-claim-inventory-") as root:
   path=Path(root)/"claims.json";path.write_bytes(canonical_bytes([claim]));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-queue-claim-inventory",str(path),"e"*64,"112"],check=True,capture_output=True);self.assertEqual(canonical_bytes(active),rust.stdout.strip())
 def test_inventory_fails_closed_on_chain_or_status_tampering(self):
  claim=self.claim();broken=dict(claim);broken["sequence"]=1
  with self.assertRaises((ValueError,ValidationError)):build_task_queue_claim_inventory([broken],observed_epoch_sha256="e"*64,observed_elapsed_ms=1)
  inventory=build_task_queue_claim_inventory([claim],observed_epoch_sha256="e"*64,observed_elapsed_ms=1);inventory["entries"][0]["status"]="expired"
  with self.assertRaises(ValidationError):
   from ailig.validator import validate_task_queue_claim_inventory
   validate_task_queue_claim_inventory(inventory)
