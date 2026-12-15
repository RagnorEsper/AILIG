"""Human AILIG-G 0.3 frontend for bounded values."""
from __future__ import annotations

from ailig import float_bounded_0_4 as float_ext
from ailig import systems_integer_0_4 as int_ext
from ailig import source_alias_0_4 as alias_ext
import json
import re
from dataclasses import dataclass
from typing import Any

from ailig.char_semantics_0_3 import validate_char_value_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_function_body_0_3 import build_typed_function_body_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3

IDENTIFIER = r"[a-z][a-z0-9._-]{0,95}"
TYPE = r"(?:bool|char|f32|f64|[ui](?:8|16|32|64|128)|bytes<[0-9]+>|string<[0-9]+>)"
FUNCTION = re.compile(rf"(export )?fn ({IDENTIFIER})\((.*)\) -> ({TYPE})")
PARAMETER = re.compile(rf"({IDENTIFIER}):({TYPE})")
LET = re.compile(rf"let ({IDENTIFIER}):({TYPE}) = (.+)")
INTEGER_LITERAL = re.compile(r"-?[0-9]+")


@dataclass
class BoundedSyntaxError(Exception):
    line: int
    column: int
    code: str
    message: str

    def __str__(self) -> str:
        return f"{self.line}:{self.column}: {self.code}: {self.message}"

    def as_value(self) -> dict[str, Any]:
        return {"schema": "ailig.g-diagnostic/0.3", "line": self.line, "column": self.column, "code": self.code, "message": self.message}


def _error(line: int, code: str, message: str) -> BoundedSyntaxError:
    return BoundedSyntaxError(line, 1, code, message)


def parse_bounded_type_0_3(text: str, line: int) -> dict[str, Any]:
    if text in {"bool", "char", "f32", "f64"} or re.fullmatch(r"[ui](?:8|16|32|64|128)", text):
        return {"kind": "primitive", "name": text}
    match = re.fullmatch(r"(bytes|string)<([0-9]+)>", text)
    if match is None:
        raise _error(line, "invalid_type", f"unsupported bounded type {text}")
    kind, raw_capacity = match.groups(); capacity = int(raw_capacity)
    if capacity > 1_048_576:
        raise _error(line, "capacity_out_of_range", "bounded type capacity exceeds 1048576")
    return ({"kind": "bytes", "max_bytes": capacity} if kind == "bytes" else {"kind": "string", "max_utf8_bytes": capacity, "normalization": "none"})


def _lines(source: str) -> list[tuple[int, str]]:
    return [(number, raw.strip()) for number, raw in enumerate(source.splitlines(), 1) if raw.strip() and not raw.lstrip().startswith("#")]


def cir_parameter_names(parameters, statements):
    """The wire keys param:<input> and <local>:value must be disjoint.

    Only the conflicting scope needs positional names. Renaming the complete
    parameter list keeps lexicographic order and thus the argument ABI intact.
    Source bindings and operation identities remain unchanged.
    """
    names = [parameter[0] for parameter in parameters]
    if "value" in names and any(line.startswith("let param:") for _, line in statements):
        return {name: f"p{index:08d}" for index, name in enumerate(names)}
    return {name: name for name in names}


