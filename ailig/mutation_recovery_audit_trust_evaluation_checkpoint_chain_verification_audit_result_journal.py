"""Append-only one-result-per-request journal for verification audits."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request_journal import MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal
from ailig.validator import canonical_bytes,canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_inventory,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_selection
class MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournalError(ValueError):pass
class MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal:
 def __init__(self,root:str|Path):self.root=Path(root);self.results=self.root/"mutation-recovery-audit-trust-evaluation-chain-verification-audit-results";self.results.mkdir(parents=True,exist_ok=True)
 def record(self,result:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result(result);requests=MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal(self.root).recover();matches=[request for request in requests if request["request_sha256"]==result["request_sha256"]]
  if len(matches)!=1 or matches[0]["selection"]["requested_verification_sha256"]!=result["verification_sha256"]:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournalError("verification audit result has no exact persisted request")
  path=self.results/f"{result['request_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.results)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(result));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournalError("existing verification audit result is unavailable") from error
   if existing!=result:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournalError("conflicting verification audit result already exists")
   return existing,False
  return result,True
 def recover(self)->list[dict[str,Any]]:
  requests={item["request_sha256"]:item for item in MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal(self.root).recover()};recovered=[]
  for path in sorted(self.results.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournalError("verification audit result journal is corrupt") from error
   request=requests.get(item["request_sha256"])
   if path.stem!=item["request_sha256"] or request is None or request["selection"]["requested_verification_sha256"]!=item["verification_sha256"]:raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournalError("verification audit result journal is corrupt")
   recovered.append(item)
  return recovered
 def inventory(self)->dict[str,Any]:
  requests=MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal(self.root).recover();results={item["request_sha256"]:item for item in self.recover()};entries=[{"request":request,"result":results.get(request["request_sha256"]),"status":"complete" if request["request_sha256"] in results else "pending"} for request in requests];pending=sum(entry["status"]=="pending" for entry in entries);unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory/0.1","entries":entries,"pending_count":pending,"complete_count":len(entries)-pending,"count":len(entries),"read_only":True}
  return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
 def select(self,request_sha256:str)->dict[str,Any]:
  if not isinstance(request_sha256,str) or len(request_sha256)!=64 or any(character not in "0123456789abcdef" for character in request_sha256):raise MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournalError("invalid verification audit selection hash")
  inventory=self.inventory();matches=[entry for entry in inventory["entries"] if entry["request"]["request_sha256"]==request_sha256];entry=matches[0] if matches else None;unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection/0.1","requested_request_sha256":request_sha256,"found":entry is not None,"entry":entry,"read_only":True}
  return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_selection({**unsigned,"selection_sha256":canonical_hash(unsigned)})
