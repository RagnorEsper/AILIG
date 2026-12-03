"""Deterministic, non-dequeuing task selection with recovery preference and burst fairness."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_queue_inventory,validate_task_queue_selection
def select_task_queue_entry(inventory:dict[str,Any],*,observed_epoch_sha256:str,observed_elapsed_ms:int,max_priority_burst:int,consecutive_priority_picks:int)->dict[str,Any]:
 inventory=validate_task_queue_inventory(inventory)
 if not isinstance(observed_epoch_sha256,str) or len(observed_epoch_sha256)!=64 or any(character not in "0123456789abcdef" for character in observed_epoch_sha256):raise ValueError("invalid observed epoch identity")
 if isinstance(observed_elapsed_ms,bool) or not isinstance(observed_elapsed_ms,int) or not 0<=observed_elapsed_ms<=604800000:raise ValueError("observed elapsed time out of range")
 if isinstance(max_priority_burst,bool) or not isinstance(max_priority_burst,int) or not 1<=max_priority_burst<=1024:raise ValueError("priority burst limit out of range")
 if isinstance(consecutive_priority_picks,bool) or not isinstance(consecutive_priority_picks,int) or not 0<=consecutive_priority_picks<=max_priority_burst:raise ValueError("consecutive priority picks out of range")
 eligible=[pair for pair in inventory["entries"] if pair["entry"]["observed_epoch_sha256"]==observed_epoch_sha256 and pair["schedule"]["eligible_after_ms"]<=observed_elapsed_ms<pair["schedule"]["deadline_ms"]]
 recovery=[pair for pair in eligible if pair["schedule"]["criticality"]=="recovery"]
 if recovery:
  selected=min(recovery,key=lambda pair:(pair["entry"]["queued_elapsed_ms"],pair["entry"]["entry_sha256"]));reason="recovery-first";next_picks=0
 elif not eligible:selected=None;reason="no-eligible-task";next_picks=0
 else:
  background=[pair for pair in eligible if pair["schedule"]["priority_class"]=="background"]
  if consecutive_priority_picks>=max_priority_burst and background:
   selected=min(background,key=lambda pair:(0 if pair["schedule"]["criticality"]=="infrastructure" else 1,pair["entry"]["queued_elapsed_ms"],pair["entry"]["entry_sha256"]));reason="priority-burst-relief";next_picks=0
  else:
   priorities={"urgent":0,"normal":1,"background":2};criticalities={"infrastructure":0,"cognitive":1}
   selected=min(eligible,key=lambda pair:(priorities[pair["schedule"]["priority_class"]],criticalities[pair["schedule"]["criticality"]],pair["entry"]["queued_elapsed_ms"],pair["entry"]["entry_sha256"]));reason="priority-order";next_picks=consecutive_priority_picks+1 if selected["schedule"]["priority_class"]=="urgent" else 0
 unsigned={"schema":"ailig.task-queue-selection/0.1","inventory_sha256":inventory["inventory_sha256"],"observed_epoch_sha256":observed_epoch_sha256,"observed_elapsed_ms":observed_elapsed_ms,"max_priority_burst":max_priority_burst,"consecutive_priority_picks":consecutive_priority_picks,"found":selected is not None,"selected_entry_sha256":None if selected is None else selected["entry"]["entry_sha256"],"reason":reason,"next_consecutive_priority_picks":next_picks,"dequeue":False,"authorize":False,"read_only":True}
 return validate_task_queue_selection({**unsigned,"selection_sha256":canonical_hash(unsigned)})
