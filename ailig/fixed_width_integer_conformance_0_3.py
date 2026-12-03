"""Hash-bound source/runtime conformance for every fixed-width AILIG 0.3 integer."""
from __future__ import annotations
import hashlib,json,subprocess,tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3,format_g_structured_0_3
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3,validate_g_structured_source_map_0_3
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
from ailig.structured_linked_executor_0_3 import semantic_runtime_width_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError,canonical_hash
ROOT=Path(__file__).resolve().parent
VECTORS_PATH=ROOT/"conformance"/"fixed_width_integers_0_3.json"
VECTOR_SCHEMA="ailig.fixed-width-integer-conformance/0.3"
EVALUATION_SCHEMA="ailig.fixed-width-integer-conformance-evaluation/0.3"
INTEGER_TYPES=["u8","u16","u32","u64","u128","i8","i16","i32","i64","i128"]
REQUIRED_LAYERS=["ailig-g","cir","descriptor","execution","formatter","source-map","python","rust"]
OPERATIONS={"add.checked","sub.checked","mul.checked","div.checked","eq","lt","le","gt","ge"}
INTEGER_BOUNDS={
    name:((0,2**int(name[1:])-1) if name.startswith("u") else (-(2**(int(name[1:])-1)),2**(int(name[1:])-1)-1))
    for name in INTEGER_TYPES
}

def _oracle(kind:str,operation:str,left:int,right:int)->tuple[str,int|bool|None,str|None]:
    if operation in {"eq","lt","le","gt","ge"}:
        expected={"eq":left==right,"lt":left<right,"le":left<=right,"gt":left>right,"ge":left>=right}[operation]
        return "succeeded",expected,None
    if operation=="div.checked" and right==0:return "failed",None,"division_by_zero"
    if operation=="add.checked":result=left+right
    elif operation=="sub.checked":result=left-right
    elif operation=="mul.checked":result=left*right
    else:
        quotient=abs(left)//abs(right);result=-quotient if kind.startswith("i") and (left<0)!=(right<0) else quotient
    minimum,maximum=INTEGER_BOUNDS[kind]
    return ("succeeded",result,None) if minimum<=result<=maximum else ("failed",None,"arithmetic_overflow")

def _self_hash(value:dict[str,Any],field:str)->str:
    payload=deepcopy(value);payload.pop(field,None);return canonical_hash(payload)

def _integer(value:Any,path:str)->int:
    if isinstance(value,bool):raise ValidationError(path,"boolean is not an integer vector")
    if isinstance(value,int):return value
    if isinstance(value,str):
        try:parsed=int(value,10)
        except ValueError as error:raise ValidationError(path,"invalid exact decimal integer") from error
        if str(parsed)!=value:raise ValidationError(path,"noncanonical exact decimal integer")
        return parsed
    raise ValidationError(path,"expected integer or exact decimal string")

