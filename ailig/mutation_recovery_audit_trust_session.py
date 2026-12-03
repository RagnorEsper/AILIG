"""Immutable, hash-pinned session for a bounded local audit trust policy."""
from __future__ import annotations
import copy,json,os,stat
from pathlib import Path
from typing import Any
from ailig.mutation_recovery_audit_trust import evaluate_mutation_recovery_audit_trust
from ailig.validator import canonical_hash,validate_mutation_recovery_audit_trust_policy,validate_mutation_recovery_audit_trust_session_evaluation,validate_mutation_recovery_audit_trust_session_receipt

MAX_POLICY_BYTES=65536
class MutationRecoveryAuditTrustSessionError(ValueError):pass
class MutationRecoveryAuditTrustSession:
 def __init__(self,policy:dict[str,Any]):self._policy=copy.deepcopy(validate_mutation_recovery_audit_trust_policy(policy))
 @classmethod
 def load(cls,path:str|Path,expected_policy_sha256:str)->"MutationRecoveryAuditTrustSession":
  if not isinstance(expected_policy_sha256,str) or len(expected_policy_sha256)!=64 or any(character not in "0123456789abcdef" for character in expected_policy_sha256):raise MutationRecoveryAuditTrustSessionError("invalid expected audit trust policy identity")
  target=Path(path)
  try:
   metadata=target.lstat()
   if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISREG(metadata.st_mode):raise MutationRecoveryAuditTrustSessionError("audit trust policy must be a regular non-symlink file")
   flags=os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NOFOLLOW",0);descriptor=os.open(target,flags)
   try:
    opened=os.fstat(descriptor)
    if not stat.S_ISREG(opened.st_mode) or opened.st_size>MAX_POLICY_BYTES:raise MutationRecoveryAuditTrustSessionError("audit trust policy is unavailable or too large")
    data=os.read(descriptor,MAX_POLICY_BYTES+1)
    if len(data)>MAX_POLICY_BYTES or os.read(descriptor,1):raise MutationRecoveryAuditTrustSessionError("audit trust policy is unavailable or too large")
   finally:os.close(descriptor)
   policy=json.loads(data.decode("utf-8"));validate_mutation_recovery_audit_trust_policy(policy)
  except MutationRecoveryAuditTrustSessionError:raise
  except (OSError,UnicodeError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustSessionError("audit trust policy is unavailable") from error
  if policy["policy_sha256"]!=expected_policy_sha256:raise MutationRecoveryAuditTrustSessionError("audit trust policy identity mismatch")
  return cls(policy)
 def policy(self)->dict[str,Any]:return copy.deepcopy(self._policy)
 def receipt(self)->dict[str,Any]:
  unsigned={"schema":"ailig.mutation-recovery-audit-trust-session-receipt/0.1","policy_sha256":self._policy["policy_sha256"],"max_policy_bytes":MAX_POLICY_BYTES,"regular_file":True,"symlink_allowed":False,"immutable_snapshot":True,"read_only":True}
  return validate_mutation_recovery_audit_trust_session_receipt({**unsigned,"receipt_sha256":canonical_hash(unsigned)})
 def evaluate(self,attestation:dict[str,Any])->dict[str,Any]:return evaluate_mutation_recovery_audit_trust(self._policy,attestation)
 def evaluate_bound(self,attestation:dict[str,Any])->dict[str,Any]:
  unsigned={"schema":"ailig.mutation-recovery-audit-trust-session-evaluation/0.1","session_receipt":self.receipt(),"evaluation":self.evaluate(attestation),"read_only":True}
  return validate_mutation_recovery_audit_trust_session_evaluation({**unsigned,"binding_sha256":canonical_hash(unsigned)})

def open_and_record_mutation_recovery_audit_trust_session(policy_path:str|Path,expected_policy_sha256:str,journal_root:str|Path)->tuple[MutationRecoveryAuditTrustSession,dict[str,Any],bool]:
 from ailig.mutation_recovery_audit_trust_session_journal import MutationRecoveryAuditTrustSessionJournal
 session=MutationRecoveryAuditTrustSession.load(policy_path,expected_policy_sha256);receipt,created=MutationRecoveryAuditTrustSessionJournal(journal_root).record(session.receipt());return session,receipt,created