def compile_g_bounded_0_3(source: str) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    try: expanded, definitions = alias_ext.expand(source)
    except alias_ext.AliasError as error: raise _error(error.line, "alias_error", str(error)) from error
    for _, line, resolved, _ in definitions: parse_bounded_type_0_3(resolved, line)
    lines = _lines(expanded)
    if len(lines) < 6 or lines[0][1] != "ailig 0.3":
        raise _error(lines[0][0] if lines else 1, "invalid_header", "expected 'ailig 0.3'")
    if not lines[1][1].startswith("module ") or re.fullmatch(IDENTIFIER, lines[1][1][7:]) is None:
        raise _error(lines[1][0], "invalid_module", "expected a valid module declaration")
    module = lines[1][1][7:]
    if lines[2][1] != "profile pure":
        raise _error(lines[2][0], "unsupported_profile", "bounded frontend currently requires profile pure")
    sections: list[tuple[int, re.Match[str], list[tuple[int, str]]]] = []
    index = 3
    while index < len(lines):
        number, header = lines[index]; match = FUNCTION.fullmatch(header)
        if match is None:
            raise _error(number, "invalid_function", "expected function declaration")
        end = index + 1
        while end < len(lines) and lines[end][1] != "end": end += 1
        if end == len(lines): raise _error(number, "missing_end", "function has no end")
        sections.append((number, match, lines[index + 1:end])); index = end + 1
    names = [section[1].group(2) for section in sections]
    if len(names) != len(set(names)):
        raise _error(sections[0][0], "duplicate_function", "function names must be unique")

    descriptors: dict[str, dict[str, Any]] = {}
    signatures: dict[str, dict[str, Any]] = {}
    parsed_parameters: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}
    for number, match, statements in sections:
        _, name, raw_parameters, result_text = match.groups()
        parameters = []
        if raw_parameters.strip():
            for raw in raw_parameters.split(","):
                parsed = PARAMETER.fullmatch(raw.strip())
                if parsed is None: raise _error(number, "invalid_parameter", "parameter must be name:type")
                parameter_name, type_text = parsed.groups(); node = parse_bounded_type_0_3(type_text, number)
                parameters.append((parameter_name, type_text, node))
        parameter_names = [item[0] for item in parameters]
        if parameter_names != sorted(set(parameter_names)):
            raise _error(number, "noncanonical_parameters", "parameters must be unique and sorted")
        result_node = parse_bounded_type_0_3(result_text, number)
        for node in [*(item[2] for item in parameters), result_node]:
            descriptor = build_language_type_descriptor_0_3("pure", node); descriptors[descriptor["type_sha256"]] = descriptor
        for statement_number, statement in statements:
            if statement.startswith("let "):
                declaration = LET.fullmatch(statement)
                if declaration is None:
                    raise _error(statement_number, "invalid_declaration", "expected let name:type = expression")
                node = parse_bounded_type_0_3(declaration.group(2), statement_number)
                descriptor = build_language_type_descriptor_0_3("pure", node); descriptors[descriptor["type_sha256"]] = descriptor
        signature = build_language_type_descriptor_0_3("pure", {"kind": "function", "parameters": [item[2] for item in parameters], "result": result_node, "effects": [], "abi": "ailig"})
        descriptors[signature["type_sha256"]] = signature; signatures[name] = signature; parsed_parameters[name] = parameters
    interface = build_typed_module_interface_0_3(module, "pure", sorted(descriptors.values(), key=lambda item: item["type_sha256"]), sorted([{"name": match.group(2), "type_sha256": signatures[match.group(2)]["type_sha256"], "export": match.group(1) is not None} for _, match, _ in sections], key=lambda item: item["name"]))
    identities = {json.dumps(item["type"], sort_keys=True, separators=(",", ":")): item["type_sha256"] for item in descriptors.values()}
    bodies = {}
    for header_number, match, statements in sections:
        _, name, _, result_text = match.groups(); parameters = parsed_parameters[name]
        wire_names = cir_parameter_names(parameters, statements)
        available = {parameter_name: (type_text, f"param:{wire_names[parameter_name]}") for parameter_name, type_text, _ in parameters}
        operations = []; returned = False
        for number, statement in statements:
            if statement.startswith("let "):
                if returned: raise _error(number, "statement_after_return", "statement appears after return")
                declaration = LET.fullmatch(statement)
                if declaration is None: raise _error(number, "invalid_declaration", "expected let name:type = expression")
                value_name, type_text, expression = declaration.groups()
                if value_name in available: raise _error(number, "duplicate_value", f"duplicate value {value_name}")
                node = parse_bounded_type_0_3(type_text, number); type_id = identities.get(json.dumps(node, sort_keys=True, separators=(",", ":")))
                if type_id is None: raise _error(number, "undeclared_type", "operation type is absent from function signature environment")
                literal: Any | None = None
                if expression.startswith(('f32bits"','f64bits"','f32dec"','f64dec"')) and expression.endswith('"'):
                    kind=expression[:3]
                    if type_text!=kind:raise _error(number,'invalid_float_literal_type','floating literal requires matching width')
                    literal={'bits':float_ext.fp.from_decimal(int(kind[1:]),expression[7:-1]) if expression[3:6]=='dec' else expression[8:-1]};float_ext.validate_value(literal,node)
                    opcode='const.'+kind;arguments=[]
                elif expression.startswith('char"') and expression.endswith('"'):
                    try:
                        literal = json.loads(expression[4:])
                        validate_char_value_0_3(literal, "$.literal")
                    except Exception as error:
                        raise _error(
                            number,
                            "invalid_char_literal",
                            "char literal must encode exactly one Unicode scalar value",
                        ) from error
                    if type_text != "char": raise _error(number, "invalid_char_literal_type", "char literal requires char output type")
                    opcode = "const.char"; arguments = []
                elif expression.startswith('bytes"') and expression.endswith('"'):
                    opcode = "const.bytes"; literal = {"bytes": expression[6:-1]}; arguments = []
                elif expression.startswith('"'):
                    try: literal = json.loads(expression)
                    except Exception: raise _error(number, "invalid_string_literal", "string literal must be valid JSON")
                    if not isinstance(literal, str): raise _error(number, "invalid_string_literal", "literal must decode to string")
                    opcode = "const.string"; arguments = []
                elif expression in {"true", "false"}:
                    opcode = "const.bool"; literal = expression == "true"; arguments = []
                elif INTEGER_LITERAL.fullmatch(expression):
                    opcode = "const.i64" if type_text == "i64" else "const.u64"; literal = int(expression); arguments = []
                else:
                    tokens = expression.split(); opcode = tokens[0] if tokens else ""; arguments = tokens[1:]
                expected_arity = {
                    "bytes.length": 1, "string.byte-length": 1, "bool.not": 1, "char.to-u32": 1,
                    "bytes.eq": 2, "string.eq": 2, "bytes.concat": 2, "string.concat": 2,
                    "u64.add.checked": 2, "u64.sub.checked": 2, "u64.mul.checked": 2, "u64.div.checked": 2,
                    "u64.eq": 2, "u64.lt": 2, "u64.le": 2, "u64.gt": 2, "u64.ge": 2,
                    "i64.add.checked": 2, "i64.sub.checked": 2, "i64.mul.checked": 2, "i64.div.checked": 2,
                    "i64.eq": 2, "i64.lt": 2, "i64.le": 2, "i64.gt": 2, "i64.ge": 2,
                    "bool.and": 2, "bool.or": 2,
                    "char.eq": 2, "char.lt": 2, "char.le": 2, "char.gt": 2, "char.ge": 2,
                    "value.select": 3,
                }.get(opcode)
                if opcode in float_ext.OPERATIONS:expected_arity=1 if float_ext.unary(opcode.rsplit('.',1)[1]) else 2
                if opcode in int_ext.OPERATIONS:expected_arity=len(int_ext.types(opcode)[0])
                if literal is None and (expected_arity is None or len(arguments) != expected_arity): raise _error(number, "invalid_expression", f"unsupported expression {expression}")
                if literal is not None:
                    inputs = [{"name": "literal", "type_sha256": type_id, "literal": literal}]
                else:
                    port_names = (["value"] if expected_arity == 1 else (["left", "right"] if expected_arity == 2 else ["condition", "if_true", "if_false"]))
                    inputs = []
                    for port_name, argument in zip(port_names, arguments, strict=True):
                        if argument not in available: raise _error(number, "unknown_value", f"unknown value {argument}")
                        argument_type, source = available[argument]; argument_node = parse_bounded_type_0_3(argument_type, number)
                        argument_id = identities.get(json.dumps(argument_node, sort_keys=True, separators=(",", ":")))
                        inputs.append({"name": port_name, "type_sha256": argument_id, "source": source})
                    inputs.sort(key=lambda item: item["name"])
                operation = {"id": value_name, "op": opcode, "inputs": inputs, "outputs": [{"name": "value", "type_sha256": type_id}], "effects": []}
                operations.append(operation); available[value_name] = (type_text, f"{value_name}:value")
            elif statement.startswith("return "):
                value_name = statement[7:].strip()
                if returned or value_name not in available: raise _error(number, "invalid_return", "return value is unknown or duplicated")
                type_text, source = available[value_name]
                if type_text != result_text: raise _error(number, "return_type_mismatch", "return type differs from function")
                node = parse_bounded_type_0_3(type_text, number); type_id = identities[json.dumps(node, sort_keys=True, separators=(",", ":"))]
                operations.append({"id": "return", "op": "result.return", "inputs": [{"name": "value", "type_sha256": type_id, "source": source}], "outputs": [], "effects": []}); returned = True
            else: raise _error(number, "unknown_statement", "expected let or return")
        if not returned: raise _error(header_number, "missing_return", "function has no return")
        try:
            bodies[name] = build_typed_function_body_0_3(interface, name, [{"name": wire_names[parameter_name], "type_sha256": identities[json.dumps(node, sort_keys=True, separators=(",", ":"))]} for parameter_name, _, node in parameters], operations)
        except Exception as error:
            raise _error(header_number, "invalid_semantics", str(error)) from error
    return interface, bodies