def load_and_validate_fixed_width_integer_vectors_0_3(path:Path=VECTORS_PATH)->dict[str,Any]:
    value=json.loads(path.read_text(encoding="utf-8"))
    expected={"schema","required_layers","types","valid","invalid","aggregates","operations","vectors_sha256"}
    if not isinstance(value,dict) or set(value)!=expected:raise ValidationError("$","invalid fixed-width vector fields")
    if value["schema"]!=VECTOR_SCHEMA:raise ValidationError("$.schema","unexpected fixed-width vector schema")
    if value["required_layers"]!=REQUIRED_LAYERS:raise ValidationError("$.required_layers","required layers must be complete and ordered")
    if value["types"]!=INTEGER_TYPES:raise ValidationError("$.types","integer types must be complete and ordered")
    if value["vectors_sha256"]!=_self_hash(value,"vectors_sha256"):raise ValidationError("$.vectors_sha256","canonical hash mismatch")
    identifiers:set[str]=set();covered:set[str]=set()
    for group in ("valid","invalid"):
        cases=value[group]
        if not isinstance(cases,list) or not cases:raise ValidationError(f"$.{group}","expected non-empty vector array")
        if [case.get("id") for case in cases if isinstance(case,dict)]!=sorted(case.get("id") for case in cases if isinstance(case,dict)):
            raise ValidationError(f"$.{group}","boundary vectors must be ordered by id")
        for index,case in enumerate(cases):
            item_path=f"$.{group}[{index}]"
            if not isinstance(case,dict) or set(case)!={"id","type","value"}:raise ValidationError(item_path,"invalid vector fields")
            identifier=case["id"]
            if not isinstance(identifier,str) or not identifier or identifier in identifiers:raise ValidationError(f"{item_path}.id","vector id must be unique")
            identifiers.add(identifier)
            if case["type"] not in INTEGER_TYPES:raise ValidationError(f"{item_path}.type","unknown integer type")
            covered.add(case["type"])
            raw=case["value"];minimum,maximum=INTEGER_BOUNDS[case["type"]]
            if isinstance(raw,bool):
                if group!="invalid" or identifier!="bool-not-u8":raise ValidationError(f"{item_path}.value","boolean is only the explicit u8 negative vector")
            else:
                integer=_integer(raw,f"{item_path}.value")
                if group=="valid" and not minimum<=integer<=maximum:raise ValidationError(f"{item_path}.value","valid boundary is outside its domain")
                if group=="invalid" and minimum<=integer<=maximum:raise ValidationError(f"{item_path}.value","invalid boundary is inside its domain")
    if covered!=set(INTEGER_TYPES):raise ValidationError("$","boundary vectors must cover every integer type")
    for kind in INTEGER_TYPES:
        minimum,maximum=INTEGER_BOUNDS[kind]
        accepted={_integer(case["value"],f"$.valid.{case['id']}") for case in value["valid"] if case["type"]==kind}
        rejected={_integer(case["value"],f"$.invalid.{case['id']}") for case in value["invalid"] if case["type"]==kind and not isinstance(case["value"],bool)}
        if accepted!={minimum,maximum}:raise ValidationError("$.valid",f"{kind} must bind its exact minimum and maximum")
        if rejected!={minimum-1,maximum+1}:raise ValidationError("$.invalid",f"{kind} must bind exact underflow and overflow")
    aggregates=value["aggregates"]
    if not isinstance(aggregates,list) or not aggregates:raise ValidationError("$.aggregates","expected non-empty aggregate vector array")
    if [case.get("id") for case in aggregates if isinstance(case,dict)]!=sorted(case.get("id") for case in aggregates if isinstance(case,dict)):
        raise ValidationError("$.aggregates","aggregate vectors must be ordered by id")
    for index,case in enumerate(aggregates):
        item_path=f"$.aggregates[{index}]"
        if not isinstance(case,dict) or set(case)!={"id","type","value","valid","expected_width"}:raise ValidationError(item_path,"invalid aggregate vector fields")
        identifier=case["id"]
        if not isinstance(identifier,str) or not identifier or identifier in identifiers:raise ValidationError(f"{item_path}.id","vector id must be unique")
        identifiers.add(identifier)
        if not isinstance(case["type"],dict) or not isinstance(case["valid"],bool):raise ValidationError(item_path,"invalid aggregate descriptor or expectation")
        if not isinstance(case["expected_width"],int) or isinstance(case["expected_width"],bool) or case["expected_width"]<0:raise ValidationError(f"{item_path}.expected_width","expected non-negative semantic width")
        if semantic_runtime_width_0_3(case["type"])!=case["expected_width"]:raise ValidationError(f"{item_path}.expected_width","semantic runtime width differs from descriptor")
        try:validate_typed_runtime_value_0_3(case["value"],case["type"]);observed=True
        except ValidationError:observed=False
        if observed is not case["valid"]:raise ValidationError(item_path,"aggregate expectation differs from recursive validator")
    operation_types:set[str]=set();operation_kinds:set[str]=set()
    if not isinstance(value["operations"],list) or not value["operations"]:raise ValidationError("$.operations","expected non-empty operation array")
    if [case.get("id") for case in value["operations"] if isinstance(case,dict)]!=sorted(case.get("id") for case in value["operations"] if isinstance(case,dict)):
        raise ValidationError("$.operations","operation vectors must be ordered by id")
    for index,case in enumerate(value["operations"]):
        item_path=f"$.operations[{index}]";fields={"id","type","op","left","right","output","expected_status","expected","expected_failure"}
        if not isinstance(case,dict) or set(case)!=fields:raise ValidationError(item_path,"invalid operation vector fields")
        identifier=case["id"]
        if not isinstance(identifier,str) or not identifier or identifier in identifiers:raise ValidationError(f"{item_path}.id","vector id must be unique")
        identifiers.add(identifier);kind=case["type"];operation=case["op"]
        if kind not in INTEGER_TYPES:raise ValidationError(f"{item_path}.type","unknown integer type")
        if operation not in OPERATIONS:raise ValidationError(f"{item_path}.op","unknown fixed-width operation")
        expected_output="bool" if operation in {"eq","lt","le","gt","ge"} else kind
        if case["output"]!=expected_output:raise ValidationError(f"{item_path}.output","operation output type mismatch")
        left=_integer(case["left"],f"{item_path}.left");right=_integer(case["right"],f"{item_path}.right")
        minimum,maximum=INTEGER_BOUNDS[kind]
        if not minimum<=left<=maximum or not minimum<=right<=maximum:raise ValidationError(item_path,"operation operand is outside its declared domain")
        status,expected,failure=_oracle(kind,operation,left,right)
        declared=case["expected"] if isinstance(case["expected"],bool) or case["expected"] is None else _integer(case["expected"],f"{item_path}.expected")
        if (case["expected_status"],declared,case["expected_failure"])!=(status,expected,failure):
            raise ValidationError(item_path,"operation expectation differs from independent oracle")
        operation_types.add(kind);operation_kinds.add(operation)
    if operation_types!=set(INTEGER_TYPES):raise ValidationError("$.operations","operations must cover every integer type")
    if operation_kinds!=OPERATIONS:raise ValidationError("$.operations","operations must cover every normative operation")
    pairs={(case["type"],case["op"]) for case in value["operations"]}
    if pairs!={(kind,operation) for kind in INTEGER_TYPES for operation in OPERATIONS}:raise ValidationError("$.operations","operation-width matrix is incomplete")
    for kind in INTEGER_TYPES:
        cases=[case for case in value["operations"] if case["type"]==kind]
        failures={(case["op"],case["expected_failure"]) for case in cases if case["expected_status"]=="failed"}
        required={("add.checked","arithmetic_overflow"),("sub.checked","arithmetic_overflow"),("mul.checked","arithmetic_overflow"),("div.checked","division_by_zero")}
        if not required<=failures:raise ValidationError("$.operations",f"{kind} checked failure edges are incomplete")
        if kind.startswith("i"):
            if ("div.checked","arithmetic_overflow") not in failures:raise ValidationError("$.operations",f"{kind} MIN/-1 edge is missing")
            if not any(case["op"]=="div.checked" and _integer(case["left"],"$.left")<0 and case["expected_status"]=="succeeded" and _integer(case["expected"],"$.expected")==-3 for case in cases):
                raise ValidationError("$.operations",f"{kind} truncation-toward-zero edge is missing")
    return value

