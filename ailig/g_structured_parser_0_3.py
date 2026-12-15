"""Human AILIG-G frontend for pure, bounded structured control flow 0.3."""
from __future__ import annotations

from ailig import float_bounded_0_4 as float_ext
from ailig import systems_integer_0_4 as int_ext
from ailig import source_alias_0_4 as alias_ext
from ailig import recursive_graph_0_4 as graph_ext
import json
import re
from typing import Any
from ailig.validator import ValidationError

from ailig.char_semantics_0_3 import validate_char_value_0_3
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError, IDENTIFIER, _error, _lines, cir_parameter_names, parse_bounded_type_0_3
from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.typed_function_body_0_3 import (
    INTEGER_ARITHMETIC_OPCODES,
    INTEGER_BOUNDS,
    INTEGER_COMPARISON_OPCODES,
)

TYPE = r"[a-z][a-z0-9<>,:._-]*"
FUNCTION = re.compile(rf"(export )?fn ({IDENTIFIER})\((.*)\) -> ({TYPE})")
PARAMETER = re.compile(rf"({IDENTIFIER}):({TYPE})")
LET = re.compile(rf"let ({IDENTIFIER}):({TYPE}) = (.+)")
BLOCK = re.compile(rf"block ({IDENTIFIER})\((.*)\)")
JUMP = re.compile(rf"jump ({IDENTIFIER})\((.*)\)")
BRANCH = re.compile(rf"branch ({IDENTIFIER}) then ({IDENTIFIER})\((.*)\) else ({IDENTIFIER})\((.*)\)")
INTEGER_LIKE = re.compile(r"-?[0-9]+")
INTEGER_LITERAL = re.compile(r"(?:0|[1-9][0-9]*|-[1-9][0-9]*)")


def _split_top_level_csv(text: str, line: int) -> list[str]:
    if not text.strip():
        return []
    result: list[str] = []
    depth = 0
    start = 0
    for index, character in enumerate(text):
        if character == "<":
            depth += 1
        elif character == ">":
            depth -= 1
            if depth < 0:
                raise _error(line, "invalid_type", "unbalanced type brackets")
        elif character == "," and depth == 0:
            item = text[start:index].strip()
            if not item:
                raise _error(line, "invalid_type", "empty generic or parameter item")
            result.append(item)
            start = index + 1
    if depth != 0:
        raise _error(line, "invalid_type", "unbalanced type brackets")
    item = text[start:].strip()
    if not item:
        raise _error(line, "invalid_type", "empty generic or parameter item")
    result.append(item)
    return result


