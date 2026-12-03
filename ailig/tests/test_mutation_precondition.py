from __future__ import annotations
import tempfile,unittest
from ailig.idempotency import derive_idempotency_key
from ailig.idempotency_journal import IdempotencyJournal
from ailig.mutation_plan import plan_namespace_bind
from ailig.mutation_state import initial_mutation_state,advance_mutation_state
from ailig.mutation_precondition import evaluate_mutation_precondition,prepare_commit_ready
from ailig.validator import canonical_hash

class MutationPreconditionTests(unittest.TestCase):
 def setup_chain(self,root,current):
  request={"generation":"5"*64};key=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",request);reservation,_=IdempotencyJournal(root).reserve(key,now=100)
  plan=plan_namespace_bind(reservation,current,request);planned=initial_mutation_state(plan);approved=advance_mutation_state(planned,"approved","6"*64);return plan,approved
 def test_matching_observation_is_required_for_commit_ready(self):
  with tempfile.TemporaryDirectory(prefix="ailig-precondition-") as root:
   plan,approved=self.setup_chain(root,"7"*64);read=self.read_effect(plan,"7"*64);evidence=evaluate_mutation_precondition(plan,read,observed_at=200)
   ready=prepare_commit_ready(plan,approved,evidence,now=210);self.assertEqual("commit-ready",ready["state"]);self.assertEqual(evidence["evidence_sha256"],ready["authority_sha256"])
 def test_changed_generation_blocks_transition_but_returns_evidence(self):
  with tempfile.TemporaryDirectory(prefix="ailig-precondition-") as root:
   plan,approved=self.setup_chain(root,"7"*64);evidence=evaluate_mutation_precondition(plan,self.read_effect(plan,"8"*64),observed_at=200);self.assertFalse(evidence["matches"])
   with self.assertRaisesRegex(ValueError,"precondition changed"):prepare_commit_ready(plan,approved,evidence,now=210)
 def test_wrong_namespace_and_expired_evidence_fail_closed(self):
  with tempfile.TemporaryDirectory(prefix="ailig-precondition-") as root:
   plan,approved=self.setup_chain(root,"7"*64);wrong=self.read_effect(plan,"7"*64,namespace="games.other")
   with self.assertRaisesRegex(ValueError,"scope mismatch"):evaluate_mutation_precondition(plan,wrong,observed_at=200)
   evidence=evaluate_mutation_precondition(plan,self.read_effect(plan,"7"*64),observed_at=200,ttl=5)
   with self.assertRaisesRegex(ValueError,"not fresh"):prepare_commit_ready(plan,approved,evidence,now=206)
 def read_effect(self,plan,generation,namespace=None):
  unsigned={"schema":"ailig.read-effect/0.1","consumption_sha256":"9"*64,"operation":"namespace.read","namespace":namespace or plan["target"],"generation":generation,"read_only":True}
  return {**unsigned,"effect_sha256":canonical_hash(unsigned)}
