"""Immutable executor capacity snapshot for pure asynchronous task admission."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_executor_capacity
def build_executor_capacity(*,executor_id:str,observed_epoch_sha256:str,max_wall_time_ms:int,max_cpu_time_ms:int,max_memory_bytes:int,max_read_bytes:int,max_write_bytes:int,max_output_bytes:int,max_processes:int,queue_capacity:int,queue_depth:int,recovery_reserved:int,supports_hard_budget:bool)->dict[str,Any]:
 unsigned={"schema":"ailig.executor-capacity/0.1","executor_id":executor_id,"observed_epoch_sha256":observed_epoch_sha256,"max_wall_time_ms":max_wall_time_ms,"max_cpu_time_ms":max_cpu_time_ms,"max_memory_bytes":max_memory_bytes,"max_read_bytes":max_read_bytes,"max_write_bytes":max_write_bytes,"max_output_bytes":max_output_bytes,"max_processes":max_processes,"queue_capacity":queue_capacity,"queue_depth":queue_depth,"recovery_reserved":recovery_reserved,"supports_hard_budget":supports_hard_budget,"read_only":True}
 return validate_executor_capacity({**unsigned,"capacity_sha256":canonical_hash(unsigned)})
