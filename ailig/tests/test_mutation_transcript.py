from __future__ import annotations
import subprocess,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ailig.idempotency import derive_idempotency_key
from ailig.idempotency_journal import IdempotencyJournal
from ailig.mutation_plan import plan_namespace_bind
from ailig.mutation_state import initial_mutation_state,advance_mutation_state
from ailig.mutation_precondition import evaluate_mutation_precondition,prepare_commit_ready
from ailig.mutation_commit import prepare_commit_intent,resolve_commit_intent
from ailig.mutation_commit_journal import MutationCommitJournal
from ailig.mutation_state_journal import MutationStateJournal
from ailig.mutation_transcript import build_simulated_mutation_transcript,build_simulated_mutation_transcript_from_journals,persist_simulated_mutation_transcript_from_journals
from ailig.mutation_transcript_receipt_journal import MutationTranscriptReceiptJournal
from ailig.validator import canonical_bytes,canonical_hash

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"

class MutationTranscriptTests(unittest.TestCase):
 def artifacts(self,root):
  current="7"*64;request={"generation":"5"*64};key=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",request);reservation,_=IdempotencyJournal(root).reserve(key,now=100);plan=plan_namespace_bind(reservation,current,request);planned=initial_mutation_state(plan);approved=advance_mutation_state(planned,"approved","6"*64);unsigned={"schema":"ailig.read-effect/0.1","consumption_sha256":"9"*64,"operation":"namespace.read","namespace":plan["target"],"generation":current,"read_only":True};read={**unsigned,"effect_sha256":canonical_hash(unsigned)};evidence=evaluate_mutation_precondition(plan,read,observed_at=200);ready=prepare_commit_ready(plan,approved,evidence,now=205);intent=prepare_commit_intent(plan,ready,evidence,issued_at=206);outcome=resolve_commit_intent(intent,current,completed_at=207);return plan,planned,approved,read,evidence,ready,intent,outcome
 def test_complete_simulated_flow_has_ordered_hash_bound_transcript(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-") as root:
   transcript=build_simulated_mutation_transcript(*self.artifacts(root));self.assertEqual("simulated",transcript["result"]);self.assertFalse(transcript["changed"]);self.assertEqual(8,len(transcript["events"]))
 def test_swapped_or_foreign_artifact_is_rejected(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-") as root:
   artifacts=list(self.artifacts(root));artifacts[2],artifacts[5]=artifacts[5],artifacts[2]
   with self.assertRaises(ValueError):build_simulated_mutation_transcript(*artifacts)
 def test_rust_builder_is_canonical_byte_identical(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-parity-") as root:
   artifacts=self.artifacts(root);paths=[]
   for index,value in enumerate(artifacts):
    path=Path(root)/f"{index}.json";path.write_bytes(canonical_bytes(value));paths.append(str(path))
   completed=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-simulated-mutation-transcript",*paths],check=True,capture_output=True)
   self.assertEqual(canonical_bytes(build_simulated_mutation_transcript(*artifacts)),completed.stdout.strip())
 def test_reconstructs_only_from_complete_durable_journals(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-journal-") as root:
   plan,planned,approved,read_effect,evidence,ready,intent,outcome=self.artifacts(root)
   states=MutationStateJournal(root)
   for state in (planned,approved,ready):states.append(state)
   commits=MutationCommitJournal(root);commits.record_intent(intent);commits.record_outcome(intent,outcome)
   expected=build_simulated_mutation_transcript(plan,planned,approved,read_effect,evidence,ready,intent,outcome)
   self.assertEqual(expected,build_simulated_mutation_transcript_from_journals(root,plan,read_effect,evidence))
   (commits.outcomes/f"{intent['intent_sha256']}.json").unlink()
   with self.assertRaises(ValueError):build_simulated_mutation_transcript_from_journals(root,plan,read_effect,evidence)
 def test_observational_transaction_receipt_requires_durable_transcript(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-transaction-") as root:
   plan,planned,approved,read_effect,evidence,ready,intent,outcome=self.artifacts(root);states=MutationStateJournal(root)
   for state in (planned,approved,ready):states.append(state)
   commits=MutationCommitJournal(root);commits.record_intent(intent);commits.record_outcome(intent,outcome)
   first=persist_simulated_mutation_transcript_from_journals(root,plan,read_effect,evidence,recorded_at=300);second=persist_simulated_mutation_transcript_from_journals(root,plan,read_effect,evidence,recorded_at=301)
   self.assertTrue(first["persisted"]);self.assertTrue(first["created"]);self.assertFalse(second["created"]);self.assertFalse(first["apply"]);self.assertFalse(first["changed"]);self.assertEqual(first["transcript_sha256"],second["transcript_sha256"])
   paths=[]
   for name,value in (("plan",plan),("read",read_effect),("evidence",evidence)):
    path=Path(root)/f"{name}.json";path.write_bytes(canonical_bytes(value));paths.append(str(path))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","persist-simulated-mutation-transcript",root,*paths,"301"],check=True,capture_output=True)
   self.assertEqual(canonical_bytes(second),rust.stdout.strip())
   self.assertEqual([first,second],MutationTranscriptReceiptJournal(root).recover(plan["plan_sha256"]))
   recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-transcript-receipts",root,plan["plan_sha256"]],check=True,capture_output=True)
   self.assertEqual(canonical_bytes([first,second]),recovered.stdout.strip())
 def test_concurrent_transaction_has_one_creator_and_safe_replays(self):
  with tempfile.TemporaryDirectory(prefix="ailig-transcript-concurrent-") as root:
   plan,planned,approved,read_effect,evidence,ready,intent,outcome=self.artifacts(root);states=MutationStateJournal(root)
   for state in (planned,approved,ready):states.append(state)
   commits=MutationCommitJournal(root);commits.record_intent(intent);commits.record_outcome(intent,outcome)
   with ThreadPoolExecutor(max_workers=8) as pool:receipts=list(pool.map(lambda _:persist_simulated_mutation_transcript_from_journals(root,plan,read_effect,evidence,recorded_at=400),range(8)))
   self.assertEqual(1,sum(item["created"] for item in receipts));self.assertTrue(all(item["persisted"] and not item["apply"] and not item["changed"] for item in receipts));self.assertEqual(2,len(MutationTranscriptReceiptJournal(root).recover(plan["plan_sha256"])))
