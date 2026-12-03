"""Durable append-only journal for mutation state chains; never applies mutations."""
from __future__ import annotations
import json,os
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_state

class MutationStateJournalError(ValueError):pass

class MutationStateJournal:
 def __init__(self,root:str|Path):
  self.states=Path(root)/"mutation-states";self.states.mkdir(parents=True,exist_ok=True)
 def _directory(self,plan_sha256:str)->Path:return self.states/plan_sha256
 def load(self,plan_sha256:str)->list[dict[str,Any]]:
  directory=self._directory(plan_sha256)
  if not directory.exists():return []
  chain=[]
  try:paths=sorted(directory.glob("*.json"))
  except OSError as error:raise MutationStateJournalError("mutation state journal is unavailable") from error
  for index,path in enumerate(paths):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_state(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationStateJournalError("mutation state journal is corrupt") from error
   expected=f"{index:020d}.json"
   if path.name!=expected or item["plan_sha256"]!=plan_sha256 or item["sequence"]!=index:raise MutationStateJournalError("mutation state journal is corrupt")
   if index==0:
    if item["state"]!="planned":raise MutationStateJournalError("mutation state journal is corrupt")
   elif item["predecessor_sha256"]!=chain[-1]["state_sha256"] or item["previous_state"]!=chain[-1]["state"]:raise MutationStateJournalError("mutation state journal is corrupt")
   chain.append(item)
  return chain
 def append(self,item:dict[str,Any])->dict[str,Any]:
  validate_mutation_state(item);chain=self.load(item["plan_sha256"]);expected=len(chain)
  if item["sequence"]!=expected:raise MutationStateJournalError("mutation state sequence mismatch")
  if expected==0:
   if item["state"]!="planned":raise MutationStateJournalError("first mutation state must be planned")
  elif item["predecessor_sha256"]!=chain[-1]["state_sha256"] or item["previous_state"]!=chain[-1]["state"]:raise MutationStateJournalError("mutation state predecessor mismatch")
  directory=self._directory(item["plan_sha256"]);directory.mkdir(parents=True,exist_ok=True);path=directory/f"{expected:020d}.json"
  try:descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  except FileExistsError as error:raise MutationStateJournalError("mutation state was already appended") from error
  with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(item));stream.flush();os.fsync(stream.fileno())
  if os.name!="nt":
   descriptor=os.open(directory,os.O_RDONLY)
   try:os.fsync(descriptor)
   finally:os.close(descriptor)
  return item
