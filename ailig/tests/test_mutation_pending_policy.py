from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_pending_policy import plan_pending_action
from ailig.validator import canonical_bytes,load_json

INTENT=Path(__file__).resolve().parents[1]/"corpus"/"positive"/"prepared.mutation-commit-intent.json"
ROOT=Path(__file__).resolve().parents[2];RUST_MANIFEST=ROOT/"ailig"/"validator-rs"/"Cargo.toml"
class MutationPendingPolicyTests(unittest.TestCase):
 def test_inspect_is_observational_before_and_after_expiry(self):
  intent=load_json(INTENT)
  for now,status in [(210,"pending"),(217,"expired")]:
   action=plan_pending_action(intent,"inspect",observed_at=now);self.assertTrue(action["allowed"]);self.assertFalse(action["apply"]);self.assertEqual(status,action["intent_status"])
 def test_abort_simulated_requires_expiry(self):
  intent=load_json(INTENT);early=plan_pending_action(intent,"abort-simulated",observed_at=216);self.assertFalse(early["allowed"]);self.assertEqual("intent_not_expired",early["reason"])
  expired=plan_pending_action(intent,"abort-simulated",observed_at=217);self.assertTrue(expired["allowed"]);self.assertIsNone(expired["reason"]);self.assertFalse(expired["apply"])
 def test_python_and_rust_decisions_are_byte_identical(self):
  intent=load_json(INTENT)
  with tempfile.TemporaryDirectory(prefix="ailig-pending-parity-") as root:
   path=Path(root)/"intent.json";path.write_bytes(canonical_bytes(intent));completed=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","plan-pending-action",str(path),"abort-simulated","217"],check=True,capture_output=True,text=True)
   self.assertEqual(canonical_bytes(plan_pending_action(intent,"abort-simulated",observed_at=217)),canonical_bytes(json.loads(completed.stdout)))
