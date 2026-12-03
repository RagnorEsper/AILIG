"""Canonical operational inventory derived from recovered adoption journals."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_process_adoption_inventory
def build_task_process_adoption_inventory(recovered:list[dict[str,Any]],observed_elapsed_ms:int)->dict[str,Any]:
 entries=[]
 terminal={"cancelled","failed","deadline"};resolved={"resolved-unobserved","resolved-conflict"};pending={"termination-pending","termination-pending:running","termination-pending:gone","termination-pending:reused-or-changed","pending"}
 for item in recovered:
  status=item["status"];request=item["request"];head=next((artifact[key] for key,artifact in (("receipt_sha256",item.get("termination")),("resolution_sha256",item.get("resolution")),("reconciliation_sha256",item.get("reconciliation")),("intent_sha256",item.get("intent")),("receipt_sha256",item.get("receipt")),("evaluation_sha256",item.get("evaluation")),("attestation_sha256",item.get("attestation")),("evidence_sha256",item.get("evidence")),("adoption_request_sha256",request)) if artifact is not None),None)
  entries.append({"adoption_request_sha256":request["adoption_request_sha256"],"process_identity_sha256":request["process_identity_sha256"],"status":status,"head_sha256":head,"open":status not in terminal|resolved})
 entries.sort(key=lambda entry:entry["adoption_request_sha256"]);counts={"total":len(entries),"open":sum(entry["open"] for entry in entries),"pending":sum(entry["status"] in pending for entry in entries),"resolved":sum(entry["status"] in resolved for entry in entries),"terminal":sum(entry["status"] in terminal for entry in entries)}
 unsigned={"schema":"ailig.task-process-adoption-inventory/0.1","observed_elapsed_ms":observed_elapsed_ms,"entries":entries,"counts":counts,"read_only":True}
 return validate_task_process_adoption_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
