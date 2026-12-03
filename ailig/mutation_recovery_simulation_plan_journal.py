"""Append-only durable journal for non-applying recovery simulation plans."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_recovery_simulation_plan

class MutationRecoverySimulationPlanJournalError(ValueError):pass
class MutationRecoverySimulationPlanJournal:
 def __init__(self,root:str|Path):self.plans=Path(root)/"mutation-recovery-simulation-plans";self.plans.mkdir(parents=True,exist_ok=True)
 def record(self,plan:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_simulation_plan(plan);path=self.plans/f"{plan['plan_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.plans)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(plan));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_simulation_plan(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoverySimulationPlanJournalError("existing recovery simulation plan is unavailable") from error
   if existing!=plan:raise MutationRecoverySimulationPlanJournalError("conflicting recovery simulation plan already exists")
   return existing,False
  return plan,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.plans.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_simulation_plan(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoverySimulationPlanJournalError("recovery simulation plan journal is corrupt") from error
   if path.stem!=item["plan_sha256"]:raise MutationRecoverySimulationPlanJournalError("recovery simulation plan journal is corrupt")
   recovered.append(item)
  return recovered
