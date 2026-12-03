"""Durable non-executing queued-to-claimed transition with chained fairness state."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_executor_capacity,validate_task_queue_claim,validate_task_queue_entry,validate_task_queue_selection
def build_task_queue_claim(entry:dict[str,Any],selection:dict[str,Any],capacity:dict[str,Any],*,sequence:int,previous_claim_sha256:str|None,claimed_elapsed_ms:int,lease_duration_ms:int)->dict[str,Any]:
 entry=validate_task_queue_entry(entry);selection=validate_task_queue_selection(selection);capacity=validate_executor_capacity(capacity)
 if not selection["found"] or selection["selected_entry_sha256"]!=entry["entry_sha256"]:raise ValueError("task queue claim selection binding mismatch")
 if capacity["observed_epoch_sha256"]!=entry["observed_epoch_sha256"] or selection["observed_epoch_sha256"]!=entry["observed_epoch_sha256"]:raise ValueError("task queue claim epoch mismatch")
 if isinstance(sequence,bool) or not isinstance(sequence,int) or not 0<=sequence<=4294967295:raise ValueError("task queue claim sequence out of range")
 if sequence==0 and previous_claim_sha256 is not None or sequence>0 and previous_claim_sha256 is None:raise ValueError("task queue claim predecessor mismatch")
 if isinstance(claimed_elapsed_ms,bool) or not isinstance(claimed_elapsed_ms,int) or claimed_elapsed_ms<max(entry["queued_elapsed_ms"],selection["observed_elapsed_ms"]) or claimed_elapsed_ms>604800000:raise ValueError("task queue claim time out of range")
 if isinstance(lease_duration_ms,bool) or not isinstance(lease_duration_ms,int) or not 1<=lease_duration_ms<=86400000 or claimed_elapsed_ms+lease_duration_ms>604800000:raise ValueError("task queue claim lease out of range")
 unsigned={"schema":"ailig.task-queue-claim/0.1","sequence":sequence,"previous_claim_sha256":previous_claim_sha256,"queue_entry_sha256":entry["entry_sha256"],"selection_sha256":selection["selection_sha256"],"executor_id":capacity["executor_id"],"capacity_sha256":capacity["capacity_sha256"],"observed_epoch_sha256":entry["observed_epoch_sha256"],"claimed_elapsed_ms":claimed_elapsed_ms,"lease_deadline_ms":claimed_elapsed_ms+lease_duration_ms,"fairness_before":selection["consecutive_priority_picks"],"fairness_after":selection["next_consecutive_priority_picks"],"state":"claimed","start":False,"authorize":False,"apply":False,"read_only":True}
 return validate_task_queue_claim({**unsigned,"claim_sha256":canonical_hash(unsigned)})
class TaskQueueClaimJournal:
 def __init__(self,root:str|Path):self.claims=Path(root)/"task-queue-claims";self.claims.mkdir(parents=True,exist_ok=True)
 def recover(self)->list[dict[str,Any]]:
  result=[]
  for path in sorted(self.claims.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_task_queue_claim(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError("task queue claim journal is corrupt") from error
   if path.name!=f"{item['sequence']:010d}.json" or item["sequence"]!=len(result) or item["previous_claim_sha256"]!=(None if not result else result[-1]["claim_sha256"]):raise ValueError("task queue claim journal is corrupt")
   if any(previous["queue_entry_sha256"]==item["queue_entry_sha256"] for previous in result):raise ValueError("task queue claim journal is corrupt")
   result.append(item)
  return result
 def record(self,claim:dict[str,Any])->tuple[dict[str,Any],bool]:
  claim=validate_task_queue_claim(claim);recovered=self.recover()
  if claim in recovered:return claim,False
  if any(item["queue_entry_sha256"]==claim["queue_entry_sha256"] for item in recovered):raise ValueError("task queue entry already claimed")
  if claim["sequence"]!=len(recovered) or claim["previous_claim_sha256"]!=(None if not recovered else recovered[-1]["claim_sha256"]):raise ValueError("task queue claim chain mismatch")
  path=self.claims/f"{claim['sequence']:010d}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.claims)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(claim));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path)
   except FileExistsError as error:raise ValueError("conflicting task queue claim sequence") from error
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  return claim,True
