"""Canonical SSA bodies for bounded AILIG CIR 0.3 values."""
from __future__ import annotations

from ailig import float_bounded_0_4 as float_ext
from ailig import systems_integer_0_4 as int_ext
import base64
import re
from typing import Any

from ailig.char_semantics_0_3 import validate_char_value_0_3
from ailig.validator import ValidationError, canonical_hash, validate_typed_module_interface_0_3

IDENTIFIER = re.compile(r"[a-z][a-z0-9._-]{0,95}")
HASH = re.compile(r"[0-9a-f]{64}")
SOURCE = re.compile(r"(?:param:[a-z][a-z0-9._-]{0,95}|[a-z][a-z0-9._-]{0,95}:value)")
INTEGER_TYPES = (
    "u8", "u16", "u32", "u64", "u128",
    "i8", "i16", "i32", "i64", "i128",
)
INTEGER_BOUNDS = {
    name: (
        (0, 2**int(name[1:]) - 1)
        if name.startswith("u")
        else (-(2 ** (int(name[1:]) - 1)), 2 ** (int(name[1:]) - 1) - 1)
    )
    for name in INTEGER_TYPES
}
INTEGER_CONSTANT_OPCODES = {f"const.{name}" for name in INTEGER_TYPES}
INTEGER_ARITHMETIC_OPCODES = {
    f"{name}.{operation}.checked"
    for name in INTEGER_TYPES
    for operation in ("add", "sub", "mul", "div")
}
INTEGER_COMPARISON_OPCODES = {
    f"{name}.{operation}"
    for name in INTEGER_TYPES
    for operation in ("eq", "lt", "le", "gt", "ge")
}
CHAR_COMPARISON_OPCODES = {
    f"char.{operation}" for operation in ("eq", "lt", "le", "gt", "ge")
}
CHAR_BOUNDED_OPCODES = {"const.char", "char.to-u32"} | CHAR_COMPARISON_OPCODES
OPCODES = int_ext.OPERATIONS | float_ext.OPERATIONS | float_ext.CONSTANTS | {
    "const.bytes", "const.string", "const.bool", "bytes.length", "string.byte-length",
    "bytes.eq", "string.eq", "bytes.concat", "string.concat", "result.return",
    "bool.not", "bool.and", "bool.or", "value.select",
} | INTEGER_CONSTANT_OPCODES | INTEGER_ARITHMETIC_OPCODES | INTEGER_COMPARISON_OPCODES | CHAR_BOUNDED_OPCODES


def execute_integer_binary_0_3(
    opcode: str,
    left: int,
    right: int,
    path: str = "$.execution",
) -> int | bool:
    name = opcode.split(".", 1)[0]
    if name not in INTEGER_BOUNDS:
        _fail(path, f"invalid integer opcode {opcode}")
    if opcode in INTEGER_COMPARISON_OPCODES:
        suffix = opcode.split(".", 1)[1]
        return {
            "eq": left == right,
            "lt": left < right,
            "le": left <= right,
            "gt": left > right,
            "ge": left >= right,
        }[suffix]
    if opcode not in INTEGER_ARITHMETIC_OPCODES:
        _fail(path, f"invalid integer opcode {opcode}")
    operation = opcode.split(".", 1)[1]
    if operation == "add.checked":
        result = left + right
    elif operation == "sub.checked":
        result = left - right
    elif operation == "mul.checked":
        result = left * right
    else:
        if right == 0:
            _fail(path, f"{name} division by zero")
        quotient = abs(left) // abs(right)
        result = (
            -quotient
            if name.startswith("i") and (left < 0) != (right < 0)
            else quotient
        )
    minimum, maximum = INTEGER_BOUNDS[name]
    if not minimum <= result <= maximum:
        _fail(path, f"{name} arithmetic overflow")
    return result


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(path, "must be an object")
    return value


def _array(value: Any, path: str, *, nonempty: bool = False) -> list[Any]:
    if not isinstance(value, list) or (nonempty and not value):
        _fail(path, "must be a non-empty array" if nonempty else "must be an array")
    return value


def _keys(value: dict[str, Any], path: str, expected: set[str]) -> None:
    if set(value) != expected:
        _fail(path, "object keys do not match bounded body contract")


