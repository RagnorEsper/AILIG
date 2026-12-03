"""Canonical in-memory Result values for AILIG 0.3."""

from __future__ import annotations

import base64
import re
from typing import Any

from ailig import float_bounded_0_4 as float_ext
from ailig.char_semantics_0_3 import validate_char_value_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.validator import ValidationError

MAX_DEPTH = 128
INTEGER_WIDTHS = {
    "u8": (0, 2**8 - 1),
    "u16": (0, 2**16 - 1),
    "u32": (0, 2**32 - 1),
    "u64": (0, 2**64 - 1),
    "u128": (0, 2**128 - 1),
    "i8": (-(2**7), 2**7 - 1),
    "i16": (-(2**15), 2**15 - 1),
    "i32": (-(2**31), 2**31 - 1),
    "i64": (-(2**63), 2**63 - 1),
    "i128": (-(2**127), 2**127 - 1),
}


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _decode_bytes(value: Any, capacity: int, path: str) -> None:
    if not isinstance(value, dict) or set(value) != {"bytes"}:
        _fail(path, "expected canonical bytes value")
    encoded = value["bytes"]
    if not isinstance(encoded, str) or re.fullmatch(r"[A-Za-z0-9_-]*", encoded) is None:
        _fail(f"{path}.bytes", "expected unpadded base64url")
    try:
        decoded = base64.urlsafe_b64decode(encoded + "=" * ((4 - len(encoded) % 4) % 4))
    except Exception as error:
        raise ValidationError(f"{path}.bytes", "invalid base64url") from error
    canonical = base64.urlsafe_b64encode(decoded).decode("ascii").rstrip("=")
    if canonical != encoded:
        _fail(f"{path}.bytes", "noncanonical base64url")
    if len(decoded) > capacity:
        _fail(path, "bytes value exceeds declared capacity")


def validate_typed_runtime_value_0_3(
    value: Any, type_node: Any, path: str = "$", *, _depth: int = 0
) -> Any:
    if _depth > MAX_DEPTH:
        _fail(path, "value nesting exceeds maximum depth")
    if _depth == 0:
        build_language_type_descriptor_0_3("pure", type_node)
    if not isinstance(type_node, dict) or not isinstance(type_node.get("kind"), str):
        _fail(path, "invalid type node")
    kind = type_node["kind"]
    if kind in {"graph", "graph-ref"}:
        from ailig.recursive_graph_0_4 import validate_value
        return validate_value(value, type_node)
    if kind == "primitive":
        name = type_node.get("name")
        if name == "bool" and isinstance(value, bool):
            return value
        if name in ("f32","f64"):
            float_ext.validate_value(value,type_node,path);return value
        if name == "char":
            return validate_char_value_0_3(value, path)
        if (
            name in INTEGER_WIDTHS
            and isinstance(value, int)
            and not isinstance(value, bool)
        ):
            minimum, maximum = INTEGER_WIDTHS[name]
            if minimum <= value <= maximum:
                return value
        _fail(path, f"value is outside primitive {name} domain")
    if kind == "bytes":
        _decode_bytes(value, type_node.get("max_bytes", -1), path)
        return value
    if kind == "string":
        capacity = type_node.get("max_utf8_bytes", -1)
        if not isinstance(value, str) or len(value.encode("utf-8")) > capacity:
            _fail(path, "string value exceeds declared UTF-8 capacity")
        return value
    if kind == "array":
        element_type = type_node.get("element")
        length = type_node.get("length")
        if (
            not isinstance(length, int)
            or isinstance(length, bool)
            or not isinstance(value, list)
            or len(value) != length
        ):
            _fail(path, "array value must contain exactly the declared number of elements")
        for index, item in enumerate(value):
            validate_typed_runtime_value_0_3(
                item, element_type, f"{path}[{index}]", _depth=_depth + 1
            )
        return value
    if kind == "record":
        fields = type_node.get("fields")
        if not isinstance(fields, list) or not isinstance(value, dict):
            _fail(path, "record value must be an object")
        names = [
            field.get("name") for field in fields if isinstance(field, dict)
        ]
        if len(names) != len(fields) or set(value) != set(names):
            _fail(path, "record value must contain exactly one value per declared field")
        for field in fields:
            name = field["name"]
            validate_typed_runtime_value_0_3(
                value[name],
                field.get("type"),
                f"{path}.{name}",
                _depth=_depth + 1,
            )
        return value
    if kind == "tuple":
        elements = type_node.get("elements")
        if not isinstance(elements, list) or not isinstance(value, list) or len(value) != len(elements):
            _fail(path, "tuple value must be an array with exactly one value per element")
        for index, (item, element_type) in enumerate(zip(value, elements, strict=True)):
            validate_typed_runtime_value_0_3(
                item, element_type, f"{path}[{index}]", _depth=_depth + 1
            )
        return value
    if kind == "variant":
        cases = type_node.get("cases")
        if not isinstance(cases, list) or not isinstance(value, dict) or set(value) != {"case", "value"}:
            _fail(path, "variant value must contain exactly case and value")
        case = value["case"]
        selected = next(
            (item for item in cases if isinstance(item, dict) and item.get("name") == case),
            None,
        )
        if selected is None:
            _fail(f"{path}.case", "variant case is not declared by the type")
        validate_typed_runtime_value_0_3(
            value["value"], selected.get("type"), f"{path}.value", _depth=_depth + 1
        )
        return value
    if kind == "option":
        if not isinstance(value, dict) or value.get("case") not in {"none", "some"}:
            _fail(path, "option value must select none or some")
        if value["case"] == "none":
            if set(value) != {"case"}:
                _fail(path, "none option must contain exactly case")
        else:
            if set(value) != {"case", "value"}:
                _fail(path, "some option must contain exactly case and value")
            validate_typed_runtime_value_0_3(
                value["value"], type_node.get("value"), f"{path}.value", _depth=_depth + 1
            )
        return value
    if kind == "result":
        if not isinstance(value, dict) or set(value) != {"case", "value"}:
            _fail(path, "Result value must contain exactly case and value")
        case = value["case"]
        if case not in {"ok", "error"}:
            _fail(f"{path}.case", "Result case must be ok or error")
        branch = "ok" if case == "ok" else "error"
        validate_typed_runtime_value_0_3(
            value["value"], type_node.get(branch), f"{path}.value", _depth=_depth + 1
        )
        return value
    _fail(path, f"runtime value validation is not defined for {kind}")


def build_result_ok_0_3(value: Any, result_type: dict[str, Any]) -> dict[str, Any]:
    result = {"case": "ok", "value": value}
    return validate_result_value_0_3(result, result_type)


def build_result_error_0_3(value: Any, result_type: dict[str, Any]) -> dict[str, Any]:
    result = {"case": "error", "value": value}
    return validate_result_value_0_3(result, result_type)


def validate_result_value_0_3(value: Any, result_type: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(result_type, dict) or result_type.get("kind") != "result":
        _fail("$.type", "expected Result type node")
    build_language_type_descriptor_0_3("pure", result_type)
    validate_typed_runtime_value_0_3(value, result_type)
    return value


def match_result_0_3(value: Any, result_type: dict[str, Any]) -> tuple[str, Any]:
    item = validate_result_value_0_3(value, result_type)
    return item["case"], item["value"]
