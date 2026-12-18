"""Hash-bound source maps for human bounded AILIG-G 0.3."""
from __future__ import annotations

import hashlib
from typing import Any

from ailig.memory_json_0_4 import equal
from ailig.g_bounded_parser_0_3 import FUNCTION, LET, compile_g_bounded_0_3
from ailig.validator import canonical_hash
from ailig.source_alias_0_4 import expand


def build_g_bounded_source_map_0_3(
    source: str,
    source_name: str,
    interface: dict[str, Any] | None = None,
    bodies: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if not isinstance(source_name, str) or not source_name or len(source_name.encode("utf-8")) > 4096 or "\\" in source_name:
        raise ValueError("source_name must be a non-empty normalized UTF-8 path")
    compiled_interface, compiled_bodies = compile_g_bounded_0_3(source)
    if interface is not None and interface != compiled_interface:
        raise ValueError("interface differs from source compilation")
    if bodies is not None and bodies != compiled_bodies:
        raise ValueError("bodies differ from source compilation")
    expanded, _ = expand(source)
    syntax_lines = expanded.splitlines()
    entries = []; function = None
    for number, raw in enumerate(source.splitlines(), 1):
        text = syntax_lines[number-1].strip()
        header = FUNCTION.fullmatch(text)
        if header is not None:
            function = header.group(2); continue
        if text == "end":
            function = None; continue
        if function is None or not text or text.startswith("#"):
            continue
        declaration = LET.fullmatch(text)
        operation = declaration.group(1) if declaration is not None else ("return" if text.startswith("return ") else None)
        if operation is not None:
            entries.append({"function": function, "operation": operation, "line": number, "column": len(raw) - len(raw.lstrip()) + 1, "end_column": len(raw) + 1})
    expected = {(name, operation["id"]) for name, body in compiled_bodies.items() for operation in body["operations"]}
    observed = {(entry["function"], entry["operation"]) for entry in entries}
    if observed != expected or len(entries) != len(observed):
        raise ValueError("source map does not cover each operation exactly once")
    unsigned = {
        "schema": "ailig.g-bounded-source-map/0.3",
        "source_name": source_name,
        "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "module_sha256": compiled_interface["module_sha256"],
        "entries": entries,
        "read_only": True,
    }
    return {**unsigned, "source_map_sha256": canonical_hash(unsigned)}


def validate_g_bounded_source_map_0_3(value: Any, source: str) -> dict[str, Any]:
    if not isinstance(value, dict) or not equal(
            build_g_bounded_source_map_0_3(source, value.get("source_name", "")), value):
        raise ValueError("bounded source map mismatch")
    return value
