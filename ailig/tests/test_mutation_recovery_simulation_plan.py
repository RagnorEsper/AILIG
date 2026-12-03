from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_decision import decide_mutation_recovery
from ailig.mutation_recovery_scan import persist_mutation_recovery_scan_session
from ailig.mutation_recovery_scan_journal import MutationRecoveryScanJournal
from ailig.mutation_recovery_simulation_plan import plan_mutation_recovery_simulation
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoverySimulationPlanTests(unittest.TestCase):
 def rust(self,root,decision,expected):
  path=Path(root)/"decision.json";path.write_bytes(canonical_bytes(decision));result=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","plan-mutation-recovery-simulation",str(path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),result.stdout.strip())
 def test_ready_decision_derives_non_applying_targets(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-plan-") as root:
   plan_id="1"*64;(Path(root)/"mutation-states"/plan_id).mkdir(parents=True)
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);selection=MutationRecoveryScanJournal(root).select(record["context_sha256"],record["storage_epoch_sha256"]);decision=decide_mutation_recovery(selection);plan=plan_mutation_recovery_simulation(decision)
   self.assertEqual(("planned",False,False),(plan["status"],plan["apply"],plan["changed"]));self.assertEqual([plan_id],[target["plan_sha256"] for target in plan["targets"]]);self.assertEqual("inspect_missing_artifacts",plan["targets"][0]["recommendation"]);self.rust(root,decision,plan)
 def test_blocked_decision_cannot_expose_targets(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-plan-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);selection=MutationRecoveryScanJournal(root).select(record["context_sha256"],"0"*64);decision=decide_mutation_recovery(selection);plan=plan_mutation_recovery_simulation(decision)
   self.assertEqual(("blocked",[],False),(plan["status"],plan["targets"],plan["apply"]));self.rust(root,decision,plan)