def parse_structured_type_0_3(text: str, line: int, depth: int = 0, edge_scope: bool = False) -> dict[str, Any]:
    if depth >= 128:
        raise _error(line, "type_depth_exceeded", "type nesting exceeds 128")
    if text == "edge" and edge_scope:
        return {"kind": "graph-edge"}
    for head in ("graph", "graphref", "graphview"):
        if text.startswith(head + "<") and text.endswith(">"):
            if edge_scope: raise _error(line, "invalid_graph_type", "nested graph bindings are unsupported")
            arguments = _split_top_level_csv(text[len(head)+1:-1], line)
            if head != "graph" and len(arguments) == 1:
                binding = parse_structured_type_0_3(arguments[0], line, depth + 1)
                if binding.get("kind") != "graph": raise _error(line,"invalid_graph_type","expected graph binding")
            elif len(arguments) == 3 and re.fullmatch(r"[1-9][0-9]?", arguments[0]):
                binding = {"kind":"graph", "capacity":int(arguments[0]), "name":arguments[1], "body":parse_structured_type_0_3(arguments[2],line,depth+1,True)}
            else: raise _error(line,"invalid_graph_type","graph requires CAPACITY,NAME,BODY; graphref/view also accept a graph binding")
            try:
                graph_ext.validate_type(binding)
                return graph_ext.reference_type(binding) if head == "graphref" else graph_ext.view_type(binding) if head == "graphview" else binding
            except ValidationError as error: raise _error(line,"invalid_graph_type",str(error)) from error
    if text.startswith("result<") and text.endswith(">"):
        arguments = _split_top_level_csv(text[7:-1], line)
        if len(arguments) != 2:
            raise _error(line, "invalid_type", "result requires exactly ok,error types")
        return {
            "kind": "result",
            "ok": parse_structured_type_0_3(arguments[0], line, depth + 1, edge_scope),
            "error": parse_structured_type_0_3(arguments[1], line, depth + 1, edge_scope),
        }
    if text.startswith("option<") and text.endswith(">"):
        arguments = _split_top_level_csv(text[7:-1], line)
        if len(arguments) != 1:
            raise _error(line, "invalid_type", "option requires exactly one value type")
        return {
            "kind": "option",
            "value": parse_structured_type_0_3(arguments[0], line, depth + 1, edge_scope),
        }
    if text.startswith("array<") and text.endswith(">"):
        arguments = _split_top_level_csv(text[6:-1], line)
        if len(arguments) != 2 or re.fullmatch(r"[0-9]+", arguments[1]) is None:
            raise _error(
                line,
                "invalid_type",
                "array requires exactly element,length",
            )
        length = int(arguments[1])
        if length > 2**64 - 1:
            raise _error(line, "invalid_type", "array length outside u64 domain")
        return {
            "kind": "array",
            "element": parse_structured_type_0_3(arguments[0], line, depth + 1, edge_scope),
            "length": length,
        }
    if text.startswith("record<") and text.endswith(">"):
        raw_fields = _split_top_level_csv(text[7:-1], line)
        fields = []
        for raw_field in raw_fields:
            name, separator, field_type = raw_field.partition(":")
            if (
                not separator
                or re.fullmatch(IDENTIFIER, name) is None
                or not field_type
            ):
                raise _error(
                    line,
                    "invalid_type",
                    "record fields must be declared as name:type",
                )
            fields.append(
                {
                    "name": name,
                    "type": parse_structured_type_0_3(
                        field_type, line, depth + 1, edge_scope
                    ),
                }
            )
        names = [field["name"] for field in fields]
        if names != sorted(set(names)):
            raise _error(
                line,
                "invalid_type",
                "record fields must be unique and sorted",
            )
        return {"kind": "record", "fields": fields}
    if text.startswith("tuple<") and text.endswith(">"):
        arguments = _split_top_level_csv(text[6:-1], line)
        return {
            "kind": "tuple",
            "elements": [
                parse_structured_type_0_3(argument, line, depth + 1, edge_scope)
                for argument in arguments
            ],
        }
    if text.startswith("variant<") and text.endswith(">"):
        raw_cases = _split_top_level_csv(text[8:-1], line)
        cases = []
        for raw_case in raw_cases:
            name, separator, case_type = raw_case.partition(":")
            if (
                not separator
                or re.fullmatch(IDENTIFIER, name) is None
                or not case_type
            ):
                raise _error(
                    line,
                    "invalid_type",
                    "variant cases must be declared as name:type",
                )
            cases.append(
                {
                    "name": name,
                    "type": parse_structured_type_0_3(
                        case_type, line, depth + 1, edge_scope
                    ),
                }
            )
        names = [case["name"] for case in cases]
        if names != sorted(set(names)):
            raise _error(
                line,
                "invalid_type",
                "variant cases must be unique and sorted",
            )
        return {"kind": "variant", "cases": cases}
    return parse_bounded_type_0_3(text, line)


def _parameters(text: str, line: int) -> list[tuple[str, str, dict[str, Any]]]:
    result = []
    for raw in _split_top_level_csv(text, line):
        match = PARAMETER.fullmatch(raw)
        if match is None:
            raise _error(line, "invalid_parameter", "parameter must be name:type")
        name, type_text = match.groups()
        result.append((name, type_text, parse_structured_type_0_3(type_text, line)))
    if [item[0] for item in result] != sorted({item[0] for item in result}):
        raise _error(line, "noncanonical_parameters", "parameters must be unique and sorted")
    return result


