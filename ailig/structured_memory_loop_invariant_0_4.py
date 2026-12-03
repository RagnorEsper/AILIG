"""Persistent temporal-memory invariant for one bounded loop iteration 0.4."""
from __future__ import annotations
from typing import Any
from ailig.structured_memory_join_0_4 import _initial_state,prove_structured_memory_joins_0_4
from ailig.structured_memory_schedule_0_4 import validate_structured_memory_schedule_0_4
from ailig.validator import ValidationError,canonical_hash
def _fail(path,message):raise ValidationError(path,message)
def validate_structured_memory_loop_invariant_plan_0_4(value:Any)->dict[str,Any]:
 members={"schema","schedule","initial_state","read_only","plan_sha256"}
 if not isinstance(value,dict) or set(value)!=members:_fail("$","memory loop invariant plan members differ")
 if value["schema"]!="ailig.structured-memory-loop-invariant-plan/0.4" or value["read_only"] is not True:_fail("$.schema","unsupported memory loop invariant plan")
 schedule=validate_structured_memory_schedule_0_4(value["schedule"]);_initial_state(schedule["memory"],value["initial_state"])
 unsigned={key:member for key,member in value.items() if key!="plan_sha256"}
 if value["plan_sha256"]!=canonical_hash(unsigned):_fail("$.plan_sha256","memory loop invariant plan identity mismatch")
 return value
def build_structured_memory_loop_invariant_plan_0_4(schedule,initial_state):
 unsigned={"schema":"ailig.structured-memory-loop-invariant-plan/0.4","schedule":schedule,"initial_state":initial_state,"read_only":True};return validate_structured_memory_loop_invariant_plan_0_4({**unsigned,"plan_sha256":canonical_hash(unsigned)})
def prove_structured_memory_loop_invariant_0_4(value):
 plan=validate_structured_memory_loop_invariant_plan_0_4(value);analysis=prove_structured_memory_joins_0_4(plan["schedule"],_declared_initial_state=plan["initial_state"],_require_closed=False)
 if any(state!=plan["initial_state"] for state in analysis["exit_states"]):_fail("$.schedule","loop iteration does not preserve temporal invariant")
 unsigned={"schema":"ailig.structured-memory-loop-invariant-proof/0.4","plan_sha256":plan["plan_sha256"],"schedule_sha256":plan["schedule"]["schedule_sha256"],"initial_state":plan["initial_state"],"joins":analysis["joins"],"calls":analysis["calls"],"exit_states":analysis["exit_states"],"read_only":True};return {**unsigned,"proof_sha256":canonical_hash(unsigned)}
