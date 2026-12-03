from __future__ import annotations
import json,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ailig.mutation_transcript_journal import MutationTranscriptJournal,MutationTranscriptJournalError

FIXTURE=Path(__file__).parents[1]/"corpus"/"positive"/"complete.mutation-transcript.json"

class MutationTranscriptJournalTests(unittest.TestCase):
 def transcript(self):return json.loads(FIXTURE.read_text(encoding="utf-8"))
 def test_record_replay_and_recovery_are_idempotent(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-journal-") as root:
   journal=MutationTranscriptJournal(root);value=self.transcript();self.assertTrue(journal.record(value)[1]);self.assertFalse(journal.record(value)[1]);self.assertEqual([value],journal.recover())
 def test_concurrent_record_has_exactly_one_winner(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-journal-") as root:
   journal=MutationTranscriptJournal(root);value=self.transcript()
   with ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(lambda _:journal.record(value)[1],range(8)))
   self.assertEqual(1,sum(results));self.assertEqual([value],journal.recover())
 def test_partial_or_misnamed_record_is_never_recovered(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-journal-") as root:
   journal=MutationTranscriptJournal(root);value=self.transcript();path=journal.transcripts/f"{value['plan_sha256']}.json";path.write_bytes(b"{")
   with self.assertRaisesRegex(MutationTranscriptJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationTranscriptJournalError,"unavailable"):journal.record(value)
