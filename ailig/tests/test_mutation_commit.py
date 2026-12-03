from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.idempotency import derive_idempotency_key
from ailig.idempotency_journal import IdempotencyJournal
from ailig.mutation_plan import plan_namespace_bind
from ailig.mutation_state import initial_mutation_state,advance_mutation_state
from ailig.mutation_precondition import evaluate_mutation_precondition,prepare_commit_ready
from ailig.mutation_commit import prepare_commit_intent,resolve_commit_intent
from ailig.validator import canonical_bytes,canonical_hash

ROOT=Path(__file__).resolve().parents[2];RUST_MANIFEST=ROOT/"ailig"/"validator-rs"/"Cargo.toml"

class MutationCommitTests(unittest.TestCase):
 def setup(self,root):
  current="7"*64;request={"generation":"5"*64};key=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",request);reservation,_=IdempotencyJournal(root).reserve(key,now=100);plan=plan_namespace_bind(reservation,current,request);planned=initial_mutation_state(plan);approved=advance_mutation_state(planned,"approved","6"*64)
  unsigned={"schema":"ailig.read-effect/0.1","consumption_sha256":"9"*64,"operation":"namespace.read","namespace":plan["target"],"generation":current,"read_only":True};read={**unsigned,"effect_sha256":canonical_hash(unsigned)};evidence=evaluate_mutation_precondition(plan,read,observed_at=200);ready=prepare_commit_ready(plan,approved,evidence,now=205);return plan,ready,evidence,current
 def test_two_phases_can_only_simulate_without_change(self):
  with tempfile.TemporaryDirectory(prefix="ailig-commit-") as root:
   plan,ready,evidence,current=self.setup(root);intent=prepare_commit_intent(plan,ready,evidence,issued_at=206);outcome=resolve_commit_intent(intent,current,completed_at=207)
   self.assertFalse(intent["apply"]);self.assertEqual("simulated",outcome["status"]);self.assertFalse(outcome["changed"])
 def test_conflict_and_expiry_abort(self):
  with tempfile.TemporaryDirectory(prefix="ailig-commit-") as root:
   plan,ready,evidence,current=self.setup(root);intent=prepare_commit_intent(plan,ready,evidence,issued_at=206,ttl=2)
   self.assertEqual("precondition_changed",resolve_commit_intent(intent,"8"*64,completed_at=207)["reason"])
   self.assertEqual("expired",resolve_commit_intent(intent,current,completed_at=209)["reason"])
 def test_python_and_rust_artifacts_are_byte_identical(self):
  with tempfile.TemporaryDirectory(prefix="ailig-commit-parity-") as root:
   plan,ready,evidence,current=self.setup(root);paths=[]
   for name,value in [("plan",plan),("state",ready),("evidence",evidence)]:
    path=Path(root)/f"{name}.json";path.write_bytes(canonical_bytes(value));paths.append(path)
   made=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","prepare-commit-intent",*[str(p) for p in paths],"206","10"],check=True,capture_output=True,text=True)
   rust_intent=json.loads(made.stdout);python_intent=prepare_commit_intent(plan,ready,evidence,issued_at=206)
   self.assertEqual(canonical_bytes(python_intent),canonical_bytes(rust_intent))
   intent_path=Path(root)/"intent.json";intent_path.write_bytes(canonical_bytes(rust_intent))
   resolved=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","resolve-commit-intent",str(intent_path),current,"207"],check=True,capture_output=True,text=True)
   self.assertEqual(canonical_bytes(resolve_commit_intent(python_intent,current,completed_at=207)),canonical_bytes(json.loads(resolved.stdout)))
 def test_public_surface_has_no_mutation_apply_adapter(self):
  sources="\n".join((ROOT/path).read_text(encoding="utf-8") for path in ["ailig/validator-rs/src/api.rs","ailig/validator-rs/src/lib.rs","ailig/validator-rs/src/cli.rs"])
  for forbidden in ["apply_mutation","apply-mutation","commit_write","commit-write","changed:true"]:self.assertNotIn(forbidden,sources.lower())
