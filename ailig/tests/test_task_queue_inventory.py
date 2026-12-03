from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.async_task import build_async_task
from ailig.executor_capacity import build_executor_capacity
from ailig.resource_budget import build_resource_budget
from ailig.task_admission import decide_scheduled_task_admission
from ailig.task_queue import build_task_queue_entry
from ailig.task_queue_inventory import build_task_queue_inventory
from ailig.task_schedule import build_task_schedule
from ailig.validator import ValidationError,canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskQueueInventoryTests(unittest.TestCase):
 def artifacts(self):
  budget=build_resource_budget(max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1);task=build_async_task(operation="project.run-tests",arguments={},resource_budget=budget,idempotency_key_sha256="a"*64,dependencies=[]);capacity=build_executor_capacity(executor_id="executor.local",observed_epoch_sha256="e"*64,max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1,queue_capacity=4,queue_depth=0,recovery_reserved=1,supports_hard_budget=True);schedule=build_task_schedule(observed_epoch_sha256="e"*64,eligible_after_ms=10,deadline_ms=1000,priority_class="normal",criticality="cognitive",cancellation_policy="cooperative",cancellation_grace_ms=0);admission=decide_scheduled_task_admission(task,budget,capacity,schedule,observed_elapsed_ms=10);return task,admission,schedule
 def test_inventory_pairs_sorts_counts_and_has_rust_parity(self):
  task,admission,schedule=self.artifacts();entry=build_task_queue_entry(task,admission,schedule,queue_id="general",queued_elapsed_ms=11);inventory=build_task_queue_inventory([entry],[schedule])
  self.assertEqual(1,inventory["total"]);self.assertEqual({"cognitive":1,"infrastructure":0,"recovery":0},inventory["criticality_counts"])
  with tempfile.TemporaryDirectory(prefix="ailig-queue-inventory-") as root:
   entries=Path(root)/"entries.json";schedules=Path(root)/"schedules.json";entries.write_bytes(canonical_bytes([entry]));schedules.write_bytes(canonical_bytes([schedule]))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-queue-inventory",str(entries),str(schedules)],check=True,capture_output=True);self.assertEqual(canonical_bytes(inventory),rust.stdout.strip())
 def test_inventory_fails_closed_for_missing_duplicate_or_tampered_schedule(self):
  task,admission,schedule=self.artifacts();entry=build_task_queue_entry(task,admission,schedule,queue_id="general",queued_elapsed_ms=11)
  with self.assertRaisesRegex(ValueError,"unavailable"):build_task_queue_inventory([entry],[])
  with self.assertRaisesRegex(ValueError,"duplicate task schedule"):build_task_queue_inventory([entry],[schedule,schedule])
  invalid=dict(schedule);invalid["criticality"]="recovery"
  with self.assertRaises(ValidationError):build_task_queue_inventory([entry],[invalid])
