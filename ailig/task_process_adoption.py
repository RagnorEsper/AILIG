"""Authorized but non-adopting request to recover control of one live process."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_process_adoption_request,validate_task_process_reconciliation,validate_task_running_receipt,validate_ticket_consumption
def build_task_process_adoption_request(reconciliation:dict[str,Any],receipt:dict[str,Any],consumption:dict[str,Any])->dict[str,Any]:
 reconciliation=validate_task_process_reconciliation(reconciliation);receipt=validate_task_running_receipt(receipt);consumption=validate_ticket_consumption(consumption)
 if receipt["schema"]!="ailig.task-running-receipt/0.2":raise ValueError("process adoption requires trusted running receipt")
 matches=[entry for entry in reconciliation["entries"] if entry["running_receipt_sha256"]==receipt["receipt_sha256"]]
 if len(matches)!=1 or matches[0]["state"]!="running" or matches[0]["action"]!="live-unmanaged" or matches[0]["process_identity_sha256"]!=receipt["process_identity_sha256"]:raise ValueError("process adoption requires exact live unmanaged entry")
 if consumption["namespace"]!=receipt["executor_id"] or consumption["capability"]!="task.process.adopt":raise ValueError("process adoption authorization scope mismatch")
 entry=matches[0];unsigned={"schema":"ailig.task-process-adoption-request/0.1","reconciliation_sha256":reconciliation["reconciliation_sha256"],"request_sha256":entry["request_sha256"],"running_receipt_sha256":receipt["receipt_sha256"],"process_identity_sha256":receipt["process_identity_sha256"],"consumption_sha256":consumption["consumption_sha256"],"principal":consumption["principal"],"executor_id":receipt["executor_id"],"state":"adoption-requested","authorized":True,"adopted":False,"mutated":False,"read_only":True}
 return validate_task_process_adoption_request({**unsigned,"adoption_request_sha256":canonical_hash(unsigned)})
