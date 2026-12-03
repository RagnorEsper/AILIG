"""Pure admission decision; never enqueues or executes the proposed task."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_async_task,validate_executor_capacity,validate_resource_budget,validate_task_admission,validate_task_schedule
def decide_task_admission(task:dict[str,Any],resource_budget:dict[str,Any],capacity:dict[str,Any])->dict[str,Any]:
 task=validate_async_task(task);budget=validate_resource_budget(resource_budget);capacity=validate_executor_capacity(capacity)
 if task["resource_budget_sha256"]!=budget["budget_sha256"]:raise ValueError("asynchronous task resource budget binding mismatch")
 dimensions=("max_wall_time_ms","max_cpu_time_ms","max_memory_bytes","max_read_bytes","max_write_bytes","max_output_bytes","max_processes")
 if not capacity["supports_hard_budget"]:decision,reason="rejected-budget","hard-budget-unsupported"
 elif any(budget[key]>capacity[key] for key in dimensions):decision,reason="rejected-budget","budget-exceeds-capacity"
 elif capacity["queue_depth"]>=capacity["queue_capacity"]-capacity["recovery_reserved"]:decision,reason="deferred","general-queue-capacity-reserved"
 else:decision,reason="accepted","capacity-available"
 unsigned={"schema":"ailig.task-admission/0.1","task_sha256":task["task_sha256"],"resource_budget_sha256":budget["budget_sha256"],"capacity_sha256":capacity["capacity_sha256"],"decision":decision,"reason":reason,"enqueue":False,"authorize":False,"apply":False,"read_only":True}
 return validate_task_admission({**unsigned,"admission_sha256":canonical_hash(unsigned)})

def decide_scheduled_task_admission(task:dict[str,Any],resource_budget:dict[str,Any],capacity:dict[str,Any],schedule:dict[str,Any],*,observed_elapsed_ms:int)->dict[str,Any]:
 task=validate_async_task(task);budget=validate_resource_budget(resource_budget);capacity=validate_executor_capacity(capacity);schedule=validate_task_schedule(schedule)
 if task["resource_budget_sha256"]!=budget["budget_sha256"]:raise ValueError("asynchronous task resource budget binding mismatch")
 if capacity["observed_epoch_sha256"]!=schedule["observed_epoch_sha256"]:raise ValueError("task schedule and executor capacity epoch mismatch")
 if isinstance(observed_elapsed_ms,bool) or not isinstance(observed_elapsed_ms,int) or not 0<=observed_elapsed_ms<=604800000:raise ValueError("observed elapsed time out of range")
 dimensions=("max_wall_time_ms","max_cpu_time_ms","max_memory_bytes","max_read_bytes","max_write_bytes","max_output_bytes","max_processes")
 if observed_elapsed_ms>=schedule["deadline_ms"]:decision,reason="rejected-schedule","schedule-expired"
 elif observed_elapsed_ms<schedule["eligible_after_ms"]:decision,reason="deferred","not-yet-eligible"
 elif not capacity["supports_hard_budget"]:decision,reason="rejected-budget","hard-budget-unsupported"
 elif any(budget[key]>capacity[key] for key in dimensions):decision,reason="rejected-budget","budget-exceeds-capacity"
 elif capacity["queue_depth"]>=capacity["queue_capacity"]-capacity["recovery_reserved"]:decision,reason="deferred","general-queue-capacity-reserved"
 else:decision,reason="accepted","capacity-and-schedule-available"
 unsigned={"schema":"ailig.task-admission/0.2","task_sha256":task["task_sha256"],"resource_budget_sha256":budget["budget_sha256"],"capacity_sha256":capacity["capacity_sha256"],"schedule_sha256":schedule["schedule_sha256"],"observed_elapsed_ms":observed_elapsed_ms,"decision":decision,"reason":reason,"enqueue":False,"authorize":False,"apply":False,"read_only":True}
 return validate_task_admission({**unsigned,"admission_sha256":canonical_hash(unsigned)})
