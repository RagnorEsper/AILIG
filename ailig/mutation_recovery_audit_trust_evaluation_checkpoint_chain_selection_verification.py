"""Verification of an exact receipt selection against a caller-supplied chain."""
from __future__ import annotations
from typing import Any
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt import build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt
from ailig.validator import canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection,validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification

def verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection(selection:dict[str,Any],chain:dict[str,Any])->dict[str,Any]:
 selection=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection(selection);chain=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain(chain)
 if not selection["found"]:raise ValueError("checkpoint chain receipt selection is absent")
 if selection["receipt"]!=build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(chain):raise ValueError("selected checkpoint chain receipt does not match supplied chain")
 unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification/0.1","selection":selection,"supplied_chain_sha256":chain["chain_sha256"],"receipt_matches":True,"verified":True,"read_only":True}
 return validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification({**unsigned,"verification_sha256":canonical_hash(unsigned)})
