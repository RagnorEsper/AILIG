"""Canonical, read-only inventory of queued entries paired with exact schedules."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_queue_entry,validate_task_queue_inventory,validate_task_schedule
def build_task_queue_inventory(entries:list[dict[str,Any]],schedules:list[dict[str,Any]])->dict[str,Any]:
 entries=[validate_task_queue_entry(value) for value in entries];schedules=[validate_task_schedule(value) for value in schedules]
 by_hash:dict[str,dict[str,Any]]={}
 for schedule in schedules:
  identity=schedule["schedule_sha256"]
  if identity in by_hash:raise ValueError("duplicate task schedule identity")
  by_hash[identity]=schedule
 paired=[]
 for entry in entries:
  schedule=by_hash.get(entry["schedule_sha256"])
  if schedule is None:raise ValueError("task queue entry schedule is unavailable")
  if entry["observed_epoch_sha256"]!=schedule["observed_epoch_sha256"]:raise ValueError("task queue entry schedule epoch mismatch")
  paired.append({"entry":entry,"schedule":schedule})
 paired.sort(key=lambda value:value["entry"]["entry_sha256"])
 identities=[value["entry"]["entry_sha256"] for value in paired]
 if len(identities)!=len(set(identities)):raise ValueError("duplicate task queue entry identity")
 counts={name:sum(value["schedule"]["criticality"]==name for value in paired) for name in ("cognitive","infrastructure","recovery")}
 unsigned={"schema":"ailig.task-queue-inventory/0.1","entries":paired,"total":len(paired),"criticality_counts":counts,"read_only":True}
 return validate_task_queue_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
