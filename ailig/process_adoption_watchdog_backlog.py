"""Canonical backlog projection from recovered watchdog journal entries."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_process_adoption_watchdog_backlog
def build_task_process_adoption_watchdog_backlog(recovered:list[dict[str,Any]],observed_elapsed_ms:int)->dict[str,Any]:
 entries=[]
 for item in recovered:
  evaluation=item["evaluation"];ack=item["acknowledgement"];entries.append({"watchdog_evaluation_sha256":evaluation["evaluation_sha256"],"severity":evaluation["severity"],"alert_count":evaluation["counts"]["total"],"status":item["status"],"head_sha256":evaluation["evaluation_sha256"] if ack is None else ack["acknowledgement_sha256"]})
 entries.sort(key=lambda entry:entry["watchdog_evaluation_sha256"]);counts={"total":len(entries),"pending":sum(entry["status"]=="pending" for entry in entries),"acknowledged":sum(entry["status"]=="acknowledged" for entry in entries),"pending_info":sum(entry["status"]=="pending" and entry["severity"]=="info" for entry in entries),"pending_warning":sum(entry["status"]=="pending" and entry["severity"]=="warning" for entry in entries),"pending_critical":sum(entry["status"]=="pending" and entry["severity"]=="critical" for entry in entries)};unsigned={"schema":"ailig.task-process-adoption-watchdog-backlog/0.1","observed_elapsed_ms":observed_elapsed_ms,"entries":entries,"counts":counts,"read_only":True}
 return validate_task_process_adoption_watchdog_backlog({**unsigned,"backlog_sha256":canonical_hash(unsigned)})
