from __future__ import annotations
import json,subprocess,tempfile,threading,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ailig.mutation_recovery_decision import decide_mutation_recovery
from ailig.mutation_recovery_scan import persist_mutation_recovery_scan_session
from ailig.mutation_recovery_scan_journal import MutationRecoveryScanJournal
from ailig.mutation_recovery_simulation_plan import persist_mutation_recovery_simulation_plan
from ailig.mutation_recovery_simulation_plan_journal import MutationRecoverySimulationPlanJournal,MutationRecoverySimulationPlanJournalError
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoverySimulationPlanJournalTests(unittest.TestCase):
 def decision(self,root):
  record=persist_mutation_recovery_scan_session(root,max_attempts=1);return decide_mutation_recovery(MutationRecoveryScanJournal(root).select(record["context_sha256"],record["storage_epoch_sha256"]))
 def test_python_rust_replay_is_byte_identical_and_idempotent(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-plan-journal-") as root:
   decision=self.decision(root);plan=persist_mutation_recovery_simulation_plan(root,decision);journal=MutationRecoverySimulationPlanJournal(root);self.assertEqual([plan],journal.recover());self.assertFalse(journal.record(plan)[1]);path=Path(root)/"decision.json";path.write_bytes(canonical_bytes(decision))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","persist-mutation-recovery-simulation-plan",root,str(path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(plan),rust.stdout.strip());recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-mutation-recovery-simulation-plans",root],check=True,capture_output=True);self.assertEqual(canonical_bytes([plan]),recovered.stdout.strip())
 def test_partial_plan_blocks_recovery_and_replay(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-plan-journal-") as root:
   plan=persist_mutation_recovery_simulation_plan(root,self.decision(root));journal=MutationRecoverySimulationPlanJournal(root);path=journal.plans/f"{plan['plan_sha256']}.json";path.write_bytes(b"{")
   with self.assertRaisesRegex(MutationRecoverySimulationPlanJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationRecoverySimulationPlanJournalError,"unavailable"):journal.record(plan)
 def test_cross_runtime_concurrency_has_one_creator_and_no_empty_final(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-plan-race-") as source,tempfile.TemporaryDirectory(prefix="ailig-recovery-plan-race-journal-") as root:
   plan=persist_mutation_recovery_simulation_plan(source,self.decision(source));plan_path=Path(source)/"plan.json";plan_path.write_bytes(canonical_bytes(plan));journal=MutationRecoverySimulationPlanJournal(root);barrier=threading.Barrier(12)
   def python_writer():barrier.wait();return journal.record(plan)[1]
   def rust_writer():
    barrier.wait();result=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-mutation-recovery-simulation-plan",root,str(plan_path)],check=True,capture_output=True);return json.loads(result.stdout)["created"]
   with ThreadPoolExecutor(max_workers=12) as pool:created=list(pool.map(lambda function:function(),[python_writer]*6+[rust_writer]*6))
   self.assertEqual(1,sum(created));finals=list(journal.plans.glob("*.json"));self.assertEqual(1,len(finals));self.assertGreater(finals[0].stat().st_size,0);self.assertEqual(canonical_bytes(plan),finals[0].read_bytes());self.assertEqual([],list(journal.plans.glob(".pending-*")));self.assertEqual([plan],journal.recover())
