from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.retry_plan import plan_retry
from ailig.validator import canonical_bytes,canonical_hash,load_json

ROOT=Path(__file__).resolve().parents[1]/"corpus"/"positive"
POLICY=load_json(ROOT/"bounded.retry-policy.json")
SUCCESS=load_json(ROOT/"success.effect-outcome.json")
PERMANENT=load_json(ROOT/"failure.effect-outcome.json")
RUST_MANIFEST=Path(__file__).resolve().parents[1]/"validator-rs"/"Cargo.toml"

def transient():
 unsigned={"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":"3"*64,"status":"error","effect":None,"error":{"code":"store_unavailable","retryable":True}}
 return {**unsigned,"outcome_sha256":canonical_hash(unsigned)}

class RetryPlanTests(unittest.TestCase):
 def test_stops_on_success_and_permanent_failure(self):
  self.assertEqual(("stop","success",[]),tuple(plan_retry(POLICY,SUCCESS)[key] for key in ("decision","reason","delays_ms")))
  self.assertEqual(("stop","non_retryable",[]),tuple(plan_retry(POLICY,PERMANENT)[key] for key in ("decision","reason","delays_ms")))
 def test_calculates_bounded_transient_schedule_without_execution(self):
  plan=plan_retry(POLICY,transient()); self.assertEqual("retry",plan["decision"]); self.assertEqual([250,500],plan["delays_ms"])
  unsigned={key:value for key,value in plan.items() if key!="plan_sha256"}; self.assertEqual(canonical_hash(unsigned),plan["plan_sha256"])
 def test_python_and_rust_plans_are_byte_identical(self):
  with tempfile.TemporaryDirectory(prefix="ailig-retry-diff-") as base:
   policy_path=Path(base)/"policy.json"; policy_path.write_bytes(canonical_bytes(POLICY)); outcome_path=Path(base)/"outcome.json"
   for outcome in (SUCCESS,PERMANENT,transient()):
    outcome_path.write_bytes(canonical_bytes(outcome))
    completed=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","retry-plan",str(policy_path),str(outcome_path)],check=True,capture_output=True)
    self.assertEqual(canonical_bytes(plan_retry(POLICY,outcome)),completed.stdout.strip())
