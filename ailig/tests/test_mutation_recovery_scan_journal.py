from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_scan import persist_mutation_recovery_scan_session
from ailig.mutation_recovery_scan import scan_mutation_recovery_with_retry
from ailig.mutation_recovery_scan_journal import MutationRecoveryScanJournal,MutationRecoveryScanJournalError,RECOVERY_CONTEXT_SHA256
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryScanJournalTests(unittest.TestCase):
 def test_python_rust_persist_and_recover_same_session(self):
  with tempfile.TemporaryDirectory(prefix="ailig-scan-session-journal-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=3);journal=MutationRecoveryScanJournal(root);self.assertEqual([record],journal.recover());self.assertEqual(RECOVERY_CONTEXT_SHA256,record["context_sha256"]);self.assertEqual(record["session"]["attempts"][-1]["after_sha256"],record["storage_epoch_sha256"]);self.assertFalse(journal.record(record["session"])[1])
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","persist-mutation-recovery-scan-session",root,"3"],check=True,capture_output=True);self.assertEqual(canonical_bytes(record),rust.stdout.strip());recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-mutation-recovery-scan-sessions",root],check=True,capture_output=True);self.assertEqual(canonical_bytes([record]),recovered.stdout.strip())
 def test_partial_session_is_never_recovered_or_replaced(self):
  with tempfile.TemporaryDirectory(prefix="ailig-scan-session-journal-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);path=MutationRecoveryScanJournal(root).sessions/f"{record['record_sha256']}.json";path.write_bytes(b"{");journal=MutationRecoveryScanJournal(root)
   with self.assertRaisesRegex(MutationRecoveryScanJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationRecoveryScanJournalError,"unavailable"):journal.record(record["session"])
 def test_epoch_or_context_tampering_fails_closed(self):
  with tempfile.TemporaryDirectory(prefix="ailig-scan-session-journal-") as root:
   session=scan_mutation_recovery_with_retry(root,max_attempts=1);record=MutationRecoveryScanJournal(root).record(session)[0]
   for field in ("context_sha256","storage_epoch_sha256"):
    altered=dict(record);altered[field]="0"*64
    path=MutationRecoveryScanJournal(root).sessions/f"{record['record_sha256']}.json";path.write_bytes(canonical_bytes(altered))
    with self.assertRaisesRegex(MutationRecoveryScanJournalError,"corrupt"):MutationRecoveryScanJournal(root).recover()
    path.write_bytes(canonical_bytes(record))
 def test_selection_requires_exact_context_and_epoch_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-scan-session-journal-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);journal=MutationRecoveryScanJournal(root)
   selected=journal.select(record["context_sha256"],record["storage_epoch_sha256"]);self.assertTrue(selected["matched"]);self.assertEqual([record],selected["records"])
   missing=journal.select(record["context_sha256"],"0"*64);self.assertFalse(missing["matched"]);self.assertEqual([],missing["records"])
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","select-mutation-recovery-scan-sessions",root,record["context_sha256"],record["storage_epoch_sha256"]],check=True,capture_output=True);self.assertEqual(canonical_bytes(selected),rust.stdout.strip())
   with self.assertRaisesRegex(MutationRecoveryScanJournalError,"invalid"):journal.select("bad",record["storage_epoch_sha256"])
