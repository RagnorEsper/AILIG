"""Total source-to-linked-outcome transaction for structured AILIG-G 0.3."""
from __future__ import annotations
import hashlib
from typing import Any
from ailig.memory_json_0_4 import equal
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
from ailig.validator import canonical_hash

def run_g_structured_transaction_0_3(source:str,source_name:str,entrypoint:Any,arguments:Any,limits:Any)->dict[str,Any]:
    base={"schema":"ailig.g-structured-transaction/0.3","source_name":source_name,"source_sha256":hashlib.sha256(source.encode("utf-8")).hexdigest(),"entrypoint":entrypoint,"arguments":arguments,"limits":limits,"read_only":True}
    try:
        interface,bodies,linked=compile_g_structured_0_3(source);source_map=build_g_structured_source_map_0_3(source,source_name);compilation={"status":"succeeded","interface":interface,"bodies":bodies,"linked":linked,"source_map":source_map};execution=execute_structured_linked_module_outcome_0_3(linked,entrypoint,arguments,limits);status=execution["status"]
    except BoundedSyntaxError as error:
        compilation={"status":"failed","diagnostic":error.as_value()};execution={"status":"skipped","reason":"compile_failed"};status="failed"
    except Exception as error:
        compilation={"status":"failed","diagnostic":{"schema":"ailig.g-diagnostic/0.3","line":1,"column":1,"code":"compilation_failed","message":str(error)}};execution={"status":"skipped","reason":"compile_failed"};status="failed"
    unsigned={**base,"status":status,"compilation":compilation,"execution":execution};return {**unsigned,"transaction_sha256":canonical_hash(unsigned)}

def validate_g_structured_transaction_0_3(value:Any,source:str)->dict[str,Any]:
    if not isinstance(value,dict):raise ValueError("transaction must be object")
    expected=run_g_structured_transaction_0_3(source,value.get("source_name"),value.get("entrypoint"),value.get("arguments"),value.get("limits"))
    if not equal(expected, value):raise ValueError("structured source transaction mismatch")
    return value
