"""Path-sensitive temporal memory schedule over structured CIR traces 0.4."""
from __future__ import annotations
from typing import Any
from ailig.memory_model_0_3 import validate_memory_model_0_3
from ailig.memory_program_0_3 import build_memory_program_0_3,execute_memory_program_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.validator import ValidationError,canonical_hash
def _fail(path,message):raise ValidationError(path,message)
def validate_structured_memory_schedule_0_4(value:Any)->dict[str,Any]:
 expected={"schema","module","memory","placements","read_only","schedule_sha256"}
 if not isinstance(value,dict) or set(value)!=expected:_fail("$","structured memory schedule members differ")
 if value["schema"]!="ailig.structured-memory-schedule/0.4" or value["read_only"] is not True or not isinstance(value["placements"],list) or not value["placements"]:_fail("$.schema","unsupported structured memory schedule")
 module=validate_structured_linked_module_0_3(value["module"]);memory=validate_memory_model_0_3(value["memory"])
 from ailig.indirect_call_0_4 import contains as contains_tables
 if contains_tables(module):raise ValidationError("$.module","indirect tables have no temporal memory lowering")
 from ailig.recursive_graph_0_4 import contains
 if contains(module["interface"]["types"]):raise ValidationError("$.module","recursive graphs have no temporal memory lowering")
 if module["interface"]["profile"]!=memory["profile"]:_fail("$.memory.profile","module and memory profiles differ")
 bodies={body["function"]:{block["name"]:block for block in body["blocks"]} for body in module["bodies"]};operation_ids=[];keys=[]
 for index,placement in enumerate(value["placements"]):
  path=f"$.placements[{index}]";members={"operation","function","block","event","anchor","occurrence","order"}
  if not isinstance(placement,dict) or set(placement)!=members:_fail(path,"schedule placement members differ")
  function=placement["function"];block=placement["block"];event=placement["event"];anchor=placement["anchor"];occurrence=placement["occurrence"];order=placement["order"]
  if function not in bodies or block not in bodies[function]:_fail(path,"schedule anchor is absent")
  if event not in {"before-operation","after-operation","before-terminator","after-terminator"}:_fail(f"{path}.event","unsupported schedule event")
  if event.endswith("operation"):
   if not isinstance(anchor,str) or anchor not in {item["id"] for item in bodies[function][block]["operations"]}:_fail(f"{path}.anchor","operation anchor is absent")
  elif anchor!=bodies[function][block]["terminator"]["kind"]:_fail(f"{path}.anchor","terminator anchor differs")
  if isinstance(occurrence,bool) or not isinstance(occurrence,int) or not 0<=occurrence<=0xffffffff or isinstance(order,bool) or not isinstance(order,int) or not 0<=order<=0xffffffff:_fail(path,"occurrence and order must be u32")
  operation=placement["operation"]
  if not isinstance(operation,dict) or not isinstance(operation.get("id"),str):_fail(f"{path}.operation","invalid temporal operation")
  operation_ids.append(operation["id"]);keys.append((function,block,event,anchor,occurrence,order))
 if len(operation_ids)!=len(set(operation_ids)):_fail("$.placements","temporal operation identities must be unique")
 if keys!=sorted(keys) or len(keys)!=len(set(keys)):_fail("$.placements","placements must be unique and canonically sorted")
 unsigned={key:member for key,member in value.items() if key!="schedule_sha256"}
 if value["schedule_sha256"]!=canonical_hash(unsigned):_fail("$.schedule_sha256","structured memory schedule identity mismatch")
 return value
def build_structured_memory_schedule_0_4(module:dict[str,Any],memory:dict[str,Any],placements:list[dict[str,Any]])->dict[str,Any]:
 unsigned={"schema":"ailig.structured-memory-schedule/0.4","module":module,"memory":memory,"placements":placements,"read_only":True};return validate_structured_memory_schedule_0_4({**unsigned,"schedule_sha256":canonical_hash(unsigned)})
def select_structured_memory_operations_0_4(schedule:Any,trace:list[dict[str,Any]])->tuple[list[dict[str,Any]],list[dict[str,Any]]]:
 schedule=validate_structured_memory_schedule_0_4(schedule);by_event={}
 for placement in schedule["placements"]:by_event.setdefault((placement["function"],placement["block"],placement["event"],placement["anchor"],placement["occurrence"]),[]).append(placement)
 seen={};selected=[];selection=[]
 for trace_index,item in enumerate(trace):
  anchor=item.get("operation",item.get("terminator"));base=(item["function"],item["block"],anchor);occurrence=seen.get(base,0);seen[base]=occurrence+1;kind="operation" if "operation" in item else "terminator"
  for phase in (f"before-{kind}",f"after-{kind}"):
   for placement in sorted(by_event.get((item["function"],item["block"],phase,anchor,occurrence),[]),key=lambda value:value["order"]):selected.append(placement["operation"]);selection.append({"operation_id":placement["operation"]["id"],"trace_index":trace_index,"event":phase})
 return selected,selection
def execute_structured_memory_schedule_0_4(schedule:Any,entrypoint:str,arguments:list[dict[str,Any]],limits:Any)->dict[str,Any]:
 schedule=validate_structured_memory_schedule_0_4(schedule);limits=validate_structured_linked_execution_limits_0_3(limits);structured=execute_structured_linked_module_0_3(schedule["module"],entrypoint,arguments,limits);selected,selection=select_structured_memory_operations_0_4(schedule,structured["trace"])
 if not selected:_fail("$.placements","executed path selected no temporal operations")
 memory=execute_memory_program_0_3(build_memory_program_0_3(schedule["memory"],selected));unsigned={"schema":"ailig.structured-memory-schedule-receipt/0.4","schedule_sha256":schedule["schedule_sha256"],"structured_execution_sha256":structured["execution_sha256"],"memory_execution_sha256":memory["execution_sha256"],"selection":selection,"result":structured["result"],"memory":memory,"read_only":True};return {**unsigned,"execution_sha256":canonical_hash(unsigned)}
