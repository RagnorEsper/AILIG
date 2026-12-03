from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.async_task import build_async_task
from ailig.executor_capacity import build_executor_capacity
from ailig.resource_budget import build_resource_budget
from ailig.task_admission import decide_scheduled_task_admission,decide_task_admission
from ailig.task_schedule import build_task_schedule
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskAdmissionTests(unittest.TestCase):
 def budget(self,**overrides):
  values={"max_wall_time_ms":120000,"max_cpu_time_ms":180000,"max_memory_bytes":536870912,"max_read_bytes":1073741824,"max_write_bytes":67108864,"max_output_bytes":20000,"max_processes":4};values.update(overrides);return build_resource_budget(**values)
 def capacity(self,**overrides):
  values={"executor_id":"executor.local","observed_epoch_sha256":"e"*64,"max_wall_time_ms":240000,"max_cpu_time_ms":480000,"max_memory_bytes":1073741824,"max_read_bytes":2147483648,"max_write_bytes":134217728,"max_output_bytes":40000,"max_processes":8,"queue_capacity":8,"queue_depth":2,"recovery_reserved":1,"supports_hard_budget":True};values.update(overrides);return build_executor_capacity(**values)
 def task(self,budget):
  return build_async_task(operation="project.run-tests",arguments={"suite":"ailig.tests"},resource_budget=budget,idempotency_key_sha256="a"*64,dependencies=[])
 def schedule(self,**overrides):
  values={"observed_epoch_sha256":"e"*64,"eligible_after_ms":1000,"deadline_ms":61000,"priority_class":"normal","criticality":"cognitive","cancellation_policy":"terminate-after-grace","cancellation_grace_ms":5000};values.update(overrides);return build_task_schedule(**values)
 def test_accepted_admission_has_rust_parity(self):
  budget=self.budget();task=self.task(budget);capacity=self.capacity();admission=decide_task_admission(task,budget,capacity)
  self.assertEqual(("accepted","capacity-available",False),(admission["decision"],admission["reason"],admission["enqueue"]))
  with tempfile.TemporaryDirectory(prefix="ailig-admission-") as root:
   paths=[Path(root)/name for name in ("task.json","budget.json","capacity.json")]
   for path,value in zip(paths,(task,budget,capacity),strict=True):path.write_bytes(canonical_bytes(value))
   rust_capacity=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-executor-capacity","executor.local","e"*64,"240000","480000","1073741824","2147483648","134217728","40000","8","8","2","1","true"],check=True,capture_output=True)
   self.assertEqual(canonical_bytes(capacity),rust_capacity.stdout.strip())
   rust_admission=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","decide-task-admission",*[str(path) for path in paths]],check=True,capture_output=True)
   self.assertEqual(canonical_bytes(admission),rust_admission.stdout.strip())
 def test_admission_defers_to_preserve_recovery_capacity(self):
  budget=self.budget();admission=decide_task_admission(self.task(budget),budget,self.capacity(queue_capacity=4,queue_depth=3,recovery_reserved=1))
  self.assertEqual(("deferred","general-queue-capacity-reserved"),(admission["decision"],admission["reason"]))
 def test_admission_rejects_unsupported_or_excessive_budget(self):
  budget=self.budget()
  unsupported=decide_task_admission(self.task(budget),budget,self.capacity(supports_hard_budget=False))
  self.assertEqual("hard-budget-unsupported",unsupported["reason"])
  excessive=self.budget(max_memory_bytes=2147483648)
  rejected=decide_task_admission(self.task(excessive),excessive,self.capacity())
  self.assertEqual("budget-exceeds-capacity",rejected["reason"])
 def test_budget_binding_fails_closed(self):
  budget=self.budget();other=self.budget(max_output_bytes=20001)
  with self.assertRaisesRegex(ValueError,"binding mismatch"):decide_task_admission(self.task(budget),other,self.capacity())
 def test_scheduled_admission_has_temporal_decisions_and_rust_parity(self):
  budget=self.budget();task=self.task(budget);capacity=self.capacity();schedule=self.schedule()
  early=decide_scheduled_task_admission(task,budget,capacity,schedule,observed_elapsed_ms=999);self.assertEqual(("deferred","not-yet-eligible"),(early["decision"],early["reason"]))
  accepted=decide_scheduled_task_admission(task,budget,capacity,schedule,observed_elapsed_ms=1000);self.assertEqual(("accepted","capacity-and-schedule-available"),(accepted["decision"],accepted["reason"]))
  expired=decide_scheduled_task_admission(task,budget,capacity,schedule,observed_elapsed_ms=61000);self.assertEqual(("rejected-schedule","schedule-expired"),(expired["decision"],expired["reason"]))
  with tempfile.TemporaryDirectory(prefix="ailig-scheduled-admission-") as root:
   paths=[Path(root)/name for name in ("task.json","budget.json","capacity.json","schedule.json")]
   for path,value in zip(paths,(task,budget,capacity,schedule),strict=True):path.write_bytes(canonical_bytes(value))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","decide-scheduled-task-admission",*[str(path) for path in paths],"1000"],check=True,capture_output=True)
   self.assertEqual(canonical_bytes(accepted),rust.stdout.strip())
 def test_scheduled_admission_rejects_cross_epoch_observation(self):
  budget=self.budget()
  with self.assertRaisesRegex(ValueError,"epoch mismatch"):decide_scheduled_task_admission(self.task(budget),budget,self.capacity(),self.schedule(observed_epoch_sha256="f"*64),observed_elapsed_ms=1000)
