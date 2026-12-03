"""Total hash-bound outcomes for structured linked AILIG 0.3."""
from __future__ import annotations
from typing import Any
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.typed_function_body_0_3 import INTEGER_TYPES
from ailig.validator import ValidationError,canonical_hash

def _failure(phase:str,code:str,detail:str)->dict[str,str]:return {"phase":phase,"code":code,"detail":detail}
def _classify(message:str)->dict[str,str]:
    if "division by zero" in message:
        name=next((candidate for candidate in INTEGER_TYPES if f"{candidate} division by zero" in message),"integer")
        return _failure("execution","division_by_zero",f"checked {name} division has zero divisor")
    if "arithmetic overflow" in message:return _failure("execution","arithmetic_overflow","checked arithmetic exceeded its domain")
    if "entrypoint" in message:return _failure("entrypoint","invalid_entrypoint","entrypoint is not an exported linked function")
    if "argument" in message:return _failure("arguments","invalid_arguments","arguments differ from the entry signature")
    if message.startswith("resource:"):
        code=message.split(":",1)[1];return _failure("resources",code,"structured linked execution budget was exceeded")
    if message in {"call_depth_exceeded","operation_budget_exceeded","trace_budget_exceeded","argument_bytes_exceeded","live_value_bytes_exceeded"}:return _failure("resources",message,"structured linked execution budget was exceeded")
    return _failure("execution","internal_error","validated linked execution failed unexpectedly")

def execute_structured_linked_module_outcome_0_3(linked:Any,entrypoint:Any,arguments:Any,limits:Any)->dict[str,Any]:
    base={"schema":"ailig.structured-linked-execution-outcome/0.3","linked_input_sha256":canonical_hash(linked),"linked_sha256":linked.get("linked_sha256") if isinstance(linked,dict) and isinstance(linked.get("linked_sha256"),str) else None,"entrypoint":entrypoint,"arguments":arguments,"limits":limits,"read_only":True}
    receipt=None;failure=None
    try:validate_structured_linked_module_0_3(linked)
    except Exception:failure=_failure("validation","invalid_linked","structured linked module validation failed")
    if failure is None:
        try:validate_structured_linked_execution_limits_0_3(limits)
        except Exception:failure=_failure("resources","invalid_limits","structured linked limits validation failed")
    if failure is None and not isinstance(entrypoint,str):failure=_failure("entrypoint","invalid_entrypoint","entrypoint must be a string")
    if failure is None and not isinstance(arguments,list):failure=_failure("arguments","invalid_container","arguments must be an array")
    if failure is None:
        try:receipt=execute_structured_linked_module_0_3(linked,entrypoint,arguments,limits)
        except Exception as error:failure=_classify(str(error))
    unsigned={**base,"status":"succeeded" if failure is None else "failed","receipt":receipt,"failure":failure}
    return {**unsigned,"outcome_sha256":canonical_hash(unsigned)}

def validate_structured_linked_execution_outcome_0_3(value:Any,linked:Any)->dict[str,Any]:
    fields={"schema","linked_input_sha256","linked_sha256","entrypoint","arguments","limits","status","receipt","failure","read_only","outcome_sha256"}
    if not isinstance(value,dict) or set(value)!=fields:raise ValidationError("$","invalid structured linked outcome fields")
    expected=execute_structured_linked_module_outcome_0_3(linked,value["entrypoint"],value["arguments"],value["limits"])
    if value!=expected:raise ValidationError("$","structured linked outcome mismatch")
    return value
