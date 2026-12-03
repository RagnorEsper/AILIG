from __future__ import annotations
import json,subprocess,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ailig.mutation_commit import resolve_commit_intent
from ailig.mutation_commit_journal import MutationCommitJournal,MutationCommitJournalError
from ailig.mutation_pending_policy import plan_pending_action
from ailig.validator import load_json

CORPUS=Path(__file__).resolve().parents[1]/"corpus"/"positive"
ROOT=Path(__file__).resolve().parents[2];RUST_MANIFEST=ROOT/"ailig"/"validator-rs"/"Cargo.toml"

class MutationCommitJournalTests(unittest.TestCase):
 def artifacts(self,root):
  return load_json(CORPUS/"prepared.mutation-commit-intent.json"),load_json(CORPUS/"simulated.mutation-commit-outcome.json")
 def test_replay_is_stable_and_recovery_counts_integral_records(self):
  with tempfile.TemporaryDirectory(prefix="ailig-commit-journal-") as root:
   intent,outcome=self.artifacts(root);journal=MutationCommitJournal(root);self.assertTrue(journal.record_intent(intent)[1]);self.assertFalse(journal.record_intent(intent)[1]);self.assertTrue(journal.record_outcome(intent,outcome)[1]);self.assertFalse(journal.record_outcome(intent,outcome)[1]);self.assertEqual({"intents":1,"resolved":1,"pending":0},journal.recover())
 def test_concurrent_conflicting_resolution_has_one_winner(self):
  with tempfile.TemporaryDirectory(prefix="ailig-commit-journal-") as root:
   intent,outcome=self.artifacts(root);journal=MutationCommitJournal(root);journal.record_intent(intent);aborted=resolve_commit_intent(intent,"8"*64,completed_at=207)
   def write(item):
    try:journal.record_outcome(intent,item);return True
    except MutationCommitJournalError:return False
   with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual([False,True],sorted(pool.map(write,[outcome,aborted])))
 def test_orphan_and_corruption_fail_closed(self):
  with tempfile.TemporaryDirectory(prefix="ailig-commit-journal-") as root:
   intent,outcome=self.artifacts(root);journal=MutationCommitJournal(root);path=Path(root)/"mutation-commit-outcomes"/f"{intent['intent_sha256']}.json";path.write_text(__import__('json').dumps(outcome),encoding="utf-8")
   with self.assertRaisesRegex(MutationCommitJournalError,"orphan"):journal.recover()
 def test_every_persistence_boundary_is_fail_closed_and_observational(self):
  intent,outcome=self.artifacts(None)
  with self.subTest(boundary="before-intent"),tempfile.TemporaryDirectory(prefix="ailig-commit-boundary-") as root:
   journal=MutationCommitJournal(root);self.assertEqual({"intents":0,"resolved":0,"pending":0},journal.recover());self.assertEqual([],list((Path(root)/"mutation-commit-outcomes").glob("*.json")))
  with self.subTest(boundary="partial-intent"),tempfile.TemporaryDirectory(prefix="ailig-commit-boundary-") as root:
   journal=MutationCommitJournal(root);(Path(root)/"mutation-commit-intents"/f"{intent['intent_sha256']}.json").write_bytes(b'{')
   with self.assertRaisesRegex(MutationCommitJournalError,"corrupt"):journal.recover()
  with self.subTest(boundary="after-intent"),tempfile.TemporaryDirectory(prefix="ailig-commit-boundary-") as root:
   journal=MutationCommitJournal(root);journal.record_intent(intent);self.assertEqual({"intents":1,"resolved":0,"pending":1},journal.recover());self.assertEqual([],list((Path(root)/"mutation-commit-outcomes").glob("*.json")))
  with self.subTest(boundary="partial-outcome"),tempfile.TemporaryDirectory(prefix="ailig-commit-boundary-") as root:
   journal=MutationCommitJournal(root);journal.record_intent(intent);(Path(root)/"mutation-commit-outcomes"/f"{intent['intent_sha256']}.json").write_bytes(b'{')
   with self.assertRaisesRegex(MutationCommitJournalError,"corrupt"):journal.recover()
  with self.subTest(boundary="after-outcome"),tempfile.TemporaryDirectory(prefix="ailig-commit-boundary-") as root:
   journal=MutationCommitJournal(root);journal.record_intent(intent);journal.record_outcome(intent,outcome);before=list((Path(root)/"mutation-commit-outcomes").glob("*.json"));self.assertEqual({"intents":1,"resolved":1,"pending":0},journal.recover());self.assertEqual(before,list((Path(root)/"mutation-commit-outcomes").glob("*.json")))
 def test_simulated_abort_requires_explicit_allowed_expired_action(self):
  with tempfile.TemporaryDirectory(prefix="ailig-commit-abort-") as root:
   intent,_=self.artifacts(root);journal=MutationCommitJournal(root);journal.record_intent(intent);early=plan_pending_action(intent,"abort-simulated",observed_at=216)
   with self.assertRaisesRegex(MutationCommitJournalError,"does not authorize"):journal.record_simulated_abort(intent,early)
   action=plan_pending_action(intent,"abort-simulated",observed_at=217);outcome,created=journal.record_simulated_abort(intent,action);self.assertTrue(created);self.assertEqual(("aborted","expired",False),(outcome["status"],outcome["reason"],outcome["changed"]));self.assertEqual({"intents":1,"resolved":1,"pending":0},journal.recover())
 def test_interruption_after_action_remains_visible_and_pending(self):
  with tempfile.TemporaryDirectory(prefix="ailig-commit-action-boundary-") as root:
   intent,_=self.artifacts(root);journal=MutationCommitJournal(root);journal.record_intent(intent);action=plan_pending_action(intent,"abort-simulated",observed_at=217);journal._persist_once(journal.actions/f"{intent['intent_sha256']}.json",action,"pending action")
   self.assertEqual({"intents":1,"resolved":0,"pending":1},journal.recover());inventory=journal.inspect_pending(observed_at=218);self.assertTrue(inventory["read_only"]);self.assertEqual(action["action_sha256"],inventory["entries"][0]["action_sha256"]);self.assertEqual([],list(journal.outcomes.glob("*.json")))
 def test_pending_inventory_excludes_resolved_and_tracks_expiry(self):
  with tempfile.TemporaryDirectory(prefix="ailig-pending-inventory-") as root:
   intent,outcome=self.artifacts(root);journal=MutationCommitJournal(root);journal.record_intent(intent);self.assertEqual("pending",journal.inspect_pending(observed_at=216)["entries"][0]["status"]);self.assertEqual("expired",journal.inspect_pending(observed_at=217)["entries"][0]["status"]);journal.record_outcome(intent,outcome);self.assertEqual([],journal.inspect_pending(observed_at=218)["entries"])
 def test_filters_are_deterministic_and_python_rust_bytes_match(self):
  with tempfile.TemporaryDirectory(prefix="ailig-pending-parity-") as root:
   intent,_=self.artifacts(root);journal=MutationCommitJournal(root);journal.record_intent(intent);self.assertEqual([],journal.inspect_pending(observed_at=217,status_filter="pending")["entries"]);expected=journal.inspect_pending(observed_at=217,status_filter="expired");self.assertEqual(1,len(expected["entries"]))
   completed=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inspect-pending",root,"217","expired"],check=True,capture_output=True,text=True)
   from ailig.validator import canonical_bytes
   self.assertEqual(canonical_bytes(expected),canonical_bytes(json.loads(completed.stdout)))