def _literal(value:Any)->str:
    if isinstance(value,bool):return "true" if value else "false"
    return str(_integer(value,"$.value"))

def _function(case:dict[str,Any],operation:bool)->str:
    if not operation:
        return f"""export fn {case['id']}() -> {case['type']}
  block entry()
    let value:{case['type']} = {_literal(case['value'])}
    return value
end
"""
    return f"""export fn {case['id']}() -> {case['output']}
  block entry()
    let left:{case['type']} = {_literal(case['left'])}
    let right:{case['type']} = {_literal(case['right'])}
    let value:{case['output']} = {case['type']}.{case['op']} left right
    return value
end
"""

def _valid_source(vectors:dict[str,Any])->str:
    functions=[(case["id"],_function(case,False)) for case in vectors["valid"]]
    functions.extend((case["id"],_function(case,True)) for case in vectors["operations"])
    return "ailig 0.3\nmodule conformance.fixed-width-integers\nprofile pure\n"+"".join(source for _,source in sorted(functions))

def _invalid_source(case:dict[str,Any])->str:
    return f"""ailig 0.3
module conformance.fixed-width-invalid
profile pure
export fn {case['id']}() -> {case['type']}
  block entry()
    let value:{case['type']} = {_literal(case['value'])}
    return value
end
"""

