"""Portable, immutable resource budget for future asynchronous tasks."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_resource_budget

def build_resource_budget(*,max_wall_time_ms:int,max_cpu_time_ms:int,max_memory_bytes:int,max_read_bytes:int,max_write_bytes:int,max_output_bytes:int,max_processes:int)->dict[str,Any]:
 unsigned={"schema":"ailig.resource-budget/0.1","max_wall_time_ms":max_wall_time_ms,"max_cpu_time_ms":max_cpu_time_ms,"max_memory_bytes":max_memory_bytes,"max_read_bytes":max_read_bytes,"max_write_bytes":max_write_bytes,"max_output_bytes":max_output_bytes,"max_processes":max_processes,"enforcement":"hard","authorize":False,"read_only":True}
 return validate_resource_budget({**unsigned,"budget_sha256":canonical_hash(unsigned)})
