"""Append-only journal for immutable checkpoint-chain verification audit requests."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request
class MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournalError(ValueError):pass
class MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal:
 def __init__(self,root:str|Path):self.requests=Path(root)/"mutation-recovery-audit-trust-evaluation-chain-verification-audit-requests";self.requests.mkdir(parents=True,exist_ok=True)
 def record(self,request:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(request);path=self.requests/f"{request['request_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.requests)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(request));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournalError("existing verification audit request is unavailable") from error
   if existing!=request:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournalError("conflicting verification audit request already exists")
   return existing,False
  return request,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.requests.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournalError("verification audit request journal is corrupt") from error
   if path.stem!=item["request_sha256"]:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournalError("verification audit request journal is corrupt")
   recovered.append(item)
  return recovered
