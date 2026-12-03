"""Fuel-bounded conditional loops with explicit completion outcome 0.4."""
from __future__ import annotations
from copy import deepcopy
from typing import Any
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.validator import ValidationError,canonical_hash
def _fail(path,message):raise ValidationError(path,message)
def _signature_result(module,name):
 declarations={item["name"]:item for item in module["interface"]["functions"]};descriptors={item["type_sha256"]:item["type"] for item in module["interface"]["types"]};result=descriptors[declarations[name]["type_sha256"]]["result"];return next(identity for identity,descriptor in descriptors.items() if descriptor==result)
def _parameters(module,name):
 body=next(body for body in module["bodies"] if body["function"]==name);return next(block for block in body["blocks"] if block["name"]==body["entry_block"])["parameters"]
def validate_structured_conditional_loop_plan_0_4(value:Any)->dict[str,Any]:
 members={"schema","module","predicate","step","arguments","state_index","max_iterations","limits","read_only","plan_sha256"}
 if not isinstance(value,dict) or set(value)!=members:_fail("$","conditional loop plan members differ")
 if value["schema"]!="ailig.structured-conditional-loop-plan/0.4" or value["read_only"] is not True:_fail("$.schema","unsupported conditional loop plan")
 module=validate_structured_linked_module_0_3(value["module"]);validate_structured_linked_execution_limits_0_3(value["limits"])
 if value["predicate"] not in module["entrypoints"] or value["step"] not in module["entrypoints"]:_fail("$.predicate","predicate and step must be exported entrypoints")
 if not isinstance(value["arguments"],list) or not value["arguments"]:_fail("$.arguments","must be a non-empty array")
 for member in ("state_index","max_iterations"):
  if isinstance(value[member],bool) or not isinstance(value[member],int) or not 0<=value[member]<=0xffffffff:_fail(f"$.{member}","must be a u32")
 if value["state_index"]>=len(value["arguments"]):_fail("$.state_index","state argument is absent")
 if not 1<=value["max_iterations"]<=65536:_fail("$.max_iterations","conditional loop fuel is invalid")
 step_parameters=_parameters(module,value["step"]);predicate_parameters=_parameters(module,value["predicate"])
 if len(step_parameters)!=len(value["arguments"]) or predicate_parameters!=step_parameters:_fail("$.arguments","predicate and step parameter contracts differ")
 state_type=step_parameters[value["state_index"]]["type_sha256"]
 if value["arguments"][value["state_index"]].get("type_sha256")!=state_type or _signature_result(module,value["step"])!=state_type:_fail("$.step","step must preserve state type")
 boolean=next(item["type_sha256"] for item in module["interface"]["types"] if item["type"]=={"kind":"primitive","name":"bool"})
 if _signature_result(module,value["predicate"])!=boolean:_fail("$.predicate","predicate must return bool")
 unsigned={key:member for key,member in value.items() if key!="plan_sha256"}
 if value["plan_sha256"]!=canonical_hash(unsigned):_fail("$.plan_sha256","conditional loop plan identity mismatch")
 return value
def build_structured_conditional_loop_plan_0_4(module,predicate,step,arguments,state_index,max_iterations,limits):
 unsigned={"schema":"ailig.structured-conditional-loop-plan/0.4","module":module,"predicate":predicate,"step":step,"arguments":arguments,"state_index":state_index,"max_iterations":max_iterations,"limits":limits,"read_only":True};return validate_structured_conditional_loop_plan_0_4({**unsigned,"plan_sha256":canonical_hash(unsigned)})
def execute_structured_conditional_loop_plan_0_4(value):
 plan=validate_structured_conditional_loop_plan_0_4(value);arguments=deepcopy(plan["arguments"]);checks=[];consumed=0;status="fuel-exhausted"
 for iteration in range(plan["max_iterations"]+1):
  predicate=execute_structured_linked_module_0_3(plan["module"],plan["predicate"],arguments,plan["limits"]);condition=predicate["result"]["value"]
  check={"iteration":iteration,"input_sha256":canonical_hash(arguments),"predicate_execution_sha256":predicate["execution_sha256"],"condition":condition,"step_execution_sha256":None,"result":None}
  if not condition:status="completed";checks.append(check);break
  if iteration==plan["max_iterations"]:checks.append(check);break
  step=execute_structured_linked_module_0_3(plan["module"],plan["step"],arguments,plan["limits"]);arguments[plan["state_index"]]=deepcopy(step["result"]);check["step_execution_sha256"]=step["execution_sha256"];check["result"]=step["result"];checks.append(check);consumed+=1
 unsigned={"schema":"ailig.structured-conditional-loop-outcome/0.4","plan_sha256":plan["plan_sha256"],"status":status,"fuel_consumed":consumed,"fuel_remaining":plan["max_iterations"]-consumed,"checks":checks,"final_arguments":arguments,"final_result":arguments[plan["state_index"]],"read_only":True};return {**unsigned,"execution_sha256":canonical_hash(unsigned)}
