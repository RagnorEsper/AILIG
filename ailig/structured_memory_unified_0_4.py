"""Path-selected temporal and typed physical memory execution 0.4."""
from __future__ import annotations
from typing import Any
from ailig.memory_access_plan_0_3 import build_memory_access_plan_0_3
from ailig.memory_program_0_3 import build_memory_program_0_3
from ailig.memory_value_program_0_3 import build_memory_value_program_0_3,execute_memory_value_program_0_3
from ailig.structured_memory_schedule_0_4 import execute_structured_memory_schedule_0_4,validate_structured_memory_schedule_0_4
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError,canonical_hash
def _fail(path,message):raise ValidationError(path,message)
def _unique(items,key,path):
 if not isinstance(items,list):_fail(path,"must be an array")
 identities=[]
 for index,item in enumerate(items):
  if not isinstance(item,dict) or key not in item:_fail(f"{path}[{index}]",f"missing {key}")
  identities.append(item[key])
 if len(identities)!=len(set(identities)):_fail(path,"identities must be unique")
 return items
def validate_structured_memory_unified_plan_0_4(value:Any)->dict[str,Any]:
 members={"schema","schedule","entrypoint","arguments","limits","allocations","accesses","initial_regions","writes","read_only","plan_sha256"}
 if not isinstance(value,dict) or set(value)!=members:_fail("$","unified memory plan members differ")
 if value["schema"]!="ailig.structured-memory-unified-plan/0.4" or value["read_only"] is not True or not isinstance(value["entrypoint"],str) or not isinstance(value["arguments"],list):_fail("$.schema","unsupported unified memory plan")
 schedule=validate_structured_memory_schedule_0_4(value["schedule"]);validate_structured_linked_execution_limits_0_3(value["limits"]);_unique(value["allocations"],"region","$.allocations");_unique(value["accesses"],"operation_id","$.accesses");_unique(value["initial_regions"],"region","$.initial_regions");_unique(value["writes"],"operation_id","$.writes")
 operation_ids={placement["operation"]["id"] for placement in schedule["placements"]};access_ops={placement["operation"]["id"] for placement in schedule["placements"] if placement["operation"].get("op") in {"memory.read","memory.write"}};write_ops={placement["operation"]["id"] for placement in schedule["placements"] if placement["operation"].get("op")=="memory.write"}
 if {item["operation_id"] for item in value["accesses"]}!=access_ops:_fail("$.accesses","access templates must cover scheduled reads and writes")
 if {item["operation_id"] for item in value["writes"]}!=write_ops:_fail("$.writes","write templates must cover scheduled writes")
 if not access_ops.issubset(operation_ids):_fail("$.accesses","access references unscheduled operation")
 unsigned={key:member for key,member in value.items() if key!="plan_sha256"}
 if value["plan_sha256"]!=canonical_hash(unsigned):_fail("$.plan_sha256","unified memory plan identity mismatch")
 return value
def build_structured_memory_unified_plan_0_4(schedule:Any,entrypoint:str,arguments:list[dict[str,Any]],limits:Any,allocations:list[dict[str,Any]],accesses:list[dict[str,Any]],initial_regions:list[dict[str,Any]],writes:list[dict[str,Any]])->dict[str,Any]:
 unsigned={"schema":"ailig.structured-memory-unified-plan/0.4","schedule":schedule,"entrypoint":entrypoint,"arguments":arguments,"limits":limits,"allocations":allocations,"accesses":accesses,"initial_regions":initial_regions,"writes":writes,"read_only":True};return validate_structured_memory_unified_plan_0_4({**unsigned,"plan_sha256":canonical_hash(unsigned)})
def execute_structured_memory_unified_plan_0_4(value:Any)->dict[str,Any]:
 plan=validate_structured_memory_unified_plan_0_4(value);scheduled=execute_structured_memory_schedule_0_4(plan["schedule"],plan["entrypoint"],plan["arguments"],plan["limits"]);selected_ids=[item["operation_id"] for item in scheduled["selection"]];operations_by_id={placement["operation"]["id"]:placement["operation"] for placement in plan["schedule"]["placements"]};operations=[operations_by_id[identity] for identity in selected_ids];temporal=build_memory_program_0_3(plan["schedule"]["memory"],operations);selected=set(selected_ids);created={item["region"] for item in operations if item["op"]=="memory.create"};accesses=[item for item in plan["accesses"] if item["operation_id"] in selected];allocations=[item for item in plan["allocations"] if item["region"] in created];access_plan=build_memory_access_plan_0_3(plan["schedule"]["module"]["interface"],temporal,allocations,accesses);initial=[item for item in plan["initial_regions"] if item["region"] in created];writes=[item for item in plan["writes"] if item["operation_id"] in selected];value_program=build_memory_value_program_0_3(access_plan,initial,writes);physical=execute_memory_value_program_0_3(value_program);unsigned={"schema":"ailig.structured-memory-unified-receipt/0.4","plan_sha256":plan["plan_sha256"],"schedule_execution_sha256":scheduled["execution_sha256"],"temporal_execution_sha256":scheduled["memory_execution_sha256"],"physical_execution_sha256":physical["execution_sha256"],"selection":scheduled["selection"],"result":scheduled["result"],"reads":physical["reads"],"capability_events":physical["capability_events"],"final_regions":physical["final_regions"],"read_only":True};return {**unsigned,"execution_sha256":canonical_hash(unsigned)}
