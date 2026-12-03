"""Append-only journal for compact checkpoint chain receipts."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_inventory,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection

class MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError(ValueError):pass
class MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal:
 def __init__(self,root:str|Path):self.receipts=Path(root)/"mutation-recovery-audit-trust-evaluation-chain-receipts";self.receipts.mkdir(parents=True,exist_ok=True)
 def record(self,receipt:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(receipt);path=self.receipts/f"{receipt['receipt_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.receipts)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(receipt));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError("existing checkpoint chain receipt is unavailable") from error
   if existing!=receipt:raise MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError("conflicting checkpoint chain receipt already exists")
   return existing,False
  return receipt,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.receipts.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError("checkpoint chain receipt journal is corrupt") from error
   if path.stem!=item["receipt_sha256"]:raise MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError("checkpoint chain receipt journal is corrupt")
   recovered.append(item)
  return recovered
 def inventory(self,genesis_checkpoint_sha256:str|None=None,target_checkpoint_sha256:str|None=None)->dict[str,Any]:
  for name,value in (("genesis",genesis_checkpoint_sha256),("target",target_checkpoint_sha256)):
   if value is not None and (not isinstance(value,str) or len(value)!=64 or any(character not in "0123456789abcdef" for character in value)):raise MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError(f"invalid checkpoint chain {name} filter")
  entries=[receipt for receipt in self.recover() if (genesis_checkpoint_sha256 is None or receipt["genesis_checkpoint_sha256"]==genesis_checkpoint_sha256) and (target_checkpoint_sha256 is None or receipt["target_checkpoint_sha256"]==target_checkpoint_sha256)];unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory/0.1","genesis_checkpoint_sha256":genesis_checkpoint_sha256,"target_checkpoint_sha256":target_checkpoint_sha256,"entries":entries,"count":len(entries),"read_only":True}
  return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
 def select(self,receipt_sha256:str)->dict[str,Any]:
  if not isinstance(receipt_sha256,str) or len(receipt_sha256)!=64 or any(character not in "0123456789abcdef" for character in receipt_sha256):raise MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError("invalid checkpoint chain receipt selection identity")
  matches=[receipt for receipt in self.recover() if receipt["receipt_sha256"]==receipt_sha256];receipt=matches[0] if matches else None;unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection/0.1","requested_receipt_sha256":receipt_sha256,"found":receipt is not None,"receipt":receipt,"read_only":True}
  return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection({**unsigned,"selection_sha256":canonical_hash(unsigned)})
