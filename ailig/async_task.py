"""Immutable proposed asynchronous task bound to a portable resource budget."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_async_task,validate_resource_budget

def build_async_task(*,operation:str,arguments:dict[str,Any],resource_budget:dict[str,Any],idempotency_key_sha256:str,dependencies:list[dict[str,str]])->dict[str,Any]:
 budget=validate_resource_budget(resource_budget)
 unsigned={"schema":"ailig.async-task/0.1","operation":operation,"arguments":arguments,"resource_budget_sha256":budget["budget_sha256"],"idempotency_key_sha256":idempotency_key_sha256,"dependencies":dependencies,"state":"proposed","authorize":False,"apply":False,"read_only":True}
 return validate_async_task({**unsigned,"task_sha256":canonical_hash(unsigned)})
