"""Read-only local trust policy for externally signed recovery audit attestations."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_audit_trust_evaluation,validate_mutation_recovery_audit_trust_policy,validate_mutation_recovery_simulation_attestation

def build_mutation_recovery_audit_trust_policy(policy:str,trusted_public_keys:list[str])->dict[str,Any]:
 unsigned={"schema":"ailig.mutation-recovery-audit-trust-policy/0.1","policy":policy,"trusted_public_keys":sorted(set(trusted_public_keys)),"read_only":True}
 return validate_mutation_recovery_audit_trust_policy({**unsigned,"policy_sha256":canonical_hash(unsigned)})
def evaluate_mutation_recovery_audit_trust(policy:dict[str,Any],attestation:dict[str,Any])->dict[str,Any]:
 validate_mutation_recovery_audit_trust_policy(policy);validate_mutation_recovery_simulation_attestation(attestation);trusted=attestation["public_key"] in policy["trusted_public_keys"];unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation/0.1","policy":policy,"attestation":attestation,"status":"trusted" if trusted else "untrusted","reason":"key_allowlisted" if trusted else "key_not_allowlisted","read_only":True}
 return validate_mutation_recovery_audit_trust_evaluation({**unsigned,"evaluation_sha256":canonical_hash(unsigned)})
