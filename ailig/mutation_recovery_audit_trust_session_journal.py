"""Append-only journal for immutable audit trust session opening receipts."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_mutation_recovery_audit_trust_session_inventory,validate_mutation_recovery_audit_trust_session_receipt

class MutationRecoveryAuditTrustSessionJournalError(ValueError):pass
class MutationRecoveryAuditTrustSessionJournal:
 def __init__(self,root:str|Path):self.receipts=Path(root)/"mutation-recovery-audit-trust-sessions";self.receipts.mkdir(parents=True,exist_ok=True)
 def record(self,receipt:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_audit_trust_session_receipt(receipt);path=self.receipts/f"{receipt['receipt_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.receipts)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(receipt));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_session_receipt(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustSessionJournalError("existing audit trust session receipt is unavailable") from error
   if existing!=receipt:raise MutationRecoveryAuditTrustSessionJournalError("conflicting audit trust session receipt already exists")
   return existing,False
  return receipt,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.receipts.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_session_receipt(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustSessionJournalError("audit trust session receipt journal is corrupt") from error
   if path.stem!=item["receipt_sha256"]:raise MutationRecoveryAuditTrustSessionJournalError("audit trust session receipt journal is corrupt")
   recovered.append(item)
  return recovered
 def inventory(self,policy_sha256:str|None=None)->dict[str,Any]:
  if policy_sha256 is not None and (not isinstance(policy_sha256,str) or len(policy_sha256)!=64 or any(character not in "0123456789abcdef" for character in policy_sha256)):raise MutationRecoveryAuditTrustSessionJournalError("invalid audit trust policy filter")
  entries=[receipt for receipt in self.recover() if policy_sha256 is None or receipt["policy_sha256"]==policy_sha256];unsigned={"schema":"ailig.mutation-recovery-audit-trust-session-inventory/0.1","policy_sha256":policy_sha256,"entries":entries,"count":len(entries),"read_only":True}
  return validate_mutation_recovery_audit_trust_session_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
