"""Pure construction and durable append-only storage of queued task entries."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_async_task,validate_task_admission,validate_task_queue_entry,validate_task_schedule
def build_task_queue_entry(task:dict[str,Any],admission:dict[str,Any],schedule:dict[str,Any],*,queue_id:str,queued_elapsed_ms:int)->dict[str,Any]:
 task=validate_async_task(task);admission=validate_task_admission(admission);schedule=validate_task_schedule(schedule)
 if admission["schema"]!="ailig.task-admission/0.2" or admission["decision"]!="accepted":raise ValueError("queue entry requires accepted scheduled admission")
 if admission["task_sha256"]!=task["task_sha256"] or admission["resource_budget_sha256"]!=task["resource_budget_sha256"] or admission["schedule_sha256"]!=schedule["schedule_sha256"]:raise ValueError("queue entry input binding mismatch")
 if isinstance(queued_elapsed_ms,bool) or not isinstance(queued_elapsed_ms,int) or queued_elapsed_ms<admission["observed_elapsed_ms"] or queued_elapsed_ms>=schedule["deadline_ms"]:raise ValueError("queue transition time outside accepted schedule")
 unsigned={"schema":"ailig.task-queue-entry/0.1","queue_id":queue_id,"task_sha256":task["task_sha256"],"admission_sha256":admission["admission_sha256"],"schedule_sha256":schedule["schedule_sha256"],"idempotency_key_sha256":task["idempotency_key_sha256"],"observed_epoch_sha256":schedule["observed_epoch_sha256"],"queued_elapsed_ms":queued_elapsed_ms,"state":"queued","authorize":False,"apply":False,"read_only":True}
 return validate_task_queue_entry({**unsigned,"entry_sha256":canonical_hash(unsigned)})
class TaskQueueJournal:
 def __init__(self,root:str|Path):self.entries=Path(root)/"task-queue-entries";self.entries.mkdir(parents=True,exist_ok=True)
 def record(self,entry:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_task_queue_entry(entry);path=self.entries/f"{entry['idempotency_key_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.entries)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(entry));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_task_queue_entry(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError("existing task queue entry is unavailable") from error
   if existing!=entry:raise ValueError("conflicting task queue entry already exists")
   return existing,False
  return entry,True
 def recover(self)->list[dict[str,Any]]:
  result=[]
  for path in sorted(self.entries.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_task_queue_entry(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError("task queue journal is corrupt") from error
   if path.stem!=item["idempotency_key_sha256"]:raise ValueError("task queue journal is corrupt")
   result.append(item)
  return result