def _identifier(value: Any, path: str) -> str:
    if not isinstance(value, str) or IDENTIFIER.fullmatch(value) is None:
        _fail(path, "invalid identifier")
    return value


def _hash(value: Any, path: str) -> str:
    if not isinstance(value, str) or HASH.fullmatch(value) is None:
        _fail(path, "invalid hash")
    return value


def _capacity(node: dict[str, Any]) -> int | None:
    if node.get("kind") == "bytes":
        return node["max_bytes"]
    if node.get("kind") == "string":
        return node["max_utf8_bytes"]
    return None


def _canonical_bytes(value: Any, capacity: int, path: str) -> None:
    item = _object(value, path)
    _keys(item, path, {"bytes"})
    encoded = item["bytes"]
    if not isinstance(encoded, str) or re.fullmatch(r"[A-Za-z0-9_-]*", encoded) is None:
        _fail(f"{path}.bytes", "must be unpadded base64url")
    try:
        decoded = base64.urlsafe_b64decode(encoded + "=" * ((4 - len(encoded) % 4) % 4))
    except Exception as error:
        _fail(f"{path}.bytes", f"invalid base64url: {error}")
    canonical = base64.urlsafe_b64encode(decoded).decode("ascii").rstrip("=")
    if canonical != encoded or len(decoded) > capacity:
        _fail(f"{path}.bytes", "noncanonical encoding or capacity exceeded")


def _literal(value: Any, node: dict[str, Any], path: str) -> None:
    if node.get("kind")=="primitive" and node.get("name") in ("f32","f64"):
        float_ext.validate_value(value,node,path);return
    capacity = _capacity(node)
    if node.get("kind") == "bytes":
        _canonical_bytes(value, capacity, path)
    elif node.get("kind") == "string":
        if not isinstance(value, str) or len(value.encode("utf-8")) > capacity:
            _fail(path, "string is invalid or exceeds UTF-8 capacity")
    elif (
        node.get("kind") == "primitive"
        and node.get("name") in INTEGER_BOUNDS
    ):
        name = node["name"]
        minimum, maximum = INTEGER_BOUNDS[name]
        if isinstance(value, bool) or not isinstance(value, int):
            _fail(path, f"literal must be {'an' if name.startswith('i') else 'a'} {name} integer")
        if not minimum <= value <= maximum:
            _fail(path, f"integer outside {name}")
    elif node == {"kind": "primitive", "name": "char"}:
        validate_char_value_0_3(value, path)
    elif node == {"kind": "primitive", "name": "bool"}:
        if not isinstance(value, bool):
            _fail(path, "literal must be boolean")
    else:
        _fail(path, "literal requires a bounded type")


