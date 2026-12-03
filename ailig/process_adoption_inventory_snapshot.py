"""Atomic inventory snapshots and canonical observation diffs."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_task_process_adoption_inventory,validate_task_process_adoption_inventory_diff
def build_task_process_adoption_inventory_diff(previous:dict[str,Any]|None,current:dict[str,Any])->dict[str,Any]:
 current=validate_task_process_adoption_inventory(current);previous=None if previous is None else validate_task_process_adoption_inventory(previous)
 if previous is not None and current["observed_elapsed_ms"]<previous["observed_elapsed_ms"]:raise ValueError("adoption inventory observation moved backwards")
 before={} if previous is None else {entry["adoption_request_sha256"]:entry for entry in previous["entries"]};after={entry["adoption_request_sha256"]:entry for entry in current["entries"]};transitions=[]
 for key in sorted(before.keys()|after.keys()):
  old,new=before.get(key),after.get(key)
  if old==new:continue
  kind="added" if old is None else ("removed" if new is None else "changed");transitions.append({"adoption_request_sha256":key,"kind":kind,"from_status":None if old is None else old["status"],"to_status":None if new is None else new["status"],"from_head_sha256":None if old is None else old["head_sha256"],"to_head_sha256":None if new is None else new["head_sha256"]})
 counts={kind:sum(item["kind"]==kind for item in transitions) for kind in ("added","changed","removed")};counts["total"]=len(transitions);unsigned={"schema":"ailig.task-process-adoption-inventory-diff/0.1","previous_inventory_sha256":None if previous is None else previous["inventory_sha256"],"current_inventory_sha256":current["inventory_sha256"],"transitions":transitions,"counts":counts,"changed":bool(transitions),"read_only":True}
 return validate_task_process_adoption_inventory_diff({**unsigned,"diff_sha256":canonical_hash(unsigned)})
class TaskProcessAdoptionInventorySnapshots:
 def __init__(self,root:str|Path):self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.current=self.root/"current.json";self.diffs=self.root/"diffs";self.diffs.mkdir(exist_ok=True)
 def load(self)->dict[str,Any]|None:
  if not self.current.exists():return None
  try:return validate_task_process_adoption_inventory(json.loads(self.current.read_text(encoding="utf-8")))
  except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError("adoption inventory snapshot is corrupt") from error
 def publish(self,inventory:dict[str,Any])->dict[str,Any]:
  inventory=validate_task_process_adoption_inventory(inventory);diff=build_task_process_adoption_inventory_diff(self.load(),inventory);descriptor,temporary=tempfile.mkstemp(prefix=".inventory-",suffix=".tmp",dir=self.root)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(inventory));stream.flush();os.fsync(stream.fileno())
   os.replace(temporary,self.current)
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  path=self.diffs/f"{diff['diff_sha256']}.json"
  if not path.exists():path.write_bytes(canonical_bytes(diff))
  return diff
