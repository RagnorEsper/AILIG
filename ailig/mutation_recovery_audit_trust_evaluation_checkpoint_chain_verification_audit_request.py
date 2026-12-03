"""Immutable, non-authorizing request to audit one exactly selected verification."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request

def build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(selection:dict[str,Any])->dict[str,Any]:
 selection=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection(selection)
 if not selection["found"]:raise ValueError("checkpoint chain verification selection is absent")
 unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request/0.1","selection":selection,"purpose":"integrity-review","authorize":False,"apply":False,"read_only":True}
 return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request({**unsigned,"request_sha256":canonical_hash(unsigned)})