def _arguments(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def compile_g_structured_0_3(source: str) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
    try: expanded, definitions = alias_ext.expand(source)
    except alias_ext.AliasError as error: raise _error(error.line, "alias_error", str(error)) from error
    for _, line, resolved, _ in definitions: parse_structured_type_0_3(resolved, line)
    lines = _lines(expanded)
    if len(lines) < 7 or lines[0][1] != "ailig 0.3":
        raise _error(lines[0][0] if lines else 1, "invalid_header", "expected 'ailig 0.3'")
    if not lines[1][1].startswith("module ") or re.fullmatch(IDENTIFIER, lines[1][1][7:]) is None:
        raise _error(lines[1][0], "invalid_module", "expected a valid module declaration")
    if lines[2][1] != "profile pure":
        raise _error(lines[2][0], "unsupported_profile", "structured frontend requires profile pure")
    module = lines[1][1][7:]
    sections = []
    index = 3
    while index < len(lines):
        number, text = lines[index]
        header = FUNCTION.fullmatch(text)
        if header is None:
            raise _error(number, "invalid_function", "expected function declaration")
        end = index + 1
        while end < len(lines) and lines[end][1] != "end":
            end += 1
        if end == len(lines):
            raise _error(number, "missing_end", "function has no end")
        sections.append((number, header, lines[index + 1:end]))
        index = end + 1
    names = [item[1].group(2) for item in sections]
    if names != sorted(set(names)):
        raise _error(sections[0][0], "noncanonical_functions", "functions must be unique and sorted")

    parsed: dict[str, Any] = {}
    nodes: dict[str, dict[str, Any]] = {}

    def remember(node: dict[str, Any]) -> None:
        nodes[json.dumps(node, sort_keys=True, separators=(",", ":"))] = node

    for line, header, content in sections:
        export, name, raw_params, result_text = header.groups()
        params = _parameters(raw_params, line)
        result = parse_structured_type_0_3(result_text, line)
        for _, _, node in params:
            remember(node)
        remember(result)
        blocks = []
        cursor = 0
        while cursor < len(content):
            block_line, block_text = content[cursor]
            block_match = BLOCK.fullmatch(block_text)
            if block_match is None:
                raise _error(block_line, "invalid_block", "expected block declaration")
            block_name, raw_block_params = block_match.groups()
            block_params = _parameters(raw_block_params, block_line)
            for _, _, node in block_params:
                remember(node)
            cursor += 1
            statements = []
            while cursor < len(content) and BLOCK.fullmatch(content[cursor][1]) is None:
                statements.append(content[cursor])
                cursor += 1
            if not statements:
                raise _error(block_line, "empty_block", "block requires a terminator")
            for statement_line, statement in statements[:-1]:
                declaration = LET.fullmatch(statement)
                if declaration is None:
                    raise _error(statement_line, "invalid_statement", "expected let before terminator")
                remember(parse_structured_type_0_3(declaration.group(2), statement_line))
            blocks.append((block_line, block_name, block_params, statements))
        parsed[name] = (export is not None, params, result_text, result, blocks)

    descriptors = [build_language_type_descriptor_0_3("pure", node) for node in nodes.values()]
    identities = {
        json.dumps(item["type"], sort_keys=True, separators=(",", ":")): item["type_sha256"]
        for item in descriptors
    }
    signatures = {}
    for name, (_, params, _, result, _) in parsed.items():
        node = {
            "kind": "function",
            "parameters": [item[2] for item in params],
            "result": result,
            "effects": [],
            "abi": "ailig",
        }
        descriptor = build_language_type_descriptor_0_3("pure", node)
        descriptors.append(descriptor)
        signatures[name] = descriptor
    descriptors = list({item["type_sha256"]: item for item in descriptors}.values())
    interface = build_typed_module_interface_0_3(
        module,
        "pure",
        sorted(descriptors, key=lambda item: item["type_sha256"]),
        [
            {
                "name": name,
                "type_sha256": signatures[name]["type_sha256"],
                "export": parsed[name][0],
            }
            for name in names
        ],
    )

    def type_id(text: str, line: int) -> str:
        node = parse_structured_type_0_3(text, line)
        return identities[json.dumps(node, sort_keys=True, separators=(",", ":"))]

    bodies = {}
    for name in names:
        _, _, result_text, _, raw_blocks = parsed[name]
        blocks = []
        for block_line, block_name, params, statements in raw_blocks:
            wire_names = cir_parameter_names(params, statements)
            available = {item[0]: (item[1], f"param:{wire_names[item[0]]}") for item in params}
            operations = []
            for statement_line, statement in statements[:-1]:
                declaration = LET.fullmatch(statement)
                assert declaration is not None
                value_name, output_type, expression = declaration.groups()
                if value_name in available:
                    raise _error(statement_line, "duplicate_value", f"duplicate value {value_name}")
                tokens = expression.split()
                opcode = tokens[0] if tokens else ""
                args = tokens[1:]
                callee = None
                table = None
                selector: str | int | None = None
                literal: Any | None = None
                if expression.startswith(('f32bits"','f64bits"','f32dec"','f64dec"')) and expression.endswith('"'):
                    kind=expression[:3]
                    if output_type!=kind:raise _error(statement_line,'invalid_float_literal_type','floating width mismatch')
                    literal={'bits':float_ext.fp.from_decimal(int(kind[1:]),expression[7:-1]) if expression[3:6]=='dec' else expression[8:-1]};float_ext.validate_value(literal,{'name':kind})
                    opcode='const.'+kind;args=[];ports=['literal']
                elif expression.startswith('char"') and expression.endswith('"'):
                    try:
                        literal = json.loads(expression[4:])
                        validate_char_value_0_3(literal)
                    except Exception as error:
                        raise _error(
                            statement_line,
                            "invalid_char_literal",
                            "char literal must encode exactly one Unicode scalar value",
                        ) from error
                    if output_type != "char":
                        raise _error(statement_line, "invalid_char_literal_type", "char literal requires char output type")
                    opcode = "const.char"
                    args = []
                    ports = ["literal"]
                elif expression.startswith('bytes"') and expression.endswith('"'):
                    opcode = "const.bytes"
                    literal = {"bytes": expression[6:-1]}
                    args = []
                    ports = ["literal"]
                elif expression.startswith('"'):
                    try:
                        literal = json.loads(expression)
                    except Exception as error:
                        raise _error(statement_line, "invalid_string_literal", "string literal must be valid JSON") from error
                    if not isinstance(literal, str):
                        raise _error(statement_line, "invalid_string_literal", "literal must decode to string")
                    opcode = "const.string"
                    args = []
                    ports = ["literal"]
                elif expression in {"true", "false"}:
                    opcode = "const.bool"
                    literal = expression == "true"
                    args = []
                    ports = ["literal"]
                elif INTEGER_LIKE.fullmatch(expression):
                    if INTEGER_LITERAL.fullmatch(expression) is None:
                        raise _error(statement_line,"invalid_integer_literal","integer literal must use canonical decimal spelling")
                    if output_type not in INTEGER_BOUNDS:
                        raise _error(
                            statement_line,
                            "invalid_integer_literal_type",
                            f"integer literal requires an integer output type, got {output_type}",
                        )
                    opcode = f"const.{output_type}"
                    literal = int(expression)
                    args = []
                    ports = ["literal"]
                elif opcode in graph_ext.OPERATIONS:
                    ports = graph_ext.PORTS[opcode]
                    if len(args) != len(ports): raise _error(statement_line,"invalid_graph_operation","graph argument count differs")
                elif opcode == "call.table":
                    if len(args)<2: raise _error(statement_line,"invalid_call","call.table requires targets and selector")
                    table=args.pop(0).split(",")
                    ports=["selector"]+[f"arg{i:04d}" for i in range(len(args)-1)]
                elif opcode == "call":
                    if len(args) < 1:
                        raise _error(statement_line, "invalid_call", "call requires callee")
                    callee, args = args[0], args[1:]
                    opcode = "call.pure"
                    if callee not in signatures:
                        raise _error(statement_line, "unknown_callee", f"unknown callee {callee}")
                    ports = [f"arg{index:04d}" for index in range(len(args))]
                elif opcode == "array.make":
                    expected = parse_structured_type_0_3(
                        output_type, statement_line
                    )
                    if (
                        expected.get("kind") != "array"
                        or len(args) != expected["length"]
                    ):
                        raise _error(
                            statement_line,
                            "invalid_expression",
                            "array.make arguments must match output array length",
                        )
                    ports = [
                        f"item{index:04d}" for index in range(len(args))
                    ]
                elif opcode == "record.make":
                    expected = parse_structured_type_0_3(
                        output_type, statement_line
                    )
                    fields = expected.get("fields", [])
                    if (
                        expected.get("kind") != "record"
                        or len(args) != len(fields)
                    ):
                        raise _error(
                            statement_line,
                            "invalid_expression",
                            "record.make arguments must match output record fields",
                        )
                    ports = [field["name"] for field in fields]
                elif opcode == "array.get":
                    if len(args) != 2 or not args[0].isdigit():
                        raise _error(
                            statement_line,
                            "invalid_expression",
                            "array.get requires an index and array value",
                        )
                    selector = int(args[0])
                    args = args[1:]
                    ports = ["value"]
                elif opcode == "record.get":
                    if (
                        len(args) != 2
                        or re.fullmatch(IDENTIFIER, args[0]) is None
                    ):
                        raise _error(
                            statement_line,
                            "invalid_expression",
                            "record.get requires a field and record value",
                        )
                    selector = args[0]
                    args = args[1:]
                    ports = ["value"]
                elif opcode == "tuple.make":
                    expected = parse_structured_type_0_3(
                        output_type, statement_line
                    )
                    if (
                        expected.get("kind") != "tuple"
                        or len(args) != len(expected["elements"])
                    ):
                        raise _error(
                            statement_line,
                            "invalid_expression",
                            "tuple.make arguments must match output tuple",
                        )
                    ports = [
                        f"item{index:04d}" for index in range(len(args))
                    ]
                elif opcode == "tuple.get":
                    if len(args) != 2 or not args[0].isdigit():
                        raise _error(
                            statement_line,
                            "invalid_expression",
                            "tuple.get requires an index and tuple value",
                        )
                    selector = int(args[0])
                    args = args[1:]
                    ports = ["value"]
                elif opcode in {
                    "variant.make",
                    "variant.is-case",
                    "variant.case-value",
                }:
                    if (
                        len(args) != 2
                        or re.fullmatch(IDENTIFIER, args[0]) is None
                    ):
                        raise _error(
                            statement_line,
                            "invalid_expression",
                            f"{opcode} requires a case and value",
                        )
                    selector = args[0]
                    args = args[1:]
                    ports = [
                        "payload" if opcode == "variant.make" else "value"
                    ]
                else:
                    arity = {
                        "bytes.length": 1,
                        "string.byte-length": 1,
                        "bool.not": 1,
                        "char.to-u32": 1,
                        "char.from-u32": 1,
                        "result.is-ok": 1,
                        "result.ok-value": 1,
                        "result.error-value": 1,
                        "result.ok": 1,
                        "result.error": 1,
                        "option.none": 0,
                        "option.some": 1,
                        "option.is-some": 1,
                        "option.some-value": 1,
                        "bytes.eq": 2,
                        "string.eq": 2,
                        "bytes.concat": 2,
                        "string.concat": 2,
                        "bool.and": 2,
                        "bool.or": 2,
                        "char.eq": 2,
                        "char.lt": 2,
                        "char.le": 2,
                        "char.gt": 2,
                        "char.ge": 2,
                        "value.select": 3,
                    }.get(opcode)
                    if opcode in INTEGER_ARITHMETIC_OPCODES | INTEGER_COMPARISON_OPCODES:
                        arity = 2
                    if opcode in float_ext.OPERATIONS:arity=1 if float_ext.unary(opcode.rsplit('.',1)[1]) else 2
                    if opcode in int_ext.OPERATIONS:arity=len(int_ext.types(opcode)[0])
                    if arity is None or len(args) != arity:
                        raise _error(statement_line, "invalid_expression", f"unsupported expression {expression}")
                    if opcode in {"result.ok", "result.error", "option.some"}:
                        ports = ["payload"]
                    elif arity == 0:
                        ports = []
                    elif arity == 1:
                        ports = ["value"]
                    elif arity == 2:
                        ports = ["left", "right"]
                    else:
                        ports = ["condition", "if_true", "if_false"]
                if literal is not None:
                    inputs = [{"name": "literal", "type_sha256": type_id(output_type, statement_line), "literal": literal}]
                else:
                    inputs = []
                    for port, arg in zip(ports, args, strict=True):
                        if arg not in available:
                            raise _error(statement_line, "unknown_value", f"unknown value {arg}")
                        arg_type, source_ref = available[arg]
                        inputs.append(
                            {
                                "name": port,
                                "type_sha256": type_id(arg_type, statement_line),
                                "source": source_ref,
                            }
                        )
                operation = {
                    "id": value_name,
                    "op": opcode,
                    "inputs": sorted(inputs, key=lambda item: item["name"]),
                    "outputs": [{"name": "value", "type_sha256": type_id(output_type, statement_line)}],
                    "effects": [],
                }
                if callee is not None:
                    operation["callee"] = callee
                if table is not None: operation["callees"] = table
                if selector is not None:
                    operation["selector"] = selector
                operations.append(operation)
                available[value_name] = (output_type, f"{value_name}:value")

            term_line, term = statements[-1]

            def edge(value: str) -> dict[str, str]:
                if value not in available:
                    raise _error(term_line, "unknown_value", f"unknown value {value}")
                text, ref = available[value]
                return {"type_sha256": type_id(text, term_line), "source": ref}

            if term.startswith("return "):
                value = term[7:].strip()
                terminator = {"kind": "return", "value": edge(value)}
                if available[value][0] != result_text:
                    raise _error(term_line, "return_type_mismatch", "return type differs from function")
            elif (match := JUMP.fullmatch(term)) is not None:
                target, raw = match.groups()
                terminator = {
                    "kind": "jump",
                    "target": target,
                    "arguments": [edge(arg) for arg in _arguments(raw)],
                }
            elif (match := BRANCH.fullmatch(term)) is not None:
                condition, true_target, true_raw, false_target, false_raw = match.groups()
                terminator = {
                    "kind": "branch",
                    "condition": edge(condition),
                    "true_target": true_target,
                    "true_arguments": [edge(arg) for arg in _arguments(true_raw)],
                    "false_target": false_target,
                    "false_arguments": [edge(arg) for arg in _arguments(false_raw)],
                }
            else:
                raise _error(term_line, "invalid_terminator", "expected return, jump, or branch")
            blocks.append(
                {
                    "name": block_name,
                    "parameters": [
                        {"name": wire_names[item[0]], "type_sha256": type_id(item[1], block_line)}
                        for item in params
                    ],
                    "operations": operations,
                    "terminator": terminator,
                }
            )
        try:
            bodies[name] = build_structured_function_body_0_3(
                interface, name, "entry", sorted(blocks, key=lambda item: item["name"])
            )
        except Exception as error:
            raise _error(sections[names.index(name)][0], "invalid_semantics", str(error)) from error
    try:
        linked = build_structured_linked_module_0_3(
            interface, bodies, [name for name in names if parsed[name][0]]
        )
    except ValidationError as error:
        raise _error(sections[0][0], "invalid_semantics", str(error)) from error
    return interface, bodies, linked


def format_g_structured_0_3(source: str) -> str:
    compile_g_structured_0_3(source)
    expanded, definitions = alias_ext.expand(source)
    lines = _lines(expanded)
    output = ["ailig 0.3", lines[1][1], "profile pure"] + alias_ext.declarations(definitions)
    for _, text in lines[3:]:
        if text == "end":
            output.append(text)
        elif FUNCTION.fullmatch(text):
            output.append(text)
        elif BLOCK.fullmatch(text):
            output.append(f"  {text}")
        else:
            output.append(f"    {text}")
    formatted = "\n".join(output) + "\n"
    return alias_ext.compact(source) if definitions and len(formatted.encode("utf-8"))>1048576 else formatted
