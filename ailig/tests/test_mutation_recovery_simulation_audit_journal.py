from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_decision import decide_mutation_recovery
from ailig.mutation_recovery_scan import persist_mutation_recovery_scan_session
from ailig.mutation_recovery_scan_journal import MutationRecoveryScanJournal
from ailig.mutation_recovery_simulation_audit import persist_mutation_recovery_simulation_audit
from ailig.mutation_recovery_simulation_audit_journal import MutationRecoverySimulationAuditJournal,MutationRecoverySimulationAuditJournalError
from ailig.mutation_recovery_simulation_receipt import persist_mutation_recovery_simulation_with_receipt
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoverySimulationAuditJournalTests(unittest.TestCase):
 def prepare(self,root):
  record=persist_mutation_recovery_scan_session(root,max_attempts=1);decision=decide_mutation_recovery(MutationRecoveryScanJournal(root).select(record["context_sha256"],record["storage_epoch_sha256"]));created=persist_mutation_recovery_simulation_with_receipt(root,decision);persist_mutation_recovery_simulation_with_receipt(root,decision);return created["plan"]["plan_sha256"]
 def test_python_rust_checkpoint_and_recovery_are_identical(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-audit-journal-") as root:
   plan_sha256=self.prepare(root);audit=persist_mutation_recovery_simulation_audit(root,plan_sha256);journal=MutationRecoverySimulationAuditJournal(root);self.assertEqual([audit],journal.recover());self.assertFalse(journal.record(audit)[1]);rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","persist-mutation-recovery-simulation-audit",root,plan_sha256],check=True,capture_output=True);self.assertEqual(canonical_bytes(audit),rust.stdout.strip());recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-mutation-recovery-simulation-audits",root],check=True,capture_output=True);self.assertEqual(canonical_bytes([audit]),recovered.stdout.strip());self.assertTrue(audit["read_only"])
 def test_partial_checkpoint_blocks_recovery_and_replay(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-audit-journal-") as root:
   audit=persist_mutation_recovery_simulation_audit(root,self.prepare(root));journal=MutationRecoverySimulationAuditJournal(root);path=journal.audits/f"{audit['audit_sha256']}.json";path.write_bytes(b"{")
   with self.assertRaisesRegex(MutationRecoverySimulationAuditJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationRecoverySimulationAuditJournalError,"unavailable"):journal.record(audit)
