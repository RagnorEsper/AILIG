"""Pure canonical identities for future mutable requests."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_idempotency_key

def derive_idempotency_key(principal_sha256:str,operation:str,target:str,request:Any)->dict[str,Any]:
    unsigned={"schema":"ailig.idempotency-key/0.1","principal_sha256":principal_sha256,"operation":operation,"target":target,"request_sha256":canonical_hash(request)}
    return validate_idempotency_key({**unsigned,"key_sha256":canonical_hash(unsigned)})
