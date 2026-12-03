"""Append-only journal for compact selected-chain verifications."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_inventory,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection

class MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournalError(ValueError):pass
class MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal:
 def __init__(self,root:str|Path):self.verifications=Path(root)/"mutation-recovery-audit-trust-evaluation-chain-verifications";self.verifications.mkdir(parents=True,exist_ok=True)
 def record(self,verification:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification(verification);path=self.verifications/f"{verification['verification_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.verifications)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(verification));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournalError("existing checkpoint chain verification is unavailable") from error
   if existing!=verification:raise MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournalError("conflicting checkpoint chain verification already exists")
   return existing,False
  return verification,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.verifications.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournalError("checkpoint chain verification journal is corrupt") from error
   if path.stem!=item["verification_sha256"]:raise MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournalError("checkpoint chain verification journal is corrupt")
   recovered.append(item)
  return recovered
 def inventory(self,supplied_chain_sha256:str|None=None,requested_receipt_sha256:str|None=None)->dict[str,Any]:
  for name,value in (("chain",supplied_chain_sha256),("receipt",requested_receipt_sha256)):
   if value is not None and (not isinstance(value,str) or len(value)!=64 or any(character not in "0123456789abcdef" for character in value)):raise MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournalError(f"invalid checkpoint chain verification {name} filter")
  entries=[item for item in self.recover() if (supplied_chain_sha256 is None or item["supplied_chain_sha256"]==supplied_chain_sha256) and (requested_receipt_sha256 is None or item["selection"]["requested_receipt_sha256"]==requested_receipt_sha256)];unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory/0.1","supplied_chain_sha256":supplied_chain_sha256,"requested_receipt_sha256":requested_receipt_sha256,"entries":entries,"count":len(entries),"read_only":True}
  return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
 def select(self,verification_sha256:str)->dict[str,Any]:
  if not isinstance(verification_sha256,str) or len(verification_sha256)!=64 or any(character not in "0123456789abcdef" for character in verification_sha256):raise MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournalError("invalid checkpoint chain verification selection hash")
  matches=[item for item in self.recover() if item["verification_sha256"]==verification_sha256];verification=matches[0] if matches else None;unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection/0.1","requested_verification_sha256":verification_sha256,"found":verification is not None,"verification":verification,"read_only":True}
  return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection({**unsigned,"selection_sha256":canonical_hash(unsigned)})
