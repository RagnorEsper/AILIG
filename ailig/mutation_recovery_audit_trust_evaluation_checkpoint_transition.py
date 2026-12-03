"""Explicit append-only transition between complete trust evaluation checkpoints."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_audit_trust_evaluation_checkpoint,validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition

def build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(previous:dict[str,Any],current:dict[str,Any])->dict[str,Any]:
 previous=validate_mutation_recovery_audit_trust_evaluation_checkpoint(previous);current=validate_mutation_recovery_audit_trust_evaluation_checkpoint(current);previous_ids={item["binding_sha256"] for item in previous["inventory"]["entries"]};current_ids={item["binding_sha256"] for item in current["inventory"]["entries"]};added=sorted(current_ids-previous_ids);unsigned={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-transition/0.1","previous_checkpoint":previous,"current_checkpoint":current,"added_binding_sha256":added,"append_only":True,"changed":True,"read_only":True}
 return validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition({**unsigned,"transition_sha256":canonical_hash(unsigned)})
