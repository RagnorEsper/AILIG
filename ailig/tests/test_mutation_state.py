from __future__ import annotations
import tempfile,unittest
from ailig.idempotency import derive_idempotency_key
from ailig.idempotency_journal import IdempotencyJournal
from ailig.mutation_plan import plan_namespace_bind
from ailig.mutation_state import advance_mutation_state,initial_mutation_state
from ailig.mutation_state import authorize_mutation_state
from ailig.authorization_journal import AuthorizationJournal
from ailig.validator import canonical_hash,load_json
from pathlib import Path

DECISION=Path(__file__).resolve().parents[1]/"corpus"/"positive"/"allowed.authorization-decision.json"

class MutationStateTests(unittest.TestCase):
 def make_plan(self,root):
  request={"generation":"5"*64};key=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",request)
  reservation,_=IdempotencyJournal(root).reserve(key,now=100)
  return plan_namespace_bind(reservation,None,request)
 def test_happy_path_is_pure_and_hash_chained(self):
  with tempfile.TemporaryDirectory(prefix="ailig-mutation-state-") as root:
   planned=initial_mutation_state(self.make_plan(root));approved=advance_mutation_state(planned,"approved","6"*64)
   ready=advance_mutation_state(approved,"commit-ready","8"*64);simulated=advance_mutation_state(ready,"simulated")
   self.assertEqual([0,1,2,3],[planned["sequence"],approved["sequence"],ready["sequence"],simulated["sequence"]])
   self.assertEqual(ready["state_sha256"],simulated["predecessor_sha256"])
   self.assertEqual("simulated",simulated["state"])
 def test_skips_replays_and_unauthorized_approval_fail_closed(self):
  with tempfile.TemporaryDirectory(prefix="ailig-mutation-state-") as root:
   planned=initial_mutation_state(self.make_plan(root))
   with self.assertRaisesRegex(ValueError,"invalid mutation state transition"):advance_mutation_state(planned,"commit-ready")
   with self.assertRaisesRegex(ValueError,"authority mismatch"):advance_mutation_state(planned,"approved")
   rejected=advance_mutation_state(planned,"rejected","7"*64)
   with self.assertRaisesRegex(ValueError,"invalid mutation state transition"):advance_mutation_state(rejected,"approved","6"*64)
 def test_approval_consumes_matching_bind_ticket_once(self):
  with tempfile.TemporaryDirectory(prefix="ailig-mutation-authority-") as root:
   plan=self.make_plan(root);planned=initial_mutation_state(plan);decision=load_json(DECISION)
   acceptance={**decision["acceptance"],"action":"namespace.bind"};acceptance["acceptance_sha256"]=canonical_hash({k:v for k,v in acceptance.items() if k!="acceptance_sha256"})
   policy={**decision["policy"],"capabilities":["namespace.bind","namespace.read","quota.evaluate"]};policy["policy_sha256"]=canonical_hash({k:v for k,v in policy.items() if k!="policy_sha256"})
   unsigned={"schema":"ailig.authorization-decision/0.1","acceptance":acceptance,"policy":policy,"capability":"namespace.bind","allowed":True,"reasons":[]}
   authorized={**unsigned,"decision_sha256":canonical_hash(unsigned)}
   ticket=AuthorizationJournal(root).record(authorized,now=1_700_000_110,ttl=60)["ticket"]
   approved=authorize_mutation_state(root,plan,planned,ticket,now=1_700_000_120)
   self.assertEqual("approved",approved["state"]);self.assertIsNotNone(approved["authority_sha256"])
   with self.assertRaisesRegex(ValueError,"already consumed"):authorize_mutation_state(root,plan,planned,ticket,now=1_700_000_121)
