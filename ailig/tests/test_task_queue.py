from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.async_task import build_async_task
from ailig.executor_capacity import build_executor_capacity
from ailig.resource_budget import build_resource_budget
from ailig.task_admission import decide_scheduled_task_admission
from ailig.task_queue import TaskQueueJournal,build_task_queue_entry
from ailig.task_schedule import build_task_schedule
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskQueueTests(unittest.TestCase):
 def artifacts(self):
  budget=build_resource_budget(max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1)
  task=build_async_task(operation="project.run-tests",arguments={},resource_budget=budget,idempotency_key_sha256="a"*64,dependencies=[])
  capacity=build_executor_capacity(executor_id="executor.local",observed_epoch_sha256="e"*64,max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1,queue_capacity=4,queue_depth=0,recovery_reserved=1,supports_hard_budget=True)
  schedule=build_task_schedule(observed_epoch_sha256="e"*64,eligible_after_ms=10,deadline_ms=1000,priority_class="normal",criticality="cognitive",cancellation_policy="cooperative",cancellation_grace_ms=0)
  admission=decide_scheduled_task_admission(task,budget,capacity,schedule,observed_elapsed_ms=10)
  return task,admission,schedule
 def test_queue_entry_parity_and_idempotent_journals(self):
  task,admission,schedule=self.artifacts();entry=build_task_queue_entry(task,admission,schedule,queue_id="general",queued_elapsed_ms=11)
  with tempfile.TemporaryDirectory(prefix="ailig-task-queue-") as root:
   paths=[Path(root)/name for name in ("task.json","admission.json","schedule.json","entry.json")]
   for path,value in zip(paths,(task,admission,schedule,entry),strict=True):path.write_bytes(canonical_bytes(value))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-queue-entry",*[str(path) for path in paths[:3]],"general","11"],check=True,capture_output=True);self.assertEqual(canonical_bytes(entry),rust.stdout.strip())
   journal=TaskQueueJournal(Path(root)/"python");self.assertTrue(journal.record(entry)[1]);self.assertFalse(journal.record(entry)[1]);self.assertEqual([entry],journal.recover())
   rust_root=Path(root)/"rust"
   first=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-task-queue-entry",str(paths[3]),str(rust_root)],check=True,capture_output=True);self.assertTrue(json.loads(first.stdout)["created"])
   second=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-task-queue-entry",str(paths[3]),str(rust_root)],check=True,capture_output=True);self.assertFalse(json.loads(second.stdout)["created"])
 def test_queue_transition_fails_closed(self):
  task,admission,schedule=self.artifacts()
  with self.assertRaisesRegex(ValueError,"outside accepted schedule"):build_task_queue_entry(task,admission,schedule,queue_id="general",queued_elapsed_ms=1000)
  changed=dict(admission);changed["decision"]="deferred"
  with self.assertRaises(ValueError):build_task_queue_entry(task,changed,schedule,queue_id="general",queued_elapsed_ms=11)
 def test_idempotency_conflict_is_rejected(self):
  task,admission,schedule=self.artifacts();first=build_task_queue_entry(task,admission,schedule,queue_id="general",queued_elapsed_ms=11);second=build_task_queue_entry(task,admission,schedule,queue_id="general",queued_elapsed_ms=12)
  with tempfile.TemporaryDirectory(prefix="ailig-task-queue-conflict-") as root:
   journal=TaskQueueJournal(root);journal.record(first)
   with self.assertRaisesRegex(ValueError,"conflicting"):journal.record(second)
