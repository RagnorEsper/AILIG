from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_decision import decide_mutation_recovery
from ailig.mutation_recovery_scan import persist_mutation_recovery_scan_session
from ailig.mutation_recovery_scan_journal import MutationRecoveryScanJournal
from ailig.mutation_recovery_simulation_receipt import persist_mutation_recovery_simulation_with_receipt
from ailig.mutation_recovery_simulation_receipt_journal import MutationRecoverySimulationReceiptJournal,MutationRecoverySimulationReceiptJournalError
from ailig.validator import canonical_bytes,validate_mutation_recovery_simulation_receipt

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoverySimulationReceiptTests(unittest.TestCase):
 def test_creation_and_replay_receipts_are_self_contained_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-receipt-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);decision=decide_mutation_recovery(MutationRecoveryScanJournal(root).select(record["context_sha256"],record["storage_epoch_sha256"]));created=persist_mutation_recovery_simulation_with_receipt(root,decision);replayed=persist_mutation_recovery_simulation_with_receipt(root,decision)
   self.assertTrue(created["created"]);self.assertFalse(replayed["created"]);self.assertEqual(created["plan"],replayed["plan"]);self.assertNotEqual(created["receipt_sha256"],replayed["receipt_sha256"]);path=Path(root)/"decision.json";path.write_bytes(canonical_bytes(decision))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","persist-mutation-recovery-simulation-receipt",root,str(path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(replayed),rust.stdout.strip())
   journal=MutationRecoverySimulationReceiptJournal(root);expected=sorted([created,replayed],key=lambda receipt:receipt["receipt_sha256"]);self.assertEqual(expected,journal.recover());recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-mutation-recovery-simulation-receipts",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),recovered.stdout.strip())
   plan_path=Path(root)/"mutation-recovery-simulation-plans"/f"{created['plan']['plan_sha256']}.json";plan_path.unlink();self.assertEqual(replayed,validate_mutation_recovery_simulation_receipt(replayed))
 def test_partial_receipt_blocks_recovery_and_replay(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-receipt-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);decision=decide_mutation_recovery(MutationRecoveryScanJournal(root).select(record["context_sha256"],record["storage_epoch_sha256"]));receipt=persist_mutation_recovery_simulation_with_receipt(root,decision);journal=MutationRecoverySimulationReceiptJournal(root);path=journal.receipts/f"{receipt['receipt_sha256']}.json";path.write_bytes(b"{")
   with self.assertRaisesRegex(MutationRecoverySimulationReceiptJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationRecoverySimulationReceiptJournalError,"unavailable"):journal.record(receipt)
