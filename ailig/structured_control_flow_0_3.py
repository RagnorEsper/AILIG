"""Executable bootstrap contract for AILIG structured control flow 0.3."""
from __future__ import annotations

from typing import Any
from ailig import indirect_call_0_4 as indirect
from ailig import recursive_graph_0_4 as graph_ext
from ailig import float_bounded_0_4 as float_ext
from ailig import systems_integer_0_4 as int_ext
from ailig.float_bounded_0_4 import OPERATIONS as FLOAT_OPERATIONS, CONSTANTS as FLOAT_CONSTANTS

from ailig.char_semantics_0_3 import char_from_u32_0_3, char_to_u32_0_3, compare_char_0_3
from ailig.validator import (
    ValidationError,
    canonical_hash,
    validate_typed_module_interface,
    validate_typed_module_interface_0_3,
)
from ailig.typed_function_body_0_3 import (
    INTEGER_ARITHMETIC_OPCODES,
    INTEGER_COMPARISON_OPCODES,
    CHAR_COMPARISON_OPCODES,
    INTEGER_CONSTANT_OPCODES,
    OPCODES as BOUNDED_OPERATIONS_0_3,
    _literal as validate_bounded_literal,
)

STRUCTURED_OPERATIONS_0_3 = frozenset(
    {
        "const.int",
        "const.bool",
        "arith.add",
        "array.get",
        "array.make",
        "arith.sub",
        "arith.mul",
        "cmp.eq",
        "cmp.lt",
        "value.select",
        "call.pure",
        "call.table",
        "char.from-u32",
        "option.is-some",
        "option.none",
        "option.some",
        "option.some-value",
        "result.error",
        "result.error-value",
        "result.is-ok",
        "result.ok",
        "result.ok-value",
        "record.get",
        "record.make",
        "tuple.get",
        "tuple.make",
        "variant.case-value",
        "variant.is-case",
        "variant.make",
    } | graph_ext.OPERATIONS | (BOUNDED_OPERATIONS_0_3 - {"result.return"})
)


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _identifier(value: Any, path: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 96
        or not value[0].islower()
        or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789._-" for character in value)
    ):
        _fail(path, "invalid identifier")
    return value


def validate_structured_function_body_0_3(value: Any) -> dict[str, Any]:
    return _validate_structured_body(value)


