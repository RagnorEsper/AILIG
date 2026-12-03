"""Canonical chain between explicitly selected trust evaluation checkpoints."""
from __future__ import annotations
from pathlib import Path
from typing import Any
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition_journal import MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal
from ailig.validator import canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain

class MutationRecoveryAuditTrustEvaluationCheckpointChainError(ValueError):pass
def derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain(root:str|Path,genesis_checkpoint_sha256:str,target_checkpoint_sha256:str)->dict[str,Any]:
 transitions=MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal(root).recover();by_previous={item["previous_checkpoint"]["checkpoint_sha256"]:item for item in transitions};selected=[];path=[genesis_checkpoint_sha256];cursor=genesis_checkpoint_sha256
 while cursor!=target_checkpoint_sha256:
  if cursor in path[:-1]:raise MutationRecoveryAuditTrustEvaluationCheckpointChainError("checkpoint transition cycle detected")
  transition=by_previous.get(cursor)
  if transition is None:raise MutationRecoveryAuditTrustEvaluationCheckpointChainError("checkpoint target is unreachable from explicit genesis")
  selected.append(transition);cursor=transition["current_checkpoint"]["checkpoint_sha256"]
  if cursor in path:raise MutationRecoveryAuditTrustEvaluationCheckpointChainError("checkpoint transition cycle detected")
  path.append(cursor)
 unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain/0.1","genesis_checkpoint_sha256":genesis_checkpoint_sha256,"target_checkpoint_sha256":target_checkpoint_sha256,"transitions":selected,"checkpoint_path":path,"length":len(selected),"reachable":True,"read_only":True}
 return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain({**unsigned,"chain_sha256":canonical_hash(unsigned)})
