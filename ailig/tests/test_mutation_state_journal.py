from __future__ import annotations
import tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ailig.idempotency import derive_idempotency_key
from ailig.idempotency_journal import IdempotencyJournal
from ailig.mutation_plan import plan_namespace_bind
from ailig.mutation_state import initial_mutation_state,advance_mutation_state
from ailig.mutation_state_journal import MutationStateJournal,MutationStateJournalError

class MutationStateJournalTests(unittest.TestCase):
 def chain(self,root):
  request={"generation":"5"*64};key=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",request);reservation,_=IdempotencyJournal(root).reserve(key,now=100)
  planned=initial_mutation_state(plan_namespace_bind(reservation,None,request));approved=advance_mutation_state(planned,"approved","6"*64);return planned,approved
 def test_append_and_recovery_preserve_exact_chain(self):
  with tempfile.TemporaryDirectory(prefix="ailig-mutation-journal-") as root:
   planned,approved=self.chain(root);journal=MutationStateJournal(root);journal.append(planned);journal.append(approved)
   self.assertEqual([planned,approved],MutationStateJournal(root).load(planned["plan_sha256"]))
   with self.assertRaisesRegex(MutationStateJournalError,"sequence mismatch"):journal.append(approved)
 def test_gap_corruption_and_wrong_predecessor_fail_closed(self):
  with tempfile.TemporaryDirectory(prefix="ailig-mutation-journal-") as root:
   planned,approved=self.chain(root);journal=MutationStateJournal(root)
   with self.assertRaisesRegex(MutationStateJournalError,"sequence mismatch"):journal.append(approved)
   journal.append(planned);path=next((Path(root)/"mutation-states"/planned["plan_sha256"]).glob("*.json"));path.write_text("{}",encoding="utf-8")
   with self.assertRaisesRegex(MutationStateJournalError,"corrupt"):journal.load(planned["plan_sha256"])
 def test_concurrent_fork_has_exactly_one_winner(self):
  with tempfile.TemporaryDirectory(prefix="ailig-mutation-journal-") as root:
   planned,approved=self.chain(root);journal=MutationStateJournal(root);journal.append(planned)
   rejected=advance_mutation_state(planned,"rejected","7"*64)
   def append(item):
    try:journal.append(item);return True
    except MutationStateJournalError:return False
   with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual([False,True],sorted(pool.map(append,[approved,rejected])))
   self.assertEqual(2,len(journal.load(planned["plan_sha256"])))