def _validate_structured_body(value: Any, *, memory=False) -> dict[str, Any]:
    if memory:
        from ailig import memory_operations_0_4 as memory_ops
        from ailig.memory_values_0_4 import validate as validate_memory_value
    else:memory_ops=None
    if not isinstance(value, dict):
        _fail("$", "must be an object")
    expected = {
        "schema", "interface", "function", "entry_block", "blocks",
        "read_only", "body_sha256",
    }
    if set(value) != expected:
        _fail("$", "structured body members differ from contract")
    schema="ailig.structured-memory-function-body/0.4" if memory else "ailig.structured-function-body/0.3"
    if value["schema"] != schema or value["read_only"] is not True:
        _fail("$.schema", "unsupported structured function body")
    interface = (validate_typed_module_interface_0_3(value["interface"]) if isinstance(value.get("interface"), dict) and value["interface"].get("schema") == "ailig.typed-module-interface/0.3" else validate_typed_module_interface(value["interface"]))
    if memory and interface['schema']!='ailig.typed-module-interface/0.3':_fail('$.interface','memory body requires interface 0.3')
    function_name = _identifier(value["function"], "$.function")
    declaration = next(
        (item for item in interface["functions"] if item["name"] == function_name),
        None,
    )
    if declaration is None:
        _fail("$.function", "function is not declared")
    descriptors = {item["type_sha256"]: item["type"] for item in interface["types"]}
    signature = descriptors[declaration["type_sha256"]]
    if memory and (signature['abi']!='ailig' or any(effect not in ('memory','memory.unsafe','synchronization') for effect in signature['effects'])):
        _fail('$.function','memory function has unsupported effects or ABI')
    if memory and 'memory.unsafe' in signature['effects'] and interface['profile'] not in ('systems','freestanding'):
        _fail('$.function','unsafe memory effect is unavailable in this profile')
    if memory and 'synchronization' in signature['effects'] and interface['profile'] not in ('systems','freestanding'):
        _fail('$.function','synchronization effect is unavailable in this profile')
    def identity_of(node: dict[str, Any]) -> str:
        return next(identity for identity, candidate in descriptors.items() if candidate == node)
    parameter_types = [identity_of(node) for node in signature["parameters"]]
    result_type = identity_of(signature["result"])

    def primitive(identity: str) -> str | None:
        node = descriptors.get(identity, {})
        return node.get("name") if node.get("kind") == "primitive" else None

    def validate_operations(
        raw_operations: Any,
        path: str,
        available: dict[str, str],
    ) -> dict[str, str]:
        if not isinstance(raw_operations, list):
            _fail(path, "must be an array")
        operation_ids: set[str] = set()
        for index, operation in enumerate(raw_operations):
            operation_path = f"{path}[{index}]"
            operation_members = {"id", "op", "inputs", "outputs", "effects"}
            if memory and isinstance(operation,dict) and isinstance(operation.get('op'),str) and operation['op'] in memory_ops.OPERATIONS:
                operation_members |= memory_ops.EXTRA.get(operation['op'],set())
            selector_operations = {
                "array.get", "record.get", "tuple.get", "variant.case-value", "variant.is-case", "variant.make",
            }
            if isinstance(operation, dict) and operation.get("op") == "call.pure":
                operation_members.add("callee")
            if isinstance(operation, dict) and operation.get("op") == "call.table":
                operation_members.add("callees")
            if isinstance(operation, dict) and operation.get("op") in selector_operations:
                operation_members.add("selector")
            if (
                not isinstance(operation, dict)
                or set(operation) != operation_members
            ):
                _fail(operation_path, "operation members differ from contract")
            operation_id = _identifier(
                operation["id"], f"{operation_path}.id"
            )
            if operation_id in operation_ids:
                _fail(f"{operation_path}.id", "duplicate operation")
            operation_ids.add(operation_id)
            opcode = operation["op"]
            if not isinstance(opcode,str) or opcode not in STRUCTURED_OPERATIONS_0_3 and (not memory or opcode not in memory_ops.OPERATIONS):
                _fail(f"{operation_path}.op", "opcode unavailable in blocks 0.3")
            if operation["effects"] != [] and (not memory or opcode not in memory_ops.OPERATIONS):
                _fail(f"{operation_path}.effects", "block core is effect-free")

            def ports(raw: Any, member: str, inputs: bool) -> list[dict[str, Any]]:
                if not isinstance(raw, list):
                    _fail(f"{operation_path}.{member}", "must be an array")
                result = []
                names = []
                for port_index, port in enumerate(raw):
                    port_path = f"{operation_path}.{member}[{port_index}]"
                    expected = {"name", "type_sha256"}
                    if inputs:
                        expected |= {"source"} if isinstance(port, dict) and "source" in port else {"literal"}
                    if not isinstance(port, dict) or set(port) != expected:
                        _fail(port_path, "invalid operation port")
                    names.append(_identifier(port["name"], f"{port_path}.name"))
                    identity = port["type_sha256"]
                    if not isinstance(identity,str) or identity not in descriptors:
                        _fail(f"{port_path}.type_sha256", "undeclared type")
                    if inputs and "source" in port and (not isinstance(port['source'],str) or available.get(port["source"]) != identity):
                        _fail(f"{port_path}.source", "unknown or mistyped source")
                    if memory and inputs and 'literal' in port:
                        validate_memory_value(descriptors[identity],port['literal'],literal=True,allow_null=opcode=='const.value')
                    result.append(port)
                if names != sorted(set(names)):
                    _fail(f"{operation_path}.{member}", "port names must be unique and sorted")
                return result

            inputs = ports(operation["inputs"], "inputs", True)
            outputs = ports(operation["outputs"], "outputs", False)
            input_names = [port["name"] for port in inputs]
            output_names = [port["name"] for port in outputs]
            input_types = [port["type_sha256"] for port in inputs]
            output_types = [port["type_sha256"] for port in outputs]
            if memory and opcode in memory_ops.OPERATIONS:
                valid=memory_ops.signature(operation,interface,descriptors,function_name)
            elif opcode in graph_ext.OPERATIONS:
                valid = graph_ext.signature(opcode, input_names, [descriptors[t] for t in input_types], output_names, [descriptors[t] for t in output_types])
            elif opcode == "const.int":
                valid = (
                    input_names == ["literal"] and output_names == ["value"]
                    and input_types == output_types
                    and primitive(input_types[0]) in {"i32", "i64"}
                    and isinstance(inputs[0].get("literal"), int)
                    and not isinstance(inputs[0].get("literal"), bool)
                )
            elif opcode == "const.bool":
                valid = (
                    input_names == ["literal"] and output_names == ["value"]
                    and input_types == output_types
                    and primitive(input_types[0]) == "bool"
                    and isinstance(inputs[0].get("literal"), bool)
                )
            elif opcode.startswith("arith."):
                valid = (
                    input_names == ["left", "right"] and output_names == ["value"]
                    and len(set(input_types + output_types)) == 1
                    and primitive(input_types[0]) in {"i32", "i64"}
                )
            elif opcode.startswith("cmp."):
                valid = (
                    input_names == ["left", "right"] and output_names == ["value"]
                    and input_types[0] == input_types[1]
                    and primitive(input_types[0]) in {"i32", "i64"}
                    and primitive(output_types[0]) == "bool"
                )
            elif opcode == "value.select":
                valid = (
                    input_names == ["condition", "if_false", "if_true"]
                    and output_names == ["value"]
                    and primitive(input_types[0]) == "bool"
                    and input_types[1] == input_types[2] == output_types[0]
                )
            elif opcode in {"const.bytes", "const.string", "const.char"} | INTEGER_CONSTANT_OPCODES | FLOAT_CONSTANTS:
                kind = opcode.split(".")[1]; node = descriptors[input_types[0]] if input_types else {}
                valid = input_names == ["literal"] and output_names == ["value"] and input_types == output_types and (node.get("kind") == kind or node == {"kind":"primitive","name":kind})
                if valid:
                    validate_bounded_literal(inputs[0].get("literal"), node, operation_path)
            elif opcode in int_ext.OPERATIONS:
                int_ext.signature(opcode,input_names,[descriptors[i] for i in input_types],output_names,[descriptors[i] for i in output_types],operation_path)
                valid=True
            elif opcode in FLOAT_OPERATIONS:
                float_ext.signature(opcode,input_names,[descriptors[i] for i in input_types],output_names,[descriptors[i] for i in output_types],operation_path)
                valid=True
            elif opcode in {"bytes.length", "string.byte-length"}:
                kind=opcode.split(".")[0]
                valid=input_names==["value"] and output_names==["value"] and descriptors[input_types[0]].get("kind")==kind and descriptors[output_types[0]]=={"kind":"primitive","name":"u64"}
            elif opcode in {"bytes.eq","string.eq"}:
                kind=opcode.split(".")[0]
                valid=input_names==["left","right"] and output_names==["value"] and all(descriptors[item].get("kind")==kind for item in input_types) and descriptors[output_types[0]]=={"kind":"primitive","name":"bool"}
            elif opcode in {"bytes.concat","string.concat"}:
                kind=opcode.split(".")[0]; nodes=[descriptors[item] for item in input_types+output_types]
                capacity=lambda node: node.get("max_bytes",node.get("max_utf8_bytes",-1))
                valid=input_names==["left","right"] and output_names==["value"] and all(node.get("kind")==kind for node in nodes) and capacity(nodes[2])>=capacity(nodes[0])+capacity(nodes[1])
            elif opcode in CHAR_COMPARISON_OPCODES:
                character = {"kind": "primitive", "name": "char"}
                boolean = {"kind": "primitive", "name": "bool"}
                valid = (
                    input_names == ["left", "right"]
                    and output_names == ["value"]
                    and [descriptors[item] for item in input_types] == [character, character]
                    and [descriptors[item] for item in output_types] == [boolean]
                )
            elif opcode == "char.to-u32":
                valid = (
                    input_names == ["value"] and output_names == ["value"]
                    and descriptors[input_types[0]] == {"kind":"primitive","name":"char"}
                    and descriptors[output_types[0]] == {"kind":"primitive","name":"u32"}
                )
            elif opcode == "char.from-u32":
                option_node = descriptors[output_types[0]] if len(output_types) == 1 else {}
                valid = (
                    input_names == ["value"] and output_names == ["value"]
                    and descriptors[input_types[0]] == {"kind":"primitive","name":"u32"}
                    and option_node.get("kind") == "option"
                    and option_node.get("value") == {"kind":"primitive","name":"char"}
                )
            elif opcode in INTEGER_ARITHMETIC_OPCODES | INTEGER_COMPARISON_OPCODES:
                name = opcode.split(".", 1)[0]
                integer = {"kind": "primitive", "name": name}
                boolean = {"kind": "primitive", "name": "bool"}
                valid = (
                    input_names == ["left", "right"]
                    and output_names == ["value"]
                    and [descriptors[item] for item in input_types] == [integer, integer]
                    and [descriptors[item] for item in output_types]
                    == ([boolean] if opcode in INTEGER_COMPARISON_OPCODES else [integer])
                )
            elif opcode == "bool.not":
                boolean={"kind":"primitive","name":"bool"};valid=input_names==["value"] and output_names==["value"] and [descriptors[item] for item in input_types+output_types]==[boolean,boolean]
            elif opcode in {"bool.and","bool.or"}:
                boolean={"kind":"primitive","name":"bool"};valid=input_names==["left","right"] and output_names==["value"] and all(descriptors[item]==boolean for item in input_types+output_types)
            elif opcode == "array.make":
                array_node = descriptors[output_types[0]] if len(output_types) == 1 else {}
                length = array_node.get("length")
                element = array_node.get("element")
                valid = (
                    array_node.get("kind") == "array"
                    and isinstance(length, int) and not isinstance(length, bool)
                    and length == len(input_names)
                    and input_names == [f"item{item:04d}" for item in range(length)]
                    and output_names == ["value"]
                    and all(descriptors[identity] == element for identity in input_types)
                )
            elif opcode == "array.get":
                selector = operation.get("selector")
                array_node = descriptors[input_types[0]] if len(input_types) == 1 else {}
                valid = (
                    array_node.get("kind") == "array"
                    and isinstance(selector, int) and not isinstance(selector, bool)
                    and 0 <= selector < array_node.get("length", 0)
                    and input_names == ["value"] and output_names == ["value"]
                    and identity_of(array_node["element"]) == output_types[0]
                )
            elif opcode == "record.make":
                record_node = descriptors[output_types[0]] if len(output_types) == 1 else {}
                fields = record_node.get("fields", [])
                valid = (
                    record_node.get("kind") == "record"
                    and input_names == [field["name"] for field in fields]
                    and output_names == ["value"]
                    and input_types == [identity_of(field["type"]) for field in fields]
                )
            elif opcode == "record.get":
                selector = operation.get("selector")
                record_node = descriptors[input_types[0]] if len(input_types) == 1 else {}
                selected = next(
                    (field for field in record_node.get("fields", []) if field.get("name") == selector),
                    None,
                )
                valid = (
                    record_node.get("kind") == "record" and selected is not None
                    and input_names == ["value"] and output_names == ["value"]
                    and identity_of(selected["type"]) == output_types[0]
                )
            elif opcode == "tuple.make":
                tuple_node = descriptors[output_types[0]] if len(output_types) == 1 else {}
                elements = tuple_node.get("elements", [])
                expected_types = [identity_of(element) for element in elements]
                valid = (
                    tuple_node.get("kind") == "tuple"
                    and input_names == [f"item{item:04d}" for item in range(len(elements))]
                    and output_names == ["value"]
                    and input_types == expected_types
                )
            elif opcode == "tuple.get":
                selector = operation.get("selector")
                tuple_node = descriptors[input_types[0]] if len(input_types) == 1 else {}
                elements = tuple_node.get("elements", [])
                valid = (
                    isinstance(selector, int) and not isinstance(selector, bool)
                    and 0 <= selector < len(elements)
                    and input_names == ["value"] and output_names == ["value"]
                    and identity_of(elements[selector]) == output_types[0]
                )
            elif opcode == "variant.make":
                selector = operation.get("selector")
                variant_node = descriptors[output_types[0]] if len(output_types) == 1 else {}
                selected = next(
                    (case for case in variant_node.get("cases", []) if case.get("name") == selector),
                    None,
                )
                valid = (
                    variant_node.get("kind") == "variant" and selected is not None
                    and input_names == ["payload"] and output_names == ["value"]
                    and identity_of(selected["type"]) == input_types[0]
                )
            elif opcode in {"variant.is-case", "variant.case-value"}:
                selector = operation.get("selector")
                variant_node = descriptors[input_types[0]] if len(input_types) == 1 else {}
                selected = next(
                    (case for case in variant_node.get("cases", []) if case.get("name") == selector),
                    None,
                )
                expected = (
                    {"kind": "primitive", "name": "bool"}
                    if opcode == "variant.is-case" else selected.get("type") if selected else None
                )
                valid = (
                    variant_node.get("kind") == "variant" and selected is not None
                    and input_names == ["value"] and output_names == ["value"]
                    and descriptors[output_types[0]] == expected
                )
            elif opcode == "option.none":
                option_node = descriptors[output_types[0]] if len(output_types) == 1 else {}
                valid = (
                    option_node.get("kind") == "option"
                    and input_names == [] and output_names == ["value"]
                )
            elif opcode == "option.some":
                option_node = descriptors[output_types[0]] if len(output_types) == 1 else {}
                valid = (
                    option_node.get("kind") == "option"
                    and input_names == ["payload"] and output_names == ["value"]
                    and identity_of(option_node["value"]) == input_types[0]
                )
            elif opcode in {"option.is-some", "option.some-value"}:
                option_node = descriptors[input_types[0]] if len(input_types) == 1 else {}
                expected = (
                    {"kind": "primitive", "name": "bool"}
                    if opcode == "option.is-some" else option_node.get("value")
                )
                valid = (
                    option_node.get("kind") == "option"
                    and input_names == ["value"] and output_names == ["value"]
                    and descriptors[output_types[0]] == expected
                )
            elif opcode in {"result.ok", "result.error"}:
                branch = "ok" if opcode == "result.ok" else "error"
                result_node = descriptors[output_types[0]] if output_types else {}
                valid = input_names == ["payload"] and output_names == ["value"] and result_node.get("kind") == "result" and identity_of(result_node[branch]) == input_types[0]
            elif opcode == "result.is-ok":
                valid = input_names == ["value"] and output_names == ["value"] and descriptors[input_types[0]].get("kind") == "result" and descriptors[output_types[0]] == {"kind":"primitive","name":"bool"}
            elif opcode in {"result.ok-value", "result.error-value"}:
                branch = "ok" if opcode == "result.ok-value" else "error"
                result_node = descriptors[input_types[0]] if input_types else {}
                valid = input_names == ["value"] and output_names == ["value"] and result_node.get("kind") == "result" and identity_of(result_node[branch]) == output_types[0]
            elif opcode == "call.table":
                valid=indirect.signature(operation,interface,descriptors,function_name,input_names,input_types,output_names,output_types)
            else:
                callee = operation.get("callee")
                callee_declaration = next(
                    (
                        candidate
                        for candidate in interface["functions"]
                        if candidate["name"] == callee
                    ),
                    None,
                )
                callee_signature = (
                    descriptors[callee_declaration["type_sha256"]]
                    if callee_declaration is not None
                    else None
                )
                expected_parameters = (
                    [
                        identity_of(node)
                        for node in callee_signature["parameters"]
                    ]
                    if callee_signature is not None
                    else None
                )
                expected_result = (
                    identity_of(callee_signature["result"])
                    if callee_signature is not None
                    else None
                )
                valid = (
                    isinstance(callee, str)
                    and callee != function_name
                    and expected_parameters is not None
                    and input_types == expected_parameters
                    and output_names == ["value"]
                    and output_types == [expected_result]
                    and callee_signature["effects"] == []
                )
            if not valid:
                _fail(operation_path, f"{opcode} signature mismatch")
            for output in outputs:
                origin = f"{operation_id}:{output['name']}"
                if origin in available:
                    _fail(operation_path, f"duplicate value origin {origin}")
                available[origin] = output["type_sha256"]
        return available

    blocks = value["blocks"]
    if not isinstance(blocks, list) or not blocks:
        _fail("$.blocks", "must be a non-empty array")
    names = [
        _identifier(block.get("name") if isinstance(block, dict) else None, f"$.blocks[{index}].name")
        for index, block in enumerate(blocks)
    ]
    if names != sorted(set(names)):
        _fail("$.blocks", "block names must be unique and sorted")
    entry = _identifier(value["entry_block"], "$.entry_block")
    if entry not in names:
        _fail("$.entry_block", "entry block is absent")

    block_parameters: dict[str, list[str]] = {}
    block_available: dict[str, dict[str, str]] = {}
    terminators: dict[str, dict[str, Any]] = {}
    for index, block in enumerate(blocks):
        path = f"$.blocks[{index}]"
        if set(block) != {"name", "parameters", "operations", "terminator"}:
            _fail(path, "block members differ from contract")
        parameters = block["parameters"]
        if not isinstance(parameters, list):
            _fail(f"{path}.parameters", "must be an array")
        parameter_names: list[str] = []
        identities: list[str] = []
        for parameter_index, parameter in enumerate(parameters):
            parameter_path = f"{path}.parameters[{parameter_index}]"
            if not isinstance(parameter, dict) or set(parameter) != {"name", "type_sha256"}:
                _fail(parameter_path, "invalid block parameter")
            parameter_names.append(_identifier(parameter["name"], f"{parameter_path}.name"))
            identity = parameter["type_sha256"]
            if not isinstance(identity,str) or identity not in descriptors:
                _fail(f"{parameter_path}.type_sha256", "undeclared type")
            identities.append(identity)
        if parameter_names != sorted(set(parameter_names)):
            _fail(f"{path}.parameters", "parameter names must be unique and sorted")
        block_parameters[block["name"]] = identities
        available = {
            f"param:{parameter['name']}": parameter["type_sha256"]
            for parameter in parameters
        }
        block_available[block["name"]] = validate_operations(
            block["operations"], f"{path}.operations", available
        )
        terminator = block["terminator"]
        if not isinstance(terminator, dict):
            _fail(f"{path}.terminator", "must be an object")
        terminators[block["name"]] = terminator
    if block_parameters[entry] != parameter_types:
        _fail("$.entry_block", "entry parameters differ from function signature")

    graph: dict[str, list[str]] = {name: [] for name in names}

    def edge_arguments(raw: Any, target: str, path: str, available: dict[str, str]) -> None:
        if target not in block_parameters:
            _fail(path, "target block is absent")
        if not isinstance(raw, list) or len(raw) != len(block_parameters[target]):
            _fail(path, "edge argument count mismatch")
        actual: list[str] = []
        for argument_index, argument in enumerate(raw):
            argument_path = f"{path}[{argument_index}]"
            if not isinstance(argument, dict) or set(argument) != {"source", "type_sha256"}:
                _fail(argument_path, "invalid edge argument")
            if not isinstance(argument['source'],str) or available.get(argument["source"]) != argument["type_sha256"]:
                _fail(argument_path, "unknown or mistyped edge source")
            actual.append(argument["type_sha256"])
        if actual != block_parameters[target]:
            _fail(path, "edge argument types differ from target")

    bool_type = next((
        identity for identity, node in descriptors.items()
        if node.get("kind") == "primitive" and node.get("name") == "bool"
    ), None)
    for block_index, name in enumerate(names):
        path = f"$.blocks[{block_index}].terminator"
        available = block_available[name]
        terminator = terminators[name]
        kind = terminator.get("kind")
        if kind == "return":
            if set(terminator) != {"kind", "value"}:
                _fail(path, "invalid return terminator")
            returned = terminator["value"]
            if (
                not isinstance(returned, dict)
                or set(returned) != {"source", "type_sha256"}
                or not isinstance(returned['source'],str)
                or available.get(returned["source"]) != returned["type_sha256"]
            ):
                _fail(f"{path}.value", "unknown or mistyped return source")
            if returned["type_sha256"] != result_type:
                _fail(f"{path}.value", "return type differs from function result")
        elif kind == "jump":
            if set(terminator) != {"kind", "target", "arguments"}:
                _fail(path, "invalid jump terminator")
            target = _identifier(terminator["target"], f"{path}.target")
            edge_arguments(terminator["arguments"], target, f"{path}.arguments", available)
            graph[name].append(target)
        elif kind == "branch":
            if bool_type is None:
                _fail(f"{path}.condition", "branch requires declared bool type")
            expected_branch = {
                "kind", "condition", "true_target", "true_arguments",
                "false_target", "false_arguments",
            }
            if set(terminator) != expected_branch:
                _fail(path, "invalid branch terminator")
            condition = terminator["condition"]
            if (
                not isinstance(condition, dict)
                or set(condition) != {"source", "type_sha256"}
                or condition["type_sha256"] != bool_type
                or not isinstance(condition['source'],str)
                or available.get(condition["source"]) != bool_type
            ):
                _fail(f"{path}.condition", "branch condition must be an available bool")
            true_target = _identifier(terminator["true_target"], f"{path}.true_target")
            false_target = _identifier(terminator["false_target"], f"{path}.false_target")
            if true_target == false_target:
                _fail(path, "branch targets must be distinct")
            edge_arguments(terminator["true_arguments"], true_target, f"{path}.true_arguments", available)
            edge_arguments(terminator["false_arguments"], false_target, f"{path}.false_arguments", available)
            graph[name].extend([true_target, false_target])
        else:
            _fail(f"{path}.kind", "unsupported terminator")

    reached = set()
    pending = [entry]
    while pending:
        name = pending.pop()
        if name in reached: continue
        reached.add(name)
        pending.extend(graph[name])
    from ailig.call_graph_0_4 import order
    order({name: graph[name] for name in reached}, "$.blocks", "block graph")
    if reached != set(names):
        _fail("$.blocks", "every block must be reachable")
    declared = value["body_sha256"]
    unsigned = {key: member for key, member in value.items() if key != "body_sha256"}
    if declared != canonical_hash(unsigned):
        _fail("$.body_sha256", "structured body identity mismatch")
    return value


def build_structured_function_body_0_3(
    interface: dict[str, Any],
    function: str,
    entry_block: str,
    blocks: list[dict[str, Any]],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.structured-function-body/0.3",
        "interface": interface,
        "function": function,
        "entry_block": entry_block,
        "blocks": blocks,
        "read_only": True,
    }
    return validate_structured_function_body_0_3(
        {**unsigned, "body_sha256": canonical_hash(unsigned)}
    )