def _run_json(command:list[str])->tuple[int,Any]:
    process=subprocess.run(command,capture_output=True,text=True,encoding="utf-8")
    try:output=json.loads(process.stdout) if process.stdout.strip() else None
    except json.JSONDecodeError:output=None
    return process.returncode,output

def _transaction_from_precompiled(source:str,source_name:str,entrypoint:str,limits:Any,interface:Any,bodies:Any,linked:Any,source_map:Any)->dict[str,Any]:
    arguments=[]
    base={"schema":"ailig.g-structured-transaction/0.3","source_name":source_name,"source_sha256":hashlib.sha256(source.encode("utf-8")).hexdigest(),"entrypoint":entrypoint,"arguments":arguments,"limits":limits,"read_only":True}
    compilation={"status":"succeeded","interface":interface,"bodies":bodies,"linked":linked,"source_map":source_map}
    execution=execute_structured_linked_module_outcome_0_3(linked,entrypoint,arguments,limits)
    unsigned={**base,"status":execution["status"],"compilation":compilation,"execution":execution}
    return {**unsigned,"transaction_sha256":canonical_hash(unsigned)}

def evaluate_fixed_width_integer_rust_slice_0_3(rust_binary:Path,kind:str,path:Path=VECTORS_PATH)->dict[str,Any]:
    if kind not in INTEGER_TYPES:raise ValidationError("$.kind","unknown fixed-width integer type")
    if not rust_binary.exists():raise ValidationError("$.rust_binary",f"Rust binary is not built: {rust_binary}")
    vectors=load_and_validate_fixed_width_integer_vectors_0_3(path);source=_valid_source(vectors);blockers:list[str]=[]
    interface,bodies,linked=compile_g_structured_0_3(source);formatted=format_g_structured_0_3(source)
    source_name="conformance/fixed_width_integers_0_3.ailig"
    source_map=build_g_structured_source_map_0_3(source,source_name);validate_g_structured_source_map_0_3(source_map,source)
    limits=build_structured_linked_execution_limits_0_3(8,400,400,2048,2048)
    cases=[case for case in [*vectors["valid"],*vectors["operations"]] if case["type"]==kind]
    python_transactions={
        case["id"]:_transaction_from_precompiled(source,source_name,case["id"],limits,interface,bodies,linked,source_map)
        for case in cases
    }
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory);source_path=root/"fixed-width.ailig";source_path.write_bytes(source.encode("utf-8"))
        code,compiled=_run_json([str(rust_binary),"compile-g-structured-0.3",str(source_path)])
        if code!=0 or compiled!={"interface":interface,"bodies":bodies,"linked":linked}:blockers.append("rust-compile-parity")
        process=subprocess.run([str(rust_binary),"format-g-structured-0.3",str(source_path)],capture_output=True,text=True,encoding="utf-8")
        if process.returncode!=0 or process.stdout!=formatted:blockers.append("rust-formatter-parity")
        code,mapped=_run_json([str(rust_binary),"map-g-structured-0.3",str(source_path),source_name])
        if code!=0 or mapped!=source_map:blockers.append("rust-source-map-parity")
        args_path=root/"arguments.json";args_path.write_text("[]",encoding="utf-8")
        limits_path=root/"limits.json";limits_path.write_text(json.dumps(limits),encoding="utf-8")
        entrypoints_path=root/"entrypoints.json";entrypoints_path.write_text(json.dumps([case["id"] for case in cases]),encoding="utf-8")
        code,transactions=_run_json([str(rust_binary),"run-g-structured-transactions-0.3",str(source_path),source_name,str(entrypoints_path),str(args_path),str(limits_path)])
        if code!=0 or not isinstance(transactions,list) or len(transactions)!=len(cases):
            blockers.append("rust-transaction-batch")
        else:
            for case,transaction in zip(cases,transactions):
                if transaction!=python_transactions[case["id"]]:blockers.append(f"rust-transaction-parity:{case['id']}")
        invalid=[case for case in vectors["invalid"] if case["type"]==kind]
        for case in invalid:
            invalid_path=root/f"{case['id']}.ailig";invalid_path.write_text(_invalid_source(case),encoding="utf-8")
            code,_=_run_json([str(rust_binary),"compile-g-structured-0.3",str(invalid_path)])
            if code==0:blockers.append(f"rust-invalid:{case['id']}")
    unsigned={"schema":"ailig.fixed-width-integer-rust-slice/0.3","type":kind,"vectors_sha256":vectors["vectors_sha256"],"source_sha256":hashlib.sha256(source.encode("utf-8")).hexdigest(),"projection_sha256":canonical_hash({"interface":interface,"bodies":bodies,"linked":linked}),"source_map_sha256":canonical_hash(source_map),"case_ids":[case["id"] for case in cases],"invalid_ids":[case["id"] for case in invalid],"decision":"ready" if not blockers else "blocked","blockers":blockers,"rust_parity":not blockers}
    return {**unsigned,"evaluation_sha256":canonical_hash(unsigned)}