def validate_typed_function_body_0_3(value: Any) -> dict[str, Any]:
    item = _object(value, "$")
    _keys(item, "$", {"schema", "interface", "function", "parameters", "operations", "read_only", "body_sha256"})
    if item["schema"] != "ailig.typed-function-body/0.3" or item["read_only"] is not True:
        _fail("$.schema", "unsupported typed function body")
    interface = validate_typed_module_interface_0_3(item["interface"])
    from ailig.recursive_graph_0_4 import contains
    if contains(interface["types"]): _fail("$.interface", "recursive graphs require linked executor")
    function_name = _identifier(item["function"], "$.function")
    declaration = next((entry for entry in interface["functions"] if entry["name"] == function_name), None)
    if declaration is None:
        _fail("$.function", "function is not declared by interface")
    descriptors = {entry["type_sha256"]: entry for entry in interface["types"]}
    signature = descriptors[declaration["type_sha256"]]["type"]
    if signature["effects"]:
        _fail("$.function", "bounded core function must be pure")

    def identity(node: dict[str, Any]) -> str | None:
        return next((key for key, descriptor in descriptors.items() if descriptor["type"] == node), None)

    parameters = _array(item["parameters"], "$.parameters")
    if len(parameters) != len(signature["parameters"]):
        _fail("$.parameters", "parameter count differs from signature")
    available: dict[str, str] = {}
    names = []
    for index, (raw, expected_node) in enumerate(zip(parameters, signature["parameters"], strict=True)):
        path = f"$.parameters[{index}]"; parameter = _object(raw, path)
        _keys(parameter, path, {"name", "type_sha256"})
        name = _identifier(parameter["name"], f"{path}.name")
        type_id = _hash(parameter["type_sha256"], f"{path}.type_sha256")
        if identity(expected_node) != type_id:
            _fail(f"{path}.type_sha256", "parameter type differs from signature")
        names.append(name); available[f"param:{name}"] = type_id
    if names != sorted(set(names)):
        _fail("$.parameters", "parameter names must be unique and sorted")

    operation_ids: set[str] = set(); returned = 0
    for index, raw in enumerate(_array(item["operations"], "$.operations", nonempty=True)):
        path = f"$.operations[{index}]"; operation = _object(raw, path)
        _keys(operation, path, {"id", "op", "inputs", "outputs", "effects"})
        operation_id = _identifier(operation["id"], f"{path}.id")
        if operation_id in operation_ids:
            _fail(f"{path}.id", "duplicate operation")
        operation_ids.add(operation_id)
        opcode = operation["op"]
        if opcode not in OPCODES:
            _fail(f"{path}.op", "opcode unavailable in bounded CIR core")
        if operation["effects"] != []:
            _fail(f"{path}.effects", "bounded core operations are effect-free")
        inputs = _array(operation["inputs"], f"{path}.inputs")
        outputs = _array(operation["outputs"], f"{path}.outputs")
        for port_index, port in enumerate(inputs):
            port_path = f"{path}.inputs[{port_index}]"; port = _object(port, port_path)
            if "literal" in port:
                _keys(port, port_path, {"name", "type_sha256", "literal"})
            else:
                _keys(port, port_path, {"name", "type_sha256", "source"})
                if not isinstance(port["source"], str) or SOURCE.fullmatch(port["source"]) is None or available.get(port["source"]) != port["type_sha256"]:
                    _fail(f"{port_path}.source", "unknown source or type mismatch")
            _identifier(port["name"], f"{port_path}.name"); type_id = _hash(port["type_sha256"], f"{port_path}.type_sha256")
            if type_id not in descriptors:
                _fail(f"{port_path}.type_sha256", "undeclared type")
        for port_index, port in enumerate(outputs):
            port_path = f"{path}.outputs[{port_index}]"; port = _object(port, port_path)
            _keys(port, port_path, {"name", "type_sha256"}); _identifier(port["name"], f"{port_path}.name")
            if _hash(port["type_sha256"], f"{port_path}.type_sha256") not in descriptors:
                _fail(f"{port_path}.type_sha256", "undeclared type")
        input_names = [port["name"] for port in inputs]; output_names = [port["name"] for port in outputs]
        if input_names != sorted(set(input_names)) or output_names != sorted(set(output_names)):
            _fail(path, "port names must be unique and sorted")
        input_nodes = [descriptors[port["type_sha256"]]["type"] for port in inputs]
        output_nodes = [descriptors[port["type_sha256"]]["type"] for port in outputs]
        kind = opcode.split(".")[1] if opcode.startswith("const.") else opcode.split(".")[0]
        if opcode in {"const.bytes", "const.string", "const.bool", "const.char"} | INTEGER_CONSTANT_OPCODES | float_ext.CONSTANTS:
            if opcode in float_ext.CONSTANTS and (len(inputs)!=1 or len(outputs)!=1):
                _fail(path,"floating constant requires one input and output")
            node_matches = input_nodes[0].get("kind") == kind or input_nodes[0] == {"kind": "primitive", "name": kind}
            if input_names != ["literal"] or output_names != ["value"] or inputs[0]["type_sha256"] != outputs[0]["type_sha256"] or not node_matches:
                _fail(path, "bounded constant signature mismatch")
            _literal(inputs[0].get("literal"), input_nodes[0], f"{path}.inputs[0].literal")
        elif opcode in int_ext.OPERATIONS:
            int_ext.signature(opcode,input_names,input_nodes,output_names,output_nodes,path)
        elif opcode in float_ext.OPERATIONS:
            float_ext.signature(opcode,input_names,input_nodes,output_names,output_nodes,path)
        elif opcode in {"bytes.length", "string.byte-length"}:
            if input_names != ["value"] or output_names != ["value"] or input_nodes[0].get("kind") != kind or output_nodes[0] != {"kind": "primitive", "name": "u64"}:
                _fail(path, "bounded length signature mismatch")
        elif opcode in {"bytes.eq", "string.eq"}:
            if input_names != ["left", "right"] or output_names != ["value"] or any(node.get("kind") != kind for node in input_nodes) or output_nodes[0] != {"kind": "primitive", "name": "bool"}:
                _fail(path, "bounded equality signature mismatch")
        elif opcode in {"bytes.concat", "string.concat"}:
            if input_names != ["left", "right"] or output_names != ["value"] or any(node.get("kind") != kind for node in input_nodes + output_nodes) or _capacity(output_nodes[0]) < _capacity(input_nodes[0]) + _capacity(input_nodes[1]):
                _fail(path, "bounded concat capacity proof failed")
        elif opcode in CHAR_COMPARISON_OPCODES:
            character = {"kind": "primitive", "name": "char"}
            boolean = {"kind": "primitive", "name": "bool"}
            if (
                input_names != ["left", "right"]
                or output_names != ["value"]
                or input_nodes != [character, character]
                or output_nodes != [boolean]
            ):
                _fail(path, "char comparison signature mismatch")
        elif opcode == "char.to-u32":
            character = {"kind": "primitive", "name": "char"}
            u32 = {"kind": "primitive", "name": "u32"}
            if (
                input_names != ["value"]
                or output_names != ["value"]
                or input_nodes != [character]
                or output_nodes != [u32]
            ):
                _fail(path, "char.to-u32 signature mismatch")
        elif opcode in INTEGER_ARITHMETIC_OPCODES:
            name = opcode.split(".", 1)[0]
            integer = {"kind": "primitive", "name": name}
            if (
                input_names != ["left", "right"]
                or output_names != ["value"]
                or input_nodes != [integer, integer]
                or output_nodes != [integer]
            ):
                _fail(path, f"checked {name} arithmetic signature mismatch")
        elif opcode in INTEGER_COMPARISON_OPCODES:
            name = opcode.split(".", 1)[0]
            integer = {"kind": "primitive", "name": name}
            boolean = {"kind": "primitive", "name": "bool"}
            if (
                input_names != ["left", "right"]
                or output_names != ["value"]
                or input_nodes != [integer, integer]
                or output_nodes != [boolean]
            ):
                _fail(path, f"{name} comparison signature mismatch")
        elif opcode == "bool.not":
            boolean = {"kind": "primitive", "name": "bool"}
            if input_names != ["value"] or output_names != ["value"] or input_nodes != [boolean] or output_nodes != [boolean]:
                _fail(path, "boolean not signature mismatch")
        elif opcode in {"bool.and", "bool.or"}:
            boolean = {"kind": "primitive", "name": "bool"}
            if input_names != ["left", "right"] or output_names != ["value"] or input_nodes != [boolean, boolean] or output_nodes != [boolean]:
                _fail(path, "boolean binary signature mismatch")
        elif opcode == "value.select":
            boolean = {"kind": "primitive", "name": "bool"}
            if input_names != ["condition", "if_false", "if_true"] or output_names != ["value"] or input_nodes[0] != boolean or input_nodes[1] != input_nodes[2] or output_nodes != [input_nodes[1]]:
                _fail(path, "select branches and output must share one type")
        elif opcode == "result.return":
            result_id = identity(signature["result"])
            if input_names != ["value"] or outputs or inputs[0]["type_sha256"] != result_id:
                _fail(path, "return signature mismatch")
            returned += 1
        if outputs:
            origin = f"{operation_id}:value"
            if origin in available:
                _fail(path, f"duplicate value origin {origin}")
            available[origin] = outputs[0]["type_sha256"]
    if returned != 1 or item["operations"][-1]["op"] != "result.return":
        _fail("$.operations", "body must end in exactly one return")
    declared = _hash(item["body_sha256"], "$.body_sha256")
    unsigned = {key: member for key, member in item.items() if key != "body_sha256"}
    if declared != canonical_hash(unsigned):
        _fail("$.body_sha256", "typed function body identity mismatch")
    return item


def build_typed_function_body_0_3(
    interface: dict[str, Any], function: str, parameters: list[dict[str, Any]], operations: list[dict[str, Any]]
) -> dict[str, Any]:
    unsigned = {"schema": "ailig.typed-function-body/0.3", "interface": interface, "function": function, "parameters": parameters, "operations": operations, "read_only": True}
    return validate_typed_function_body_0_3({**unsigned, "body_sha256": canonical_hash(unsigned)})
