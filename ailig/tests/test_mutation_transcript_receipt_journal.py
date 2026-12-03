from __future__ import annotations
import json,tempfile,unittest
from pathlib import Path
from ailig.mutation_transcript_journal import MutationTranscriptJournal
from ailig.mutation_transcript_receipt_journal import MutationTranscriptReceiptJournal,MutationTranscriptReceiptJournalError

CORPUS=Path(__file__).parents[1]/"corpus"/"positive"
class MutationTranscriptReceiptJournalTests(unittest.TestCase):
 def artifacts(self):return tuple(json.loads((CORPUS/name).read_text(encoding="utf-8")) for name in ("complete.mutation-transcript.json","persisted.mutation-transcript-receipt.json"))
 def test_receipt_is_recovered_without_reexecution(self):
  with tempfile.TemporaryDirectory(prefix="ailig-receipt-journal-") as root:
   transcript,receipt=self.artifacts();MutationTranscriptJournal(root).record(transcript);journal=MutationTranscriptReceiptJournal(root);self.assertTrue(journal.record(receipt)[1]);self.assertFalse(journal.record(receipt)[1]);self.assertEqual([receipt],journal.recover(transcript["plan_sha256"]))
 def test_transcript_only_boundary_is_explicitly_incomplete(self):
  with tempfile.TemporaryDirectory(prefix="ailig-receipt-journal-") as root:
   transcript,receipt=self.artifacts();MutationTranscriptJournal(root).record(transcript);journal=MutationTranscriptReceiptJournal(root);self.assertEqual([],journal.recover(transcript["plan_sha256"]));(journal.receipts/f"{receipt['receipt_sha256']}.json").write_bytes(b"{")
   with self.assertRaisesRegex(MutationTranscriptReceiptJournalError,"corrupt"):journal.recover()
