"""Authorized but non-executing request to dispatch one active task claim."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_queue_claim,validate_task_queue_claim_inventory,validate_task_start_request,validate_ticket_consumption
def build_task_start_request(claim:dict[str,Any],claim_inventory:dict[str,Any],consumption:dict[str,Any])->dict[str,Any]:
 claim=validate_task_queue_claim(claim);inventory=validate_task_queue_claim_inventory(claim_inventory);consumption=validate_ticket_consumption(consumption)
 match=[entry for entry in inventory["entries"] if entry["claim"]["claim_sha256"]==claim["claim_sha256"]]
 if len(match)!=1 or match[0]["status"]!="active":raise ValueError("task start requires exactly one active claim")
 if consumption["namespace"]!=claim["executor_id"] or consumption["capability"]!="task.start":raise ValueError("task start authorization scope mismatch")
 unsigned={"schema":"ailig.task-start-request/0.1","claim_sha256":claim["claim_sha256"],"claim_inventory_sha256":inventory["inventory_sha256"],"consumption_sha256":consumption["consumption_sha256"],"principal":consumption["principal"],"executor_id":claim["executor_id"],"backend_operation":"process.start","state":"dispatch-requested","authorized":True,"start":False,"apply":False,"read_only":True}
 return validate_task_start_request({**unsigned,"request_sha256":canonical_hash(unsigned)})
