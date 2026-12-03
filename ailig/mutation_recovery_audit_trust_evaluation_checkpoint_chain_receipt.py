"""Compact receipt for an explicitly derived checkpoint chain."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt

class MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptError(ValueError):pass
def build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(chain:dict[str,Any])->dict[str,Any]:
 chain=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain(chain);unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt/0.1","chain_sha256":chain["chain_sha256"],"genesis_checkpoint_sha256":chain["genesis_checkpoint_sha256"],"target_checkpoint_sha256":chain["target_checkpoint_sha256"],"terminal_checkpoint_sha256":chain["checkpoint_path"][-1],"checkpoint_path_sha256":canonical_hash(chain["checkpoint_path"]),"length":chain["length"],"verified":True,"read_only":True}
 return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt({**unsigned,"receipt_sha256":canonical_hash(unsigned)})
def verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(receipt:dict[str,Any],chain:dict[str,Any])->dict[str,Any]:
 receipt=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(receipt);expected=build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(chain)
 if receipt!=expected:raise MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptError("checkpoint chain receipt does not match chain")
 return receipt
