"""Assemble an externally signed, optional audit attestation."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_simulation_attestation,validate_mutation_recovery_simulation_audit

def build_mutation_recovery_simulation_attestation(audit:dict[str,Any],public_key:str,signature:str)->dict[str,Any]:
 validate_mutation_recovery_simulation_audit(audit);unsigned={"schema":"ailig.mutation-recovery-simulation-attestation/0.1","audit":audit,"algorithm":"ed25519","public_key":public_key,"signature":signature,"read_only":True}
 return validate_mutation_recovery_simulation_attestation({**unsigned,"attestation_sha256":canonical_hash(unsigned)})
