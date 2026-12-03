from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.async_task import build_async_task
from ailig.executor_capacity import build_executor_capacity
from ailig.resource_budget import build_resource_budget
from ailig.task_admission import decide_scheduled_task_admission
from ailig.task_queue import build_task_queue_entry
from ailig.task_queue_inventory import build_task_queue_inventory
from ailig.task_queue_selection import select_task_queue_entry
from ailig.task_schedule import build_task_schedule
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskQueueSelectionTests(unittest.TestCase):
 def pair(self,identity,priority,criticality,queued=11,eligible=10,deadline=1000):
  budget=build_resource_budget(max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1);task=build_async_task(operation="project.run-tests",arguments={"case":identity},resource_budget=budget,idempotency_key_sha256=identity*64,dependencies=[]);capacity=build_executor_capacity(executor_id="executor.local",observed_epoch_sha256="e"*64,max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1,queue_capacity=8,queue_depth=0,recovery_reserved=1,supports_hard_budget=True);schedule=build_task_schedule(observed_epoch_sha256="e"*64,eligible_after_ms=eligible,deadline_ms=deadline,priority_class=priority,criticality=criticality,cancellation_policy="cooperative",cancellation_grace_ms=0);admission=decide_scheduled_task_admission(task,budget,capacity,schedule,observed_elapsed_ms=eligible);return build_task_queue_entry(task,admission,schedule,queue_id="general",queued_elapsed_ms=queued),schedule
 def inventory(self,pairs):return build_task_queue_inventory([pair[0] for pair in pairs],[pair[1] for pair in pairs])
 def test_recovery_is_selected_before_urgent_and_has_rust_parity(self):
  urgent=self.pair("a","urgent","cognitive");recovery=self.pair("b","background","recovery",queued=12);inventory=self.inventory([urgent,recovery]);selection=select_task_queue_entry(inventory,observed_epoch_sha256="e"*64,observed_elapsed_ms=20,max_priority_burst=3,consecutive_priority_picks=0);self.assertEqual(("recovery-first",recovery[0]["entry_sha256"]),(selection["reason"],selection["selected_entry_sha256"]))
  with tempfile.TemporaryDirectory(prefix="ailig-queue-selection-") as root:
   path=Path(root)/"inventory.json";path.write_bytes(canonical_bytes(inventory));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","select-task-queue-entry",str(path),"e"*64,"20","3","0"],check=True,capture_output=True);self.assertEqual(canonical_bytes(selection),rust.stdout.strip())
 def test_priority_burst_forces_background_relief(self):
  urgent=self.pair("a","urgent","cognitive");background=self.pair("b","background","cognitive",queued=12);inventory=self.inventory([urgent,background]);normal=select_task_queue_entry(inventory,observed_epoch_sha256="e"*64,observed_elapsed_ms=20,max_priority_burst=2,consecutive_priority_picks=1);self.assertEqual(urgent[0]["entry_sha256"],normal["selected_entry_sha256"]);self.assertEqual(2,normal["next_consecutive_priority_picks"]);relief=select_task_queue_entry(inventory,observed_epoch_sha256="e"*64,observed_elapsed_ms=20,max_priority_burst=2,consecutive_priority_picks=2);self.assertEqual(("priority-burst-relief",background[0]["entry_sha256"],0),(relief["reason"],relief["selected_entry_sha256"],relief["next_consecutive_priority_picks"]))
 def test_no_eligible_task_is_canonical(self):
  future=self.pair("a","normal","cognitive",queued=101,eligible=100);selection=select_task_queue_entry(self.inventory([future]),observed_epoch_sha256="e"*64,observed_elapsed_ms=99,max_priority_burst=2,consecutive_priority_picks=1);self.assertEqual((False,None,"no-eligible-task",0),(selection["found"],selection["selected_entry_sha256"],selection["reason"],selection["next_consecutive_priority_picks"]))
