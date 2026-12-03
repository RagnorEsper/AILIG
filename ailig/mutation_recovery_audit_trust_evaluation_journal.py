"""Append-only journal for session-bound audit trust evaluations."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_mutation_recovery_audit_trust_evaluation_inventory,validate_mutation_recovery_audit_trust_session_evaluation

class MutationRecoveryAuditTrustEvaluationJournalError(ValueError):pass
class MutationRecoveryAuditTrustEvaluationJournal:
 def __init__(self,root:str|Path):self.evaluations=Path(root)/"mutation-recovery-audit-trust-evaluations";self.evaluations.mkdir(parents=True,exist_ok=True)
 def record(self,evaluation:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_audit_trust_session_evaluation(evaluation);path=self.evaluations/f"{evaluation['binding_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.evaluations)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(evaluation));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_session_evaluation(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationJournalError("existing session-bound audit trust evaluation is unavailable") from error
   if existing!=evaluation:raise MutationRecoveryAuditTrustEvaluationJournalError("conflicting session-bound audit trust evaluation already exists")
   return existing,False
  return evaluation,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.evaluations.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_session_evaluation(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationJournalError("session-bound audit trust evaluation journal is corrupt") from error
   if path.stem!=item["binding_sha256"]:raise MutationRecoveryAuditTrustEvaluationJournalError("session-bound audit trust evaluation journal is corrupt")
   recovered.append(item)
  return recovered
 def inventory(self,policy_sha256:str|None=None,status:str|None=None)->dict[str,Any]:
  if policy_sha256 is not None and (not isinstance(policy_sha256,str) or len(policy_sha256)!=64 or any(character not in "0123456789abcdef" for character in policy_sha256)):raise MutationRecoveryAuditTrustEvaluationJournalError("invalid audit trust policy filter")
  if status not in (None,"trusted","untrusted"):raise MutationRecoveryAuditTrustEvaluationJournalError("invalid audit trust status filter")
  entries=[item for item in self.recover() if (policy_sha256 is None or item["session_receipt"]["policy_sha256"]==policy_sha256) and (status is None or item["evaluation"]["status"]==status)];unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-inventory/0.1","policy_sha256":policy_sha256,"status":status,"entries":entries,"count":len(entries),"read_only":True}
  return validate_mutation_recovery_audit_trust_evaluation_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})

def evaluate_and_record_mutation_recovery_audit_trust(session:Any,attestation:dict[str,Any],journal_root:str|Path)->tuple[dict[str,Any],bool]:
 return MutationRecoveryAuditTrustEvaluationJournal(journal_root).record(session.evaluate_bound(attestation))
