from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_decision import decide_mutation_recovery
from ailig.mutation_recovery_scan import persist_mutation_recovery_scan_session
from ailig.mutation_recovery_scan_journal import MutationRecoveryScanJournal
from ailig.mutation_recovery_simulation_audit import audit_mutation_recovery_simulation_receipts
from ailig.mutation_recovery_simulation_receipt import persist_mutation_recovery_simulation_with_receipt
from ailig.mutation_recovery_simulation_receipt_journal import MutationRecoverySimulationReceiptJournal
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoverySimulationAuditTests(unittest.TestCase):
 def test_creation_and_replay_are_verified_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-audit-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);decision=decide_mutation_recovery(MutationRecoveryScanJournal(root).select(record["context_sha256"],record["storage_epoch_sha256"]));created=persist_mutation_recovery_simulation_with_receipt(root,decision);replayed=persist_mutation_recovery_simulation_with_receipt(root,decision);receipts=MutationRecoverySimulationReceiptJournal(root).recover();audit=audit_mutation_recovery_simulation_receipts(created["plan"]["plan_sha256"],receipts)
   self.assertEqual(("verified","creation_and_replay"),(audit["status"],audit["reason"]));self.assertEqual(2,len(audit["receipts"]));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","audit-mutation-recovery-simulation-receipts",root,created["plan"]["plan_sha256"]],check=True,capture_output=True);self.assertEqual(canonical_bytes(audit),rust.stdout.strip());missing=audit_mutation_recovery_simulation_receipts(created["plan"]["plan_sha256"],[replayed]);self.assertEqual(("blocked","missing_creation"),(missing["status"],missing["reason"]));self.assertTrue(created["created"])
 def test_unknown_plan_is_explicitly_blocked(self):
  audit=audit_mutation_recovery_simulation_receipts("0"*64,[]);self.assertEqual(("blocked","no_receipts",[]),(audit["status"],audit["reason"],audit["receipts"]))
