"""Canonical lease classification over a fully validated task-claim chain."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_queue_claim,validate_task_queue_claim_inventory
def build_task_queue_claim_inventory(claims:list[dict[str,Any]],*,observed_epoch_sha256:str,observed_elapsed_ms:int)->dict[str,Any]:
 if not isinstance(observed_epoch_sha256,str) or len(observed_epoch_sha256)!=64 or any(character not in "0123456789abcdef" for character in observed_epoch_sha256):raise ValueError("invalid observed epoch identity")
 if isinstance(observed_elapsed_ms,bool) or not isinstance(observed_elapsed_ms,int) or not 0<=observed_elapsed_ms<=604800000:raise ValueError("observed elapsed time out of range")
 claims=[validate_task_queue_claim(value) for value in claims];seen=set();entries=[];previous=None
 for index,claim in enumerate(claims):
  if claim["sequence"]!=index or claim["previous_claim_sha256"]!=previous or claim["queue_entry_sha256"] in seen:raise ValueError("task queue claim chain is invalid")
  seen.add(claim["queue_entry_sha256"]);previous=claim["claim_sha256"]
  status="stale-epoch" if claim["observed_epoch_sha256"]!=observed_epoch_sha256 else ("active" if observed_elapsed_ms<claim["lease_deadline_ms"] else "expired")
  entries.append({"claim":claim,"status":status})
 counts={name:sum(entry["status"]==name for entry in entries) for name in ("active","expired","stale-epoch")}
 unsigned={"schema":"ailig.task-queue-claim-inventory/0.1","observed_epoch_sha256":observed_epoch_sha256,"observed_elapsed_ms":observed_elapsed_ms,"entries":entries,"total":len(entries),"status_counts":counts,"read_only":True}
 return validate_task_queue_claim_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
