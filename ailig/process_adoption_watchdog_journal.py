"""Append-only watchdog evaluations and single-use acknowledgements."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any,Callable
from ailig.validator import canonical_bytes,canonical_hash,validate_task_process_adoption_watchdog_acknowledgement,validate_task_process_adoption_watchdog_evaluation,validate_ticket_consumption
def build_task_process_adoption_watchdog_acknowledgement(evaluation:dict[str,Any],consumption:dict[str,Any])->dict[str,Any]:
 evaluation=validate_task_process_adoption_watchdog_evaluation(evaluation);consumption=validate_ticket_consumption(consumption)
 if consumption["namespace"]!="watchdog.process-adoption" or consumption["capability"]!="task.process.ack-watchdog":raise ValueError("watchdog acknowledgement requires exact authorization")
 unsigned={"schema":"ailig.task-process-adoption-watchdog-acknowledgement/0.1","watchdog_evaluation_sha256":evaluation["evaluation_sha256"],"acknowledgement_consumption_sha256":consumption["consumption_sha256"],"principal":consumption["principal"],"namespace":consumption["namespace"],"severity":evaluation["severity"],"alert_count":evaluation["counts"]["total"],"state":"acknowledged","effect":False,"read_only":True}
 return validate_task_process_adoption_watchdog_acknowledgement({**unsigned,"acknowledgement_sha256":canonical_hash(unsigned)})
class TaskProcessAdoptionWatchdogJournal:
 def __init__(self,root:str|Path):
  root=Path(root);self.evaluations=root/"evaluations";self.acknowledgements=root/"acknowledgements"
  for path in (self.evaluations,self.acknowledgements):path.mkdir(parents=True,exist_ok=True)
 def _load(self,path:Path,validator:Callable,message:str)->dict:
  try:return validator(json.loads(path.read_text(encoding="utf-8")))
  except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError(message) from error
 def _record(self,path:Path,value:dict,validator:Callable,conflict:str)->bool:
  validator(value);descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=path.parent)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(value));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);return True
   except FileExistsError:
    if self._load(path,validator,conflict)!=value:raise ValueError(conflict)
    return False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
 def record_evaluation(self,evaluation:dict[str,Any])->bool:
  evaluation=validate_task_process_adoption_watchdog_evaluation(evaluation);return self._record(self.evaluations/f"{evaluation['evaluation_sha256']}.json",evaluation,validate_task_process_adoption_watchdog_evaluation,"conflicting watchdog evaluation")
 def record_acknowledgement(self,acknowledgement:dict[str,Any])->bool:
  acknowledgement=validate_task_process_adoption_watchdog_acknowledgement(acknowledgement);key=acknowledgement["watchdog_evaluation_sha256"];evaluation=self._load(self.evaluations/f"{key}.json",validate_task_process_adoption_watchdog_evaluation,"watchdog evaluation is unavailable")
  if (acknowledgement["severity"],acknowledgement["alert_count"])!=(evaluation["severity"],evaluation["counts"]["total"]):raise ValueError("watchdog acknowledgement binding mismatch")
  return self._record(self.acknowledgements/f"{key}.json",acknowledgement,validate_task_process_adoption_watchdog_acknowledgement,"conflicting watchdog acknowledgement")
 def recover(self)->list[dict[str,Any]]:
  result=[];known=set()
  for path in sorted(self.evaluations.glob("*.json")):
   evaluation=self._load(path,validate_task_process_adoption_watchdog_evaluation,"watchdog journal is corrupt")
   if path.stem!=evaluation["evaluation_sha256"]:raise ValueError("watchdog journal is corrupt")
   known.add(path.name);ack_path=self.acknowledgements/path.name;ack=self._load(ack_path,validate_task_process_adoption_watchdog_acknowledgement,"watchdog journal is corrupt") if ack_path.exists() else None
   if ack is not None and ack["watchdog_evaluation_sha256"]!=evaluation["evaluation_sha256"]:raise ValueError("watchdog journal is corrupt")
   result.append({"evaluation":evaluation,"acknowledgement":ack,"status":"acknowledged" if ack else "pending"})
  if any(path.name not in known for path in self.acknowledgements.glob("*.json")):raise ValueError("watchdog journal is corrupt")
  return result
