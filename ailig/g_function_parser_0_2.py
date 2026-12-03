"""Bootstrap AILIG-G 0.2 frontend for typed pure functions."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from ailig.cir_0_2 import INPUT_NAMES
from ailig.function_module_0_2 import encode_function_module_0_2
from ailig.g_parser import GSyntaxError, ID, INTEGER_RANGES, _fail
from ailig.registry import OPERATIONS, operation_rule
from ailig.semantic_ir import (
    Literal, Operation, Port, SemanticFunction, SemanticFunctionModule,
    SemanticParameter,
)


FUNCTION = re.compile(
    r"(export )?fn ([a-z][a-z0-9._-]{0,95})\((.*)\) -> (i32|i64|bool)"
)
PARAMETER = re.compile(r"([a-z][a-z0-9._-]{0,95}):(i32|i64|bool)")


def _error(line: tuple[int, int, str], message: str, code: str) -> GSyntaxError:
    return _fail(
        line[0], message, code, column=line[1],
        end_column=line[1] + len(line[2]),
    )


def _parameters(line: tuple[int, int, str], raw: str) -> tuple[SemanticParameter, ...]:
    result: list[SemanticParameter] = []
    if raw.strip():
        for item in raw.split(","):
            match = PARAMETER.fullmatch(item.strip())
            if match is None:
                raise _error(line, "invalid function parameter", "invalid_parameter")
            result.append(SemanticParameter(*match.groups()))
    if [item.name for item in result] != sorted({item.name for item in result}):
        raise _error(
            line, "parameters must be unique and sorted", "noncanonical_parameters"
        )
    return tuple(result)


def _compile_function(
    header_line: tuple[int, int, str],
    body_lines: list[tuple[int, int, str]],
    signatures: dict[str, tuple[tuple[SemanticParameter, ...], str]],
) -> SemanticFunction:
    match = FUNCTION.fullmatch(header_line[2])
    if match is None:
        raise _error(header_line, "invalid function declaration", "invalid_function")
    export_marker, name, raw_parameters, result_type = match.groups()
    parameters = _parameters(header_line, raw_parameters)
    values: dict[str, tuple[str, str]] = {
        item.name: (item.value_type, f"param:{item.name}") for item in parameters
    }
    operations: list[Operation] = []
    returned = False
    for line_number, column, text in body_lines:
        line = (line_number, column, text)
        if text.startswith("let "):
            if returned:
                raise _error(line, "statement after return", "statement_after_return")
            declaration = re.fullmatch(
                r"let ([a-z][a-z0-9._-]{0,95}):(i32|i64|bool) = (.+)", text
            )
            if declaration is None:
                raise _error(line, "invalid let statement", "invalid_declaration")
            value_name, value_type, expression = declaration.groups()
            if value_name in values:
                raise _error(line, f"duplicate value {value_name}", "duplicate_value")
            tokens = expression.split()
            if len(tokens) == 1 and (
                tokens[0] in {"true", "false"} or re.fullmatch(r"-?[0-9]+", tokens[0])
            ):
                literal: Any = (
                    tokens[0] == "true"
                    if tokens[0] in {"true", "false"}
                    else int(tokens[0])
                )
                opcode = "const.bool" if isinstance(literal, bool) else "const.int"
                if (opcode == "const.bool") != (value_type == "bool"):
                    raise _error(line, "literal does not match declared type", "literal_type_mismatch")
                if value_type in INTEGER_RANGES and not (
                    INTEGER_RANGES[value_type][0] <= literal <= INTEGER_RANGES[value_type][1]
                ):
                    raise _error(line, f"literal outside {value_type} range", "literal_out_of_range")
                operation = Operation(
                    value_name, opcode, (),
                    (Port(value_name, value_type, literal=Literal(literal)),),
                )
            elif tokens and tokens[0] == "call":
                if len(tokens) < 2 or tokens[1] not in signatures:
                    raise _error(line, "unknown call target", "unknown_callee")
                callee = tokens[1]
                callee_parameters, callee_result = signatures[callee]
                arguments = tokens[2:]
                if len(arguments) != len(callee_parameters):
                    raise _error(line, f"call {callee} has wrong arity", "wrong_arity")
                ports = []
                for parameter, argument in zip(callee_parameters, arguments, strict=True):
                    if argument not in values or values[argument][0] != parameter.value_type:
                        raise _error(line, f"argument {argument} differs from {callee}", "call_type_mismatch")
                    ports.append(Port(parameter.name, parameter.value_type, source=values[argument][1]))
                if value_type != callee_result:
                    raise _error(line, "call result differs from declaration", "call_type_mismatch")
                operation = Operation(
                    value_name, "call.pure", tuple(ports),
                    (Port(value_name, value_type),), callee=callee,
                )
            else:
                opcode, *arguments = tokens
                if opcode not in OPERATIONS:
                    raise _error(line, f"unsupported expression {opcode}", "unknown_operation")
                arities = {"binary_same_integer": 2, "binary_integer_compare": 2, "select": 3}
                rule = operation_rule(opcode)
                if rule not in arities or len(arguments) != arities[rule]:
                    raise _error(line, f"invalid arguments for {opcode}", "wrong_arity")
                ports = []
                for port_name, argument in zip(INPUT_NAMES[opcode], arguments, strict=True):
                    if argument not in values:
                        raise _error(line, f"unknown value {argument}", "unknown_value")
                    argument_type, producer = values[argument]
                    ports.append(Port(port_name, argument_type, source=producer))
                operation = Operation(
                    value_name, opcode, tuple(ports), (Port(value_name, value_type),)
                )
            operations.append(operation)
            values[value_name] = (value_type, value_name)
        elif text.startswith("return "):
            returned_name = text[7:].strip()
            if returned or returned_name not in values:
                raise _error(line, "invalid return", "invalid_return")
            value_type, producer = values[returned_name]
            if value_type != result_type:
                raise _error(line, "return type differs from function", "return_type_mismatch")
            operations.append(Operation(
                "return", "result.return",
                (Port("value", value_type, source=producer),), (),
            ))
            returned = True
        else:
            raise _error(line, "unknown statement", "unknown_statement")
    if not returned:
        raise _error(header_line, "missing return", "missing_return")
    return SemanticFunction(
        name, export_marker is not None, parameters, result_type, tuple(operations)
    )


def compile_g_function_semantic_0_2(source: str) -> SemanticFunctionModule:
    lines = []
    for number, raw in enumerate(source.splitlines(), 1):
        text = raw.strip()
        if text and not raw.lstrip().startswith("#"):
            lines.append((number, len(raw) - len(raw.lstrip()) + 1, text))
    first = lines[0] if lines else (1, 1, "")
    if len(lines) < 6 or first[2] != "ailig 0.2":
        raise _error(first, "expected 'ailig 0.2'", "invalid_header")
    if not lines[1][2].startswith("module "):
        raise _error(lines[1], "expected module declaration", "missing_module")
    module_id = lines[1][2][7:].strip()
    if not ID.fullmatch(module_id):
        raise _error(lines[1], "invalid module identifier", "invalid_identifier")
    if lines[2][2] != "profile pure":
        raise _error(lines[2], "expected 'profile pure'", "unsupported_profile")

    sections: list[tuple[tuple[int, int, str], list[tuple[int, int, str]]]] = []
    index = 3
    while index < len(lines):
        header = lines[index]
        if FUNCTION.fullmatch(header[2]) is None:
            raise _error(header, "invalid function declaration", "invalid_function")
        end = index + 1
        while end < len(lines) and lines[end][2] != "end":
            end += 1
        if end == len(lines):
            raise _error(header, "missing function end", "missing_end")
        sections.append((header, lines[index + 1:end]))
        index = end + 1
    signatures: dict[str, tuple[tuple[SemanticParameter, ...], str]] = {}
    for header, _ in sections:
        match = FUNCTION.fullmatch(header[2])
        assert match is not None
        _, name, raw_parameters, result_type = match.groups()
        if name in signatures:
            raise _error(header, f"duplicate function {name}", "duplicate_function")
        signatures[name] = (_parameters(header, raw_parameters), result_type)
    if list(signatures) != sorted(signatures):
        raise _error(sections[0][0], "functions must be sorted", "noncanonical_functions")
    functions = tuple(
        _compile_function(header, body, signatures) for header, body in sections
    )
    try:
        return SemanticFunctionModule(module_id, functions).validate()
    except ValueError as error:
        raise _error(sections[0][0], str(error), "semantic_error") from error


def compile_g_function_0_2(source: str) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    return encode_function_module_0_2(compile_g_function_semantic_0_2(source))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile functional AILIG-G 0.2 to typed CIR")
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        from ailig.g_function_source_map_0_2 import (
            compile_g_function_with_source_map_0_2,
        )

        interface, bodies, source_map = compile_g_function_with_source_map_0_2(
            args.path.read_text(encoding="utf-8"),
            source_name=args.path.as_posix(),
        )
    except GSyntaxError as error:
        print(json.dumps(error.as_dict(), sort_keys=True), file=sys.stderr)
        return 2
    except OSError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(
        {"interface": interface, "bodies": bodies, "source_map": source_map},
        indent=2, sort_keys=True,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