def evaluate_fixed_width_integer_conformance_0_3(rust_binary:Path|None=None,path:Path=VECTORS_PATH)->dict[str,Any]:
    vectors=load_and_validate_fixed_width_integer_vectors_0_3(path);source=_valid_source(vectors);blockers:list[str]=[]
    interface,bodies,linked=compile_g_structured_0_3(source);formatted=format_g_structured_0_3(source)
    if format_g_structured_0_3(formatted)!=formatted:blockers.append("python-formatter-not-idempotent")
    source_name="conformance/fixed_width_integers_0_3.ailig"
    source_map=build_g_structured_source_map_0_3(source,source_name);validate_g_structured_source_map_0_3(source_map,source)
    limits=build_structured_linked_execution_limits_0_3(8,400,400,2048,2048)
    results=[];python_transactions={}
    reference_case=vectors["valid"][0]
    reference_transaction=run_g_structured_transaction_0_3(source,source_name,reference_case["id"],[],limits)
    precompiled_reference=_transaction_from_precompiled(source,source_name,reference_case["id"],limits,interface,bodies,linked,source_map)
    if reference_transaction!=precompiled_reference:blockers.append("python-precompiled-transaction-parity")
    for case in vectors["valid"]:
        transaction=_transaction_from_precompiled(source,source_name,case["id"],limits,interface,bodies,linked,source_map)
        passed=transaction["status"]=="succeeded" and transaction["execution"]["receipt"]["result"]["value"]==_integer(case["value"],f"$.valid.{case['id']}")
        if not passed:blockers.append(f"python-valid:{case['id']}")
        python_transactions[case["id"]]=transaction;results.append({"id":case["id"],"group":"valid","passed":passed})
    for case in vectors["operations"]:
        transaction=_transaction_from_precompiled(source,source_name,case["id"],limits,interface,bodies,linked,source_map);passed=transaction["status"]==case["expected_status"]
        if passed and case["expected_status"]=="succeeded":
            expected=case["expected"] if isinstance(case["expected"],bool) else _integer(case["expected"],f"$.operations.{case['id']}")
            passed=transaction["execution"]["receipt"]["result"]["value"]==expected
        elif passed:
            passed=transaction["execution"]["failure"]["code"]==case["expected_failure"]
        if not passed:blockers.append(f"python-operation:{case['id']}")
        python_transactions[case["id"]]=transaction;results.append({"id":case["id"],"group":"operation","passed":passed})
    for case in vectors["invalid"]:
        try:compile_g_structured_0_3(_invalid_source(case));passed=False
        except (BoundedSyntaxError,ValidationError,ValueError):passed=True
        if not passed:blockers.append(f"python-invalid:{case['id']}")
        results.append({"id":case["id"],"group":"invalid","passed":passed})
    for case in vectors["aggregates"]:
        try:validate_typed_runtime_value_0_3(case["value"],case["type"]);passed=True
        except ValidationError:passed=False
        passed=passed is case["valid"] and semantic_runtime_width_0_3(case["type"])==case["expected_width"]
        if not passed:blockers.append(f"python-aggregate:{case['id']}")
        results.append({"id":case["id"],"group":"aggregate","passed":passed})
    rust_parity=False
    if rust_binary is None or not rust_binary.exists():blockers.append("rust-binary-unavailable")
    else:
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source_path=root/"fixed-width.ailig";source_path.write_bytes(source.encode("utf-8"))
            code,compiled=_run_json([str(rust_binary),"compile-g-structured-0.3",str(source_path)])
            if code!=0 or compiled!={"interface":interface,"bodies":bodies,"linked":linked}:blockers.append("rust-compile-parity")
            process=subprocess.run([str(rust_binary),"format-g-structured-0.3",str(source_path)],capture_output=True,text=True,encoding="utf-8")
            if process.returncode!=0 or process.stdout!=formatted:blockers.append("rust-formatter-parity")
            code,mapped=_run_json([str(rust_binary),"map-g-structured-0.3",str(source_path),source_name])
            if code!=0 or mapped!=source_map:blockers.append("rust-source-map-parity")
            args_path=root/"arguments.json";args_path.write_text("[]",encoding="utf-8")
            limits_path=root/"limits.json";limits_path.write_text(json.dumps(limits),encoding="utf-8")
            cases=[*vectors["valid"],*vectors["operations"]]
            entrypoints_path=root/"entrypoints.json";entrypoints_path.write_text(json.dumps([case["id"] for case in cases]),encoding="utf-8")
            code,transactions=_run_json([str(rust_binary),"run-g-structured-transactions-0.3",str(source_path),source_name,str(entrypoints_path),str(args_path),str(limits_path)])
            if code!=0 or not isinstance(transactions,list) or len(transactions)!=len(cases):
                blockers.append("rust-transaction-batch")
            else:
                for case,transaction in zip(cases,transactions):
                    if transaction!=python_transactions[case["id"]]:blockers.append(f"rust-transaction-parity:{case['id']}")
            for case in vectors["invalid"]:
                invalid_path=root/f"{case['id']}.ailig";invalid_path.write_text(_invalid_source(case),encoding="utf-8")
                code,_=_run_json([str(rust_binary),"compile-g-structured-0.3",str(invalid_path)])
                if code==0:blockers.append(f"rust-invalid:{case['id']}")
            rust_parity=not any(item.startswith("rust-") for item in blockers)
    unsigned={"schema":EVALUATION_SCHEMA,"vectors_sha256":vectors["vectors_sha256"],"decision":"ready" if not blockers else "blocked","blockers":blockers,"source_sha256":hashlib.sha256(source.encode("utf-8")).hexdigest(),"projection_sha256":canonical_hash({"interface":interface,"bodies":bodies,"linked":linked}),"source_map_sha256":canonical_hash(source_map),"rust_parity":rust_parity,"results":results}
    return {**unsigned,"evaluation_sha256":canonical_hash(unsigned)}
