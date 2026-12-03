"""Strict bootstrap compiler from the minimal human AILIG-G form to AILIG-CIR."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from ailig.registry import OPERATIONS, operation_rule
from ailig.cir_0_1 import encode_0_1
from ailig.cir_0_2 import encode_0_2
from ailig.dual_compilation_bundle_0_2 import build_dual_compilation_bundle
from ailig.semantic_ir import Literal, Operation, Port, SemanticModule
from ailig.validator import ValidationError, canonical_hash


ID = re.compile(r"^[a-z][a-z0-9._-]{0,95}$")
INTEGER_RANGES = {"i32": (-(2**31), 2**31 - 1), "i64": (-(2**63), 2**63 - 1)}


class GSyntaxError(ValueError):
    def __init__(self, line: int, message: str, code: str = "syntax_error", *, column: int | None = None, end_column: int | None = None):
        self.line = line
        self.column = column
        self.end_column = end_column
        self.code = code
        self.message = message
        super().__init__(f"line {line}: {message}")

    def as_dict(self) -> dict[str, Any]:
        result = {"schema": "ailig.diagnostic/0.1", "phase": "g-parse", "code": self.code, "line": self.line, "message": self.message}
        if self.column is not None:
            result["column"] = self.column
        if self.end_column is not None:
            result["end_column"] = self.end_column
        return result


def _fail(line: int, message: str, code: str, *, column: int, end_column: int) -> GSyntaxError:
    return GSyntaxError(line, message, code, column=column, end_column=end_column)


def compile_g_semantic(source: str, *, _source_map: list[dict[str, Any]] | None = None) -> SemanticModule:
    lines = []
    for number, raw in enumerate(source.splitlines(), 1):
        text = raw.strip()
        if text and not raw.lstrip().startswith("#"):
            column = len(raw) - len(raw.lstrip()) + 1
            lines.append((number, column, text))
    first = lines[0] if lines else (1, 1, "")
    if len(lines) < 4 or lines[0][2] != "ailig 0.1":
        raise _fail(first[0], "expected 'ailig 0.1'", "invalid_header", column=first[1], end_column=first[1] + len(first[2]))
    if not lines[1][2].startswith("module "):
        raise _fail(lines[1][0], "expected module declaration", "missing_module", column=lines[1][1], end_column=lines[1][1] + len(lines[1][2]))
    module_id = lines[1][2][7:].strip()
    if not ID.fullmatch(module_id):
        raise _fail(lines[1][0], "invalid module identifier", "invalid_identifier", column=lines[1][1], end_column=lines[1][1] + len(lines[1][2]))
    if lines[2][2] != "profile pure":
        raise _fail(lines[2][0], "bootstrap AILIG-G accepts only 'profile pure'", "unsupported_profile", column=lines[2][1], end_column=lines[2][1] + len(lines[2][2]))

    values: dict[str, tuple[str, str]] = {}
    operations: list[Operation] = []
    returned = False
    for line_number, column, text in lines[3:]:
        end_column = column + len(text)
        if text.startswith("let "):
            if returned:
                raise _fail(line_number, "statement after return", "statement_after_return", column=column, end_column=end_column)
            match = re.fullmatch(r"let ([a-z][a-z0-9._-]{0,95}):(i32|i64|bool) = (.+)", text)
            if not match:
                raise _fail(line_number, "invalid let statement", "invalid_declaration", column=column, end_column=end_column)
            name, value_type, expression = match.groups()
            expression_column = column + text.index(expression)
            expression_end = expression_column + len(expression)
            if name in values:
                raise _fail(line_number, f"duplicate value {name}", "duplicate_value", column=column, end_column=end_column)
            tokens = expression.split()
            if len(tokens) == 1 and (tokens[0] in {"true", "false"} or re.fullmatch(r"-?[0-9]+", tokens[0])):
                literal: Any = tokens[0] == "true" if tokens[0] in {"true", "false"} else int(tokens[0])
                op = "const.bool" if isinstance(literal, bool) else "const.int"
                if (op == "const.bool") != (value_type == "bool"):
                    raise _fail(line_number, "literal does not match declared type", "literal_type_mismatch", column=expression_column, end_column=expression_end)
                if value_type in INTEGER_RANGES and not INTEGER_RANGES[value_type][0] <= literal <= INTEGER_RANGES[value_type][1]:
                    raise _fail(line_number, f"literal outside {value_type} range", "literal_out_of_range", column=expression_column, end_column=expression_end)
                inputs: list[Port] = []
                output = Port(name, value_type, literal=Literal(literal))
            else:
                op, *arguments = tokens
                if op not in OPERATIONS:
                    raise _fail(line_number, f"unsupported expression {op}", "unknown_operation", column=expression_column, end_column=expression_end)
                rule = operation_rule(op)
                arities = {"binary_same_integer": 2, "binary_integer_compare": 2, "select": 3}
                if rule not in arities:
                    raise _fail(line_number, f"operation {op} is not a pure value expression", "operation_not_pure_expression", column=expression_column, end_column=expression_end)
                expected_arity = arities[rule]
                if len(arguments) != expected_arity:
                    raise _fail(line_number, f"{op} expects {expected_arity} arguments", "wrong_arity", column=expression_column, end_column=expression_end)
                inputs = []
                for argument in arguments:
                    if argument not in values:
                        raise _fail(line_number, f"unknown value {argument}", "unknown_value", column=expression_column, end_column=expression_end)
                    argument_type, producer = values[argument]
                    inputs.append(Port(argument, argument_type, source=producer))
                output = Port(name, value_type)
            operations.append(Operation(name, op, tuple(inputs), (output,)))
            if _source_map is not None:
                _source_map.append({
                    "operation_id": name,
                    "statement": {"line": line_number, "column": column, "end_column": end_column},
                    "expression": {"line": line_number, "column": expression_column, "end_column": expression_end},
                })
            values[name] = (value_type, name)
        elif text.startswith("return "):
            if returned:
                raise _fail(line_number, "duplicate return", "duplicate_return", column=column, end_column=end_column)
            name = text[7:].strip()
            if name not in values:
                raise _fail(line_number, f"unknown return value {name}", "unknown_value", column=column, end_column=end_column)
            value_type, producer = values[name]
            operations.append(Operation("return", "result.return", (Port(name, value_type, source=producer),), ()))
            if _source_map is not None:
                _source_map.append({"operation_id": "return", "statement": {"line": line_number, "column": column, "end_column": end_column}})
            returned = True
        else:
            raise _fail(line_number, "unknown statement", "unknown_statement", column=column, end_column=end_column)
    if not returned:
        raise _fail(lines[-1][0], "missing return", "missing_return", column=lines[-1][1], end_column=lines[-1][1] + len(lines[-1][2]))
    return SemanticModule(module_id, ("return",), tuple(operations)).validate()


def compile_g(source: str, *, source_name: str = "inline", _source_map: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return encode_0_1(compile_g_semantic(source, _source_map=_source_map), source_name=source_name)


def compile_g_0_2(source: str) -> tuple[dict[str, Any], dict[str, Any]]:
    return encode_0_2(compile_g_semantic(source))


def compile_g_with_source_map(source: str, *, source_name: str = "inline") -> tuple[dict[str, Any], dict[str, Any]]:
    operations: list[dict[str, Any]] = []
    module = compile_g(source, source_name=source_name, _source_map=operations)
    return module, {
        "schema": "ailig.source-map/0.1",
        "source": source_name,
        "module_sha256": canonical_hash(module),
        "operations": operations,
    }


def compile_g_bundle(source: str, *, source_name: str = "inline") -> dict[str, Any]:
    module, source_map = compile_g_with_source_map(source, source_name=source_name)
    manifest = {
        "schema": "ailig.bundle-manifest/0.1",
        "module_sha256": canonical_hash(module),
        "source_map_sha256": canonical_hash(source_map),
    }
    return {
        "schema": "ailig.compilation-bundle/0.1",
        "module": module,
        "source_map": source_map,
        "manifest": manifest,
        "bundle_sha256": canonical_hash(manifest),
    }


def compile_g_dual_bundle(source: str, *, source_name: str = "inline") -> dict[str, Any]:
    lowered: list[dict[str, Any]] = []
    semantic = compile_g_semantic(source, _source_map=lowered)
    legacy = encode_0_1(semantic, source_name=source_name)
    interface, body = encode_0_2(semantic)
    source_map = {
        "schema": "ailig.source-map/0.1",
        "source": source_name,
        "module_sha256": canonical_hash(legacy),
        "operations": lowered,
    }
    return build_dual_compilation_bundle(legacy, interface, body, source_map)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile minimal AILIG-G to canonical CIR JSON")
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        module = compile_g(args.path.read_text(encoding="utf-8"), source_name=args.path.as_posix())
    except GSyntaxError as error:
        print(json.dumps(error.as_dict(), ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 2
    except ValidationError as error:
        diagnostic = {"schema": "ailig.diagnostic/0.1", "phase": "cir-validation", "code": "validation_error", "path": error.path, "message": error.message}
        print(json.dumps(diagnostic, ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 2
    except OSError as error:
        diagnostic = {"schema": "ailig.diagnostic/0.1", "phase": "source-read", "code": "io_error", "message": str(error)}
        print(json.dumps(diagnostic, ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(module, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
