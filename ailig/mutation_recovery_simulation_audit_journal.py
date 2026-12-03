"""Append-only journal for read-only recovery simulation audit checkpoints."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_recovery_simulation_audit

class MutationRecoverySimulationAuditJournalError(ValueError):pass
class MutationRecoverySimulationAuditJournal:
 def __init__(self,root:str|Path):self.audits=Path(root)/"mutation-recovery-simulation-audits";self.audits.mkdir(parents=True,exist_ok=True)
 def record(self,audit:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_simulation_audit(audit);path=self.audits/f"{audit['audit_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.audits)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(audit));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_simulation_audit(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoverySimulationAuditJournalError("existing recovery simulation audit is unavailable") from error
   if existing!=audit:raise MutationRecoverySimulationAuditJournalError("conflicting recovery simulation audit already exists")
   return existing,False
  return audit,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.audits.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_simulation_audit(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoverySimulationAuditJournalError("recovery simulation audit journal is corrupt") from error
   if path.stem!=item["audit_sha256"]:raise MutationRecoverySimulationAuditJournalError("recovery simulation audit journal is corrupt")
   recovered.append(item)
  return recovered
