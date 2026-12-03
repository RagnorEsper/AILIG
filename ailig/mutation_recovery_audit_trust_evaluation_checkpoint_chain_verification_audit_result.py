"""Canonical non-authorizing result for one immutable verification audit request."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result

def audit_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification(request:dict[str,Any])->dict[str,Any]:
 request=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(request)
 unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result/0.1","request_sha256":request["request_sha256"],"verification_sha256":request["selection"]["requested_verification_sha256"],"status":"confirmed","authorize":False,"apply":False,"read_only":True}
 return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result({**unsigned,"result_sha256":canonical_hash(unsigned)})
