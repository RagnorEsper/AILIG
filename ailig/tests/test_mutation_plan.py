from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.idempotency import derive_idempotency_key
from ailig.idempotency_journal import IdempotencyJournal
from ailig.mutation_plan import plan_namespace_bind
from ailig.validator import canonical_bytes

ROOT=Path(__file__).resolve().parents[2]
RUST_MANIFEST=ROOT/"ailig"/"validator-rs"/"Cargo.toml"

class MutationPlanTests(unittest.TestCase):
 def test_plan_binds_reservation_request_and_precondition_without_write(self):
  request={"generation":"5"*64};key=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",request)
  with tempfile.TemporaryDirectory(prefix="ailig-mutation-plan-") as root:
   reservation,_=IdempotencyJournal(root).reserve(key,now=100);plan=plan_namespace_bind(reservation,None,request)
   self.assertTrue(plan["dry_run"]);self.assertIsNone(plan["precondition"]["current_generation"]);self.assertEqual(request,plan["request"])
   self.assertEqual([reservation["reservation_sha256"]],IdempotencyJournal(root).pending())
   with self.assertRaisesRegex(ValueError,"does not match"):plan_namespace_bind(reservation,None,{"generation":"6"*64})

 def test_python_and_rust_plans_are_byte_identical(self):
  request={"generation":"5"*64};key=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",request)
  with tempfile.TemporaryDirectory(prefix="ailig-mutation-parity-") as root:
   reservation,_=IdempotencyJournal(root).reserve(key,now=100)
   reservation_path=Path(root)/"reservation.json";request_path=Path(root)/"request.json"
   reservation_path.write_bytes(canonical_bytes(reservation));request_path.write_bytes(canonical_bytes(request))
   completed=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","plan-namespace-bind",str(reservation_path),"null",str(request_path)],check=True,capture_output=True,text=True)
   rust_plan=json.loads(completed.stdout);python_plan=plan_namespace_bind(reservation,None,request)
   self.assertEqual(canonical_bytes(python_plan),canonical_bytes(rust_plan))
   self.assertEqual(python_plan["plan_sha256"],rust_plan["plan_sha256"])

 def test_no_public_mutation_plan_application_surface_exists(self):
  sources="\n".join((ROOT/relative).read_text(encoding="utf-8") for relative in ["ailig/validator-rs/src/api.rs","ailig/validator-rs/src/lib.rs","ailig/validator-rs/src/cli.rs"])
  for forbidden in ["apply_mutation_plan","execute_mutation_plan","commit_mutation_plan","apply-mutation-plan"]:
   self.assertNotIn(forbidden,sources)
