"""Assemble externally signed backend start evidence."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_backend_start_attestation,validate_task_backend_start_evidence
def build_task_backend_start_attestation(evidence:dict[str,Any],public_key:str,signature:str)->dict[str,Any]:
 evidence=validate_task_backend_start_evidence(evidence);unsigned={"schema":"ailig.task-backend-start-attestation/0.1","evidence":evidence,"algorithm":"ed25519","public_key":public_key,"signature":signature,"read_only":True}
 return validate_task_backend_start_attestation({**unsigned,"attestation_sha256":canonical_hash(unsigned)})
