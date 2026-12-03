"""Portable task scheduling intent relative to one explicitly identified monotonic epoch."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_schedule
def build_task_schedule(*,observed_epoch_sha256:str,eligible_after_ms:int,deadline_ms:int,priority_class:str,criticality:str,cancellation_policy:str,cancellation_grace_ms:int)->dict[str,Any]:
 unsigned={"schema":"ailig.task-schedule/0.1","observed_epoch_sha256":observed_epoch_sha256,"eligible_after_ms":eligible_after_ms,"deadline_ms":deadline_ms,"priority_class":priority_class,"criticality":criticality,"cancellation_policy":cancellation_policy,"cancellation_grace_ms":cancellation_grace_ms,"authorize":False,"enqueue":False,"read_only":True}
 return validate_task_schedule({**unsigned,"schedule_sha256":canonical_hash(unsigned)})