def format_g_bounded_0_3(source: str) -> str:
    compile_g_bounded_0_3(source)
    expanded, definitions = alias_ext.expand(source)
    lines = _lines(expanded); output = ["ailig 0.3", lines[1][1], "profile pure"] + alias_ext.declarations(definitions)
    index = 3
    while index < len(lines):
        _, header = lines[index]; match = FUNCTION.fullmatch(header); assert match is not None
        export, name, raw_parameters, result = match.groups()
        parameters = ", ".join(f"{PARAMETER.fullmatch(raw.strip()).group(1)}:{PARAMETER.fullmatch(raw.strip()).group(2)}" for raw in raw_parameters.split(",") if raw.strip())
        output.append(f"{'export ' if export else ''}fn {name}({parameters}) -> {result}")
        index += 1
        while lines[index][1] != "end":
            statement = lines[index][1]
            if statement.startswith("let "):
                declaration = LET.fullmatch(statement); assert declaration is not None
                value_name, type_text, expression = declaration.groups()
                if expression.startswith('"'): expression = json.dumps(json.loads(expression), ensure_ascii=False, separators=(",", ":"))
                statement = f"let {value_name}:{type_text} = {expression}"
            output.append(f"  {statement}"); index += 1
        output.append("end"); index += 1
    formatted = "\n".join(output) + "\n"
    return alias_ext.compact(source) if definitions and len(formatted.encode("utf-8"))>1048576 else formatted
