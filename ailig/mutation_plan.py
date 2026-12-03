"""Pure dry-run plans for future state mutations."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_idempotency_reservation,validate_mutation_plan

def plan_namespace_bind(reservation:dict[str,Any],current_generation:str|None,request:dict[str,Any])->dict[str,Any]:
    validate_idempotency_reservation(reservation); key=reservation["key"]
    if key["operation"]!="namespace.bind": raise ValueError("reservation is not for namespace.bind")
    if canonical_hash(request)!=key["request_sha256"]: raise ValueError("request does not match idempotency key")
    if set(request)!={"generation"} or not isinstance(request["generation"],str) or len(request["generation"])!=64: raise ValueError("invalid namespace.bind request")
    if current_generation is not None and (not isinstance(current_generation,str) or len(current_generation)!=64): raise ValueError("invalid current generation")
    unsigned={"schema":"ailig.mutation-plan/0.1","reservation_sha256":reservation["reservation_sha256"],"idempotency_key":key,"operation":"namespace.bind","target":key["target"],"precondition":{"current_generation":current_generation},"request":request,"dry_run":True}
    return validate_mutation_plan({**unsigned,"plan_sha256":canonical_hash(unsigned)})
