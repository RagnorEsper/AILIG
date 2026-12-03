"""Append-only journal for complete audit trust evaluation checkpoints."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_recovery_audit_trust_evaluation_checkpoint

class MutationRecoveryAuditTrustEvaluationCheckpointJournalError(ValueError):pass
class MutationRecoveryAuditTrustEvaluationCheckpointJournal:
 def __init__(self,root:str|Path):self.checkpoints=Path(root)/"mutation-recovery-audit-trust-evaluation-checkpoints";self.checkpoints.mkdir(parents=True,exist_ok=True)
 def record(self,checkpoint:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_audit_trust_evaluation_checkpoint(checkpoint);path=self.checkpoints/f"{checkpoint['checkpoint_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.checkpoints)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(checkpoint));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointJournalError("existing audit trust evaluation checkpoint is unavailable") from error
   if existing!=checkpoint:raise MutationRecoveryAuditTrustEvaluationCheckpointJournalError("conflicting audit trust evaluation checkpoint already exists")
   return existing,False
  return checkpoint,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.checkpoints.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointJournalError("audit trust evaluation checkpoint journal is corrupt") from error
   if path.stem!=item["checkpoint_sha256"]:raise MutationRecoveryAuditTrustEvaluationCheckpointJournalError("audit trust evaluation checkpoint journal is corrupt")
   recovered.append(item)
  return recovered
