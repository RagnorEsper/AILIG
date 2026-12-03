"""Pure reconciliation report and durable hosted supervisor snapshot."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.task_running_journals import TaskRunningJournals
from ailig.validator import canonical_bytes,canonical_hash,validate_task_process_reconciliation

def build_task_process_reconciliation(incomplete:list[dict[str,Any]],observations:list[dict[str,str]])->dict[str,Any]:
 by_request={item["request_sha256"]:item["state"] for item in observations}
 if len(by_request)!=len(observations):raise ValueError("duplicate process reconciliation observation")
 actions={"running":"live-unmanaged","gone":"terminal-unobserved","reused-or-changed":"identity-conflict","identity-unavailable":"manual-reconciliation"}
 entries=[]
 for item in incomplete:
  request=item["request"];receipt=item["receipt"];request_sha=request["request_sha256"]
  if request_sha not in by_request:raise ValueError("missing process reconciliation observation")
  state=by_request.pop(request_sha)
  if state not in actions:raise ValueError("invalid process reconciliation state")
  identity=item["identity"]
  entries.append({"request_sha256":request_sha,"running_receipt_sha256":receipt["receipt_sha256"],"process_identity_sha256":None if identity is None else identity["identity_sha256"],"state":state,"reattachable":False,"action":actions[state]})
 if by_request:raise ValueError("foreign process reconciliation observation")
 entries.sort(key=lambda entry:entry["request_sha256"])
 unsigned={"schema":"ailig.task-process-reconciliation/0.1","entries":entries,"count":len(entries),"mutated":False,"read_only":True}
 return validate_task_process_reconciliation({**unsigned,"reconciliation_sha256":canonical_hash(unsigned)})

class DurableProcessSupervisor:
 def __init__(self,journal_root:str|Path,supervisor_root:str|Path):
  self.journals=TaskRunningJournals(journal_root);self.root=Path(supervisor_root);self.root.mkdir(parents=True,exist_ok=True);self.snapshot=self.root/"process-reconciliation.json"
 def reconcile(self)->dict[str,Any]:
  incomplete=self.journals.incomplete();report=build_task_process_reconciliation(incomplete,self.journals.reconcile_incomplete())
  descriptor,temporary=tempfile.mkstemp(prefix=".reconciliation-",suffix=".tmp",dir=self.root)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(report));stream.flush();os.fsync(stream.fileno())
   os.replace(temporary,self.snapshot)
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  return report
 def load(self)->dict[str,Any]:
  try:return validate_task_process_reconciliation(json.loads(self.snapshot.read_text(encoding="utf-8")))
  except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError("durable process supervisor snapshot is unavailable or corrupt") from error
