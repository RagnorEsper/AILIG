"""Deterministic multi-source AILIG-G 0.2 module resolution."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any, Mapping

from ailig.function_module_0_2 import encode_function_module_0_2
from ailig.g_function_parser_0_2 import FUNCTION, _compile_function, _error, _parameters
from ailig.g_parser import ID
from ailig.semantic_ir import Operation, SemanticFunction, SemanticFunctionModule
from ailig.validator import ValidationError, canonical_hash


IMPORT = re.compile(
    r"import ([a-z][a-z0-9._-]{0,95})::([a-z][a-z0-9._-]{0,95}) as "
    r"([a-z][a-z0-9_-]{0,63})"
)


@dataclass(frozen=True)
class _Import:
    module: str
    function: str
    alias: str


@dataclass(frozen=True)
class _ParsedModule:
    module: str
    imports: tuple[_Import, ...]
    sections: tuple[tuple[tuple[int, int, str], tuple[tuple[int, int, str], ...]], ...]
    signatures: Mapping[str, tuple[tuple[Any, ...], str]]
    exports: frozenset[str]


@dataclass(frozen=True)
class CompiledModuleSet02:
    semantic: SemanticFunctionModule
    symbols: Mapping[str, str]

    def encode(self) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, str]]:
        interface, bodies = encode_function_module_0_2(self.semantic)
        return interface, bodies, dict(self.symbols)


def _symbol(module: str, function: str) -> str:
    digest = hashlib.sha256(f"{module}\0{function}".encode("utf-8")).hexdigest()
    return f"f-{digest}"


def _parse(source: str) -> _ParsedModule:
    lines: list[tuple[int, int, str]] = []
    for number, raw in enumerate(source.splitlines(), 1):
        text = raw.strip()
        if text and not raw.lstrip().startswith("#"):
            lines.append((number, len(raw) - len(raw.lstrip()) + 1, text))
    first = lines[0] if lines else (1, 1, "")
    if len(lines) < 6 or first[2] != "ailig 0.2":
        raise _error(first, "expected 'ailig 0.2'", "invalid_header")
    if not lines[1][2].startswith("module "):
        raise _error(lines[1], "expected module declaration", "missing_module")
    module = lines[1][2][7:].strip()
    if not ID.fullmatch(module):
        raise _error(lines[1], "invalid module identifier", "invalid_identifier")
    index = 2
    imports: list[_Import] = []
    while index < len(lines) and lines[index][2].startswith("import "):
        match = IMPORT.fullmatch(lines[index][2])
        if match is None:
            raise _error(lines[index], "invalid import declaration", "invalid_import")
        imports.append(_Import(*match.groups()))
        index += 1
    aliases = [item.alias for item in imports]
    if aliases != sorted(set(aliases)):
        line = lines[2] if imports else lines[index]
        raise _error(line, "imports must have unique sorted aliases", "noncanonical_imports")
    if index >= len(lines) or lines[index][2] != "profile pure":
        line = lines[index] if index < len(lines) else lines[-1]
        raise _error(line, "expected 'profile pure'", "unsupported_profile")
    index += 1
    sections: list[tuple[tuple[int, int, str], tuple[tuple[int, int, str], ...]]] = []
    while index < len(lines):
        header = lines[index]
        if FUNCTION.fullmatch(header[2]) is None:
            raise _error(header, "invalid function declaration", "invalid_function")
        end = index + 1
        while end < len(lines) and lines[end][2] != "end":
            end += 1
        if end == len(lines):
            raise _error(header, "missing function end", "missing_end")
        sections.append((header, tuple(lines[index + 1:end])))
        index = end + 1
    if not sections:
        raise _error(lines[-1], "module requires a function", "missing_function")
    signatures: dict[str, tuple[tuple[Any, ...], str]] = {}
    exports: set[str] = set()
    for header, _ in sections:
        match = FUNCTION.fullmatch(header[2])
        assert match is not None
        export_marker, name, raw_parameters, result_type = match.groups()
        if name in signatures:
            raise _error(header, f"duplicate function {name}", "duplicate_function")
        signatures[name] = (_parameters(header, raw_parameters), result_type)
        if export_marker is not None:
            exports.add(name)
    if list(signatures) != sorted(signatures):
        raise _error(sections[0][0], "functions must be sorted", "noncanonical_functions")
    return _ParsedModule(module, tuple(imports), tuple(sections), signatures, frozenset(exports))


def compile_g_module_set_semantic_0_2(
    sources: Mapping[str, str], *, entry_module: str, entrypoint: str
) -> CompiledModuleSet02:
    if not sources:
        raise ValueError("module set must not be empty")
    parsed: dict[str, _ParsedModule] = {}
    for logical_path in sorted(sources):
        module = _parse(sources[logical_path])
        if module.module in parsed:
            raise ValueError(f"duplicate module {module.module}")
        parsed[module.module] = module
    if entry_module not in parsed:
        raise ValueError(f"entry module {entry_module} is missing")
    if entrypoint not in parsed[entry_module].exports:
        raise ValueError("entrypoint must be exported by the entry module")

    edges: dict[str, set[str]] = {module: set() for module in parsed}
    resolved_imports: dict[str, dict[str, tuple[str, str]]] = {}
    for module_id, module in parsed.items():
        aliases: dict[str, tuple[str, str]] = {}
        for item in module.imports:
            target = parsed.get(item.module)
            if target is None or item.function not in target.exports:
                raise ValueError(
                    f"{module_id}: import {item.module}::{item.function} is not exported"
                )
            if item.alias in module.signatures:
                raise ValueError(f"{module_id}: import alias collides with local function")
            aliases[item.alias] = (item.module, item.function)
            edges[module_id].add(item.module)
        resolved_imports[module_id] = aliases

    visiting: set[str] = set()
    visited: set[str] = set()
    def visit(module_id: str) -> None:
        if module_id in visiting:
            raise ValueError("module import graph must be acyclic")
        if module_id in visited:
            return
        visiting.add(module_id)
        for target in sorted(edges[module_id]):
            visit(target)
        visiting.remove(module_id)
        visited.add(module_id)
    for module_id in sorted(parsed):
        visit(module_id)

    symbols = {
        f"{module_id}::{name}": _symbol(module_id, name)
        for module_id, module in parsed.items()
        for name in module.signatures
    }
    functions: list[SemanticFunction] = []
    for module_id in sorted(parsed):
        module = parsed[module_id]
        signatures = dict(module.signatures)
        for alias, (target_module, target_function) in resolved_imports[module_id].items():
            signatures[alias] = parsed[target_module].signatures[target_function]
        callees = {
            name: symbols[f"{module_id}::{name}"] for name in module.signatures
        }
        callees.update({
            alias: symbols[f"{target_module}::{target_function}"]
            for alias, (target_module, target_function) in resolved_imports[module_id].items()
        })
        for header, body in module.sections:
            function = _compile_function(header, list(body), signatures)
            operations = tuple(
                Operation(
                    operation.id,
                    operation.opcode,
                    operation.inputs,
                    operation.outputs,
                    callees[operation.callee] if operation.callee is not None else None,
                )
                for operation in function.operations
            )
            source_name = function.name
            functions.append(SemanticFunction(
                symbols[f"{module_id}::{source_name}"],
                module_id == entry_module and source_name == entrypoint,
                function.parameters,
                function.result_type,
                operations,
            ))
    functions.sort(key=lambda function: function.name)
    identity_input = json.dumps(sorted(parsed), separators=(",", ":"), ensure_ascii=True)
    linked_module_id = "linked-" + hashlib.sha256(identity_input.encode("ascii")).hexdigest()
    semantic = SemanticFunctionModule(linked_module_id, tuple(functions)).validate()
    return CompiledModuleSet02(semantic, dict(sorted(symbols.items())))


def compile_g_module_set_0_2(
    sources: Mapping[str, str], *, entry_module: str, entrypoint: str
) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, str]]:
    return compile_g_module_set_semantic_0_2(
        sources, entry_module=entry_module, entrypoint=entrypoint
    ).encode()


def build_g_module_set_source_map_0_2(
    sources: Mapping[str, str], *, interface: dict[str, Any],
    bodies: Mapping[str, dict[str, Any]], symbols: Mapping[str, str],
) -> dict[str, Any]:
    mapped_sources: list[dict[str, Any]] = []
    for path in sorted(sources):
        source = sources[path]
        parsed = _parse(source)
        functions: list[dict[str, Any]] = []
        for header, body_lines in parsed.sections:
            match = FUNCTION.fullmatch(header[2])
            assert match is not None
            source_function = match.group(2)
            symbol = symbols[f"{parsed.module}::{source_function}"]
            operations = []
            for line_number, column, text in body_lines:
                if text.startswith("let "):
                    operation_id = text[4:].split(":", 1)[0]
                elif text.startswith("return "):
                    operation_id = "return"
                else:
                    continue
                operations.append({
                    "operation_id": operation_id, "line": line_number,
                    "column": column, "end_column": column + len(text),
                })
            functions.append({
                "source_function": source_function,
                "symbol": symbol,
                "body_sha256": bodies[symbol]["body_sha256"],
                "operations": operations,
            })
        mapped_sources.append({
            "path": path,
            "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "functions": functions,
        })
    unsigned = {
        "schema": "ailig.module-set-source-map/0.2",
        "module_sha256": interface["module_sha256"],
        "sources": mapped_sources,
        "read_only": True,
    }
    return validate_g_module_set_source_map_0_2(
        {**unsigned, "source_map_sha256": canonical_hash(unsigned)},
        interface=interface, bodies=bodies, sources=sources,
    )


def validate_g_module_set_source_map_0_2(
    value: Any, *, interface: dict[str, Any],
    bodies: Mapping[str, dict[str, Any]], sources: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "module_sha256", "sources", "read_only", "source_map_sha256",
    }:
        raise ValidationError("$", "invalid module-set source map fields")
    if (
        value["schema"] != "ailig.module-set-source-map/0.2"
        or value["read_only"] is not True
        or value["module_sha256"] != interface["module_sha256"]
    ):
        raise ValidationError("$.module_sha256", "source map differs from interface")
    raw_sources = value["sources"]
    if not isinstance(raw_sources, list) or not raw_sources:
        raise ValidationError("$.sources", "must be a nonempty array")
    paths = [item.get("path") if isinstance(item, dict) else None for item in raw_sources]
    if paths != sorted(set(paths)):
        raise ValidationError("$.sources", "source maps must be sorted and unique")
    seen_symbols: set[str] = set()
    for source_index, item in enumerate(raw_sources):
        path = f"$.sources[{source_index}]"
        if not isinstance(item, dict) or set(item) != {"path", "source_sha256", "functions"}:
            raise ValidationError(path, "invalid mapped source")
        if (
            not isinstance(item["source_sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])
        ):
            raise ValidationError(f"{path}.source_sha256", "invalid source identity")
        if sources is not None and (
            item["path"] not in sources
            or item["source_sha256"]
            != hashlib.sha256(sources[item["path"]].encode("utf-8")).hexdigest()
        ):
            raise ValidationError(f"{path}.source_sha256", "source bytes differ")
        if not isinstance(item["functions"], list) or not item["functions"]:
            raise ValidationError(f"{path}.functions", "must be nonempty")
        source_names: list[str] = []
        for function_index, function in enumerate(item["functions"]):
            function_path = f"{path}.functions[{function_index}]"
            if not isinstance(function, dict) or set(function) != {
                "source_function", "symbol", "body_sha256", "operations"
            }:
                raise ValidationError(function_path, "invalid function source map")
            source_names.append(function["source_function"])
            symbol = function["symbol"]
            if symbol in seen_symbols or symbol not in bodies:
                raise ValidationError(f"{function_path}.symbol", "duplicate or unknown symbol")
            seen_symbols.add(symbol)
            body = bodies[symbol]
            if function["body_sha256"] != body["body_sha256"]:
                raise ValidationError(f"{function_path}.body_sha256", "body identity mismatch")
            operations = function["operations"]
            if not isinstance(operations, list) or [op.get("operation_id") for op in operations] != [
                operation["id"] for operation in body["operations"]
            ]:
                raise ValidationError(f"{function_path}.operations", "operation map mismatch")
            for operation in operations:
                if not isinstance(operation, dict) or set(operation) != {
                    "operation_id", "line", "column", "end_column"
                } or any(
                    isinstance(operation[key], bool)
                    or not isinstance(operation[key], int)
                    or operation[key] < 1
                    for key in ("line", "column", "end_column")
                ) or operation["end_column"] <= operation["column"]:
                    raise ValidationError(f"{function_path}.operations", "invalid source span")
        if source_names != sorted(set(source_names)):
            raise ValidationError(f"{path}.functions", "functions must be sorted and unique")
    expected_symbols = {function["name"] for function in interface["functions"]}
    if seen_symbols != expected_symbols:
        raise ValidationError("$.sources", "source map does not cover the interface")
    unsigned = dict(value)
    del unsigned["source_map_sha256"]
    if value["source_map_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.source_map_sha256", "source map identity mismatch")
    return value
