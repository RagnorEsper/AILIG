"""Durable idempotent journal for non-applying commit intents and outcomes."""
from __future__ import annotations
import json,os
from pathlib import Path
from typing import Any
from ailig.mutation_commit import resolve_commit_intent
from ailig.validator import canonical_bytes,canonical_hash,validate_mutation_commit_intent,validate_mutation_commit_outcome,validate_mutation_pending_action,validate_mutation_pending_inventory

class MutationCommitJournalError(ValueError):pass
class MutationCommitJournal:
 def __init__(self,root:str|Path):
  base=Path(root);self.intents=base/"mutation-commit-intents";self.outcomes=base/"mutation-commit-outcomes";self.actions=base/"mutation-pending-actions";self.intents.mkdir(parents=True,exist_ok=True);self.outcomes.mkdir(parents=True,exist_ok=True);self.actions.mkdir(parents=True,exist_ok=True)
 def _persist_once(self,path:Path,value:dict[str,Any],kind:str)->tuple[dict[str,Any],bool]:
  data=canonical_bytes(value)
  try:descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  except FileExistsError:
   try:existing=json.loads(path.read_text(encoding="utf-8"))
   except (OSError,json.JSONDecodeError) as error:raise MutationCommitJournalError(f"existing {kind} is unavailable") from error
   if existing!=value:raise MutationCommitJournalError(f"conflicting {kind} already exists")
   return existing,False
  with os.fdopen(descriptor,"wb") as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
  return value,True
 def record_intent(self,intent:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_commit_intent(intent);return self._persist_once(self.intents/f"{intent['intent_sha256']}.json",intent,"commit intent")
 def record_outcome(self,intent:dict[str,Any],outcome:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_commit_intent(intent);validate_mutation_commit_outcome(outcome)
  intent_path=self.intents/f"{intent['intent_sha256']}.json"
  try:durable=json.loads(intent_path.read_text(encoding="utf-8"))
  except (OSError,json.JSONDecodeError) as error:raise MutationCommitJournalError("durable commit intent is unavailable") from error
  if durable!=intent or outcome["intent_sha256"]!=intent["intent_sha256"]:raise MutationCommitJournalError("commit outcome does not match durable intent")
  return self._persist_once(self.outcomes/f"{intent['intent_sha256']}.json",outcome,"commit outcome")
 def record_simulated_abort(self,intent:dict[str,Any],action:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_commit_intent(intent);validate_mutation_pending_action(action)
  if action["intent_sha256"]!=intent["intent_sha256"] or action["requested_action"]!="abort-simulated" or action["intent_status"]!="expired" or action["allowed"] is not True or action["apply"] is not False:raise MutationCommitJournalError("pending action does not authorize simulated abort")
  try:durable=json.loads((self.intents/f"{intent['intent_sha256']}.json").read_text(encoding="utf-8"))
  except (OSError,json.JSONDecodeError) as error:raise MutationCommitJournalError("durable commit intent is unavailable") from error
  if durable!=intent:raise MutationCommitJournalError("commit intent does not match durable record")
  self._persist_once(self.actions/f"{intent['intent_sha256']}.json",action,"pending action")
  outcome=resolve_commit_intent(intent,intent["expected_generation"],completed_at=action["observed_at"])
  return self.record_outcome(intent,outcome)
 def recover(self)->dict[str,int]:
  intents={}
  for path in sorted(self.intents.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_commit_intent(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationCommitJournalError("commit journal is corrupt") from error
   if path.stem!=item["intent_sha256"]:raise MutationCommitJournalError("commit journal is corrupt")
   intents[path.stem]=item
  resolved=0
  for path in sorted(self.actions.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_pending_action(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationCommitJournalError("commit journal is corrupt") from error
   if path.stem!=item["intent_sha256"] or path.stem not in intents or item["requested_action"]!="abort-simulated" or item["allowed"] is not True:raise MutationCommitJournalError("commit journal contains invalid pending action")
  for path in sorted(self.outcomes.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_commit_outcome(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationCommitJournalError("commit journal is corrupt") from error
   if path.stem!=item["intent_sha256"] or path.stem not in intents:raise MutationCommitJournalError("commit journal contains orphan outcome")
   resolved+=1
  return {"intents":len(intents),"resolved":resolved,"pending":len(intents)-resolved}
 def inspect_pending(self,*,observed_at:int,status_filter:str="all")->dict[str,Any]:
  if status_filter not in {"all","pending","expired"}:raise MutationCommitJournalError("invalid pending inventory filter")
  self.recover();entries=[]
  for path in sorted(self.intents.glob("*.json")):
   intent=json.loads(path.read_text(encoding="utf-8"));id=intent["intent_sha256"]
   if (self.outcomes/f"{id}.json").exists():continue
   action_path=self.actions/f"{id}.json";action=None if not action_path.exists() else json.loads(action_path.read_text(encoding="utf-8"))
   status="expired" if observed_at>intent["expires_at"] else "pending"
   if status_filter!="all" and status!=status_filter:continue
   entries.append({"intent_sha256":id,"status":status,"expires_at":intent["expires_at"],"action_sha256":None if action is None else action["action_sha256"]})
  unsigned={"schema":"ailig.mutation-pending-inventory/0.1","observed_at":observed_at,"filter":status_filter,"entries":entries,"read_only":True}
  return validate_mutation_pending_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
