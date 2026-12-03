"""Canonical AILIG 0.1 type/operation registry loader and schema drift check."""

from __future__ import annotations

import json
import argparse
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = ROOT / "spec" / "OPERATION_REGISTRY_0_1.json"
SCHEMA_PATH = ROOT / "schemas" / "module.schema.json"


def load_registry() -> dict[str, Any]:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    if registry.get("schema") != "ailig.operation-registry/0.1":
        raise ValueError("unsupported operation registry schema")
    if len(registry["value_types"]) != len(set(registry["value_types"])):
        raise ValueError("duplicate value type in operation registry")
    if not registry["operations"]:
        raise ValueError("operation registry must not be empty")
    for name, definition in registry["operations"].items():
        if set(definition) != {"rule", "signature", "constraint"}:
            raise ValueError(f"operation {name} must define rule, signature and constraint")
        if not all(isinstance(definition[field], str) and definition[field] for field in definition):
            raise ValueError(f"operation {name} has an empty signature or constraint")
    return registry


REGISTRY = load_registry()
VALUE_TYPES = frozenset(REGISTRY["value_types"])
OPERATIONS = frozenset(REGISTRY["operations"])


def operation_rule(name: str) -> str:
    try:
        return REGISTRY["operations"][name]["rule"]
    except KeyError as error:
        raise ValueError(f"unknown operation {name}") from error


def assert_schema_synced() -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    schema_types = set(schema["$defs"]["value"]["properties"]["type"]["enum"])
    schema_operations = set(schema["$defs"]["operation"]["properties"]["op"]["enum"])
    if schema_types != VALUE_TYPES:
        raise ValueError(f"schema value types differ from registry: {schema_types ^ VALUE_TYPES}")
    if schema_operations != OPERATIONS:
        raise ValueError(f"schema operations differ from registry: {schema_operations ^ OPERATIONS}")


def render_schema() -> str:
    """Regenerate only registry-owned enums while preserving the schema layout."""
    source = SCHEMA_PATH.read_text(encoding="utf-8")
    type_enum = json.dumps(REGISTRY["value_types"], ensure_ascii=False)
    operation_enum = json.dumps(list(REGISTRY["operations"]), ensure_ascii=False)
    source, type_count = re.subn(r'("type": \{"enum": )\[[^\n]*\](\})', rf'\g<1>{type_enum}\2', source, count=1)
    source, operation_count = re.subn(r'("op": \{"enum": )\[[^\n]*\](\})', rf'\g<1>{operation_enum}\2', source, count=1)
    if type_count != 1 or operation_count != 1:
        raise ValueError("module schema does not contain the generated enum anchors")
    return source


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check or regenerate AILIG registry-owned schema enums")
    parser.add_argument("command", choices=("check", "write"), nargs="?", default="check")
    args = parser.parse_args(argv)
    rendered = render_schema()
    current = SCHEMA_PATH.read_text(encoding="utf-8")
    if args.command == "write":
        SCHEMA_PATH.write_text(rendered, encoding="utf-8")
    elif rendered != current:
        raise SystemExit("module schema is stale; run: python -m ailig.registry write")
    assert_schema_synced()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
