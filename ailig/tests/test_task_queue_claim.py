from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.async_task import build_async_task
from ailig.executor_capacity import build_executor_capacity
from ailig.resource_budget import build_resource_budget
from ailig.task_admission import decide_scheduled_task_admission
from ailig.task_queue import build_task_queue_entry
from ailig.task_queue_claim import TaskQueueClaimJournal,build_task_queue_claim
from ailig.task_queue_inventory import build_task_queue_inventory
from ailig.task_queue_selection import select_task_queue_entry
from ailig.task_schedule import build_task_schedule
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskQueueClaimTests(unittest.TestCase):
 def artifacts(self):
  budget=build_resource_budget(max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1);task=build_async_task(operation="project.run-tests",arguments={},resource_budget=budget,idempotency_key_sha256="a"*64,dependencies=[]);capacity=build_executor_capacity(executor_id="executor.local",observed_epoch_sha256="e"*64,max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1,queue_capacity=4,queue_depth=0,recovery_reserved=1,supports_hard_budget=True);schedule=build_task_schedule(observed_epoch_sha256="e"*64,eligible_after_ms=10,deadline_ms=1000,priority_class="urgent",criticality="cognitive",cancellation_policy="cooperative",cancellation_grace_ms=0);admission=decide_scheduled_task_admission(task,budget,capacity,schedule,observed_elapsed_ms=10);entry=build_task_queue_entry(task,admission,schedule,queue_id="general",queued_elapsed_ms=11);inventory=build_task_queue_inventory([entry],[schedule]);selection=select_task_queue_entry(inventory,observed_epoch_sha256="e"*64,observed_elapsed_ms=12,max_priority_burst=3,consecutive_priority_picks=1);return entry,selection,capacity
 def test_claim_persists_fairness_and_has_rust_journal_parity(self):
  entry,selection,capacity=self.artifacts();claim=build_task_queue_claim(entry,selection,capacity,sequence=0,previous_claim_sha256=None,claimed_elapsed_ms=13,lease_duration_ms=100)
  self.assertEqual((1,2,False),(claim["fairness_before"],claim["fairness_after"],claim["start"]))
  with tempfile.TemporaryDirectory(prefix="ailig-task-claim-") as root:
   paths=[Path(root)/name for name in ("entry.json","selection.json","capacity.json","claim.json")]
   for path,value in zip(paths,(entry,selection,capacity,claim),strict=True):path.write_bytes(canonical_bytes(value))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-queue-claim",*[str(path) for path in paths[:3]],"0","null","13","100"],check=True,capture_output=True);self.assertEqual(canonical_bytes(claim),rust.stdout.strip())
   journal=TaskQueueClaimJournal(Path(root)/"python");self.assertTrue(journal.record(claim)[1]);self.assertFalse(journal.record(claim)[1]);self.assertEqual([claim],journal.recover())
   rust_root=Path(root)/"rust";first=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-task-queue-claim",str(paths[3]),str(rust_root)],check=True,capture_output=True);self.assertTrue(json.loads(first.stdout)["created"]);second=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-task-queue-claim",str(paths[3]),str(rust_root)],check=True,capture_output=True);self.assertFalse(json.loads(second.stdout)["created"])
 def test_claim_rejects_wrong_selection_time_and_chain(self):
  entry,selection,capacity=self.artifacts();wrong=dict(selection);wrong["selected_entry_sha256"]="f"*64
  with self.assertRaises(ValueError):build_task_queue_claim(entry,wrong,capacity,sequence=0,previous_claim_sha256=None,claimed_elapsed_ms=13,lease_duration_ms=100)
  with self.assertRaisesRegex(ValueError,"predecessor"):build_task_queue_claim(entry,selection,capacity,sequence=1,previous_claim_sha256=None,claimed_elapsed_ms=13,lease_duration_ms=100)
  with self.assertRaisesRegex(ValueError,"lease"):build_task_queue_claim(entry,selection,capacity,sequence=0,previous_claim_sha256=None,claimed_elapsed_ms=604800000,lease_duration_ms=1)
