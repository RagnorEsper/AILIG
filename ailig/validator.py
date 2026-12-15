"""Dependency-free reference validator for the AILIG 0.1 bootstrap formats.

This is intentionally small and fail-closed. It validates the executable corpus while
the JSON Schema files document the external interchange contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from ailig.canonical import ValidationError, canonical_bytes, canonical_hash, _reject_floats

from .ed25519 import verify as verify_ed25519

from ailig.registry import OPERATIONS, VALUE_TYPES


ID_RE = re.compile(r"^[a-z][a-z0-9._-]{0,95}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
PROFILES = {"pure", "system", "boot", "core", "device", "agent", "web", "compute"}
CAPABILITY_KINDS = {"filesystem", "network", "device", "clock", "random", "process", "agent"}
RIGHTS = {"read", "write", "send", "receive", "execute", "control"}
MODES = {"read", "write", "send", "receive", "irreversible"}
INTEGER_RANGES = {"i32": (-(2**31), 2**31 - 1), "i64": (-(2**63), 2**63 - 1)}
OP_KIND = {"fs.": "filesystem", "net.": "network", "http.": "network", "device.": "device"}




def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as stream:
        return json.load(stream)








def _object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(path, "must be an object")
    return value


def _array(value: Any, path: str, *, nonempty: bool = False) -> list[Any]:
    if not isinstance(value, list):
        raise ValidationError(path, "must be an array")
    if nonempty and not value:
        raise ValidationError(path, "must not be empty")
    return value


def _string(value: Any, path: str, *, nonempty: bool = True, maximum: int | None = None) -> str:
    if not isinstance(value, str):
        raise ValidationError(path, "must be a string")
    if nonempty and not value:
        raise ValidationError(path, "must not be empty")
    if maximum is not None and len(value) > maximum:
        raise ValidationError(path, f"must contain at most {maximum} characters")
    return value


def _identifier(value: Any, path: str) -> str:
    text = _string(value, path)
    if not ID_RE.fullmatch(text):
        raise ValidationError(path, "is not a valid AILIG identifier")
    return text


def _hash(value: Any, path: str) -> str:
    text = _string(value, path)
    if not HASH_RE.fullmatch(text):
        raise ValidationError(path, "must be a lowercase SHA-256")
    return text


def _exact_keys(obj: dict[str, Any], path: str, required: set[str], optional: set[str] = frozenset()) -> None:
    missing = required - obj.keys()
    unknown = obj.keys() - required - optional
    if missing:
        raise ValidationError(path, "missing keys: " + ", ".join(sorted(missing)))
    if unknown:
        raise ValidationError(path, "unknown keys: " + ", ".join(sorted(unknown)))


def _unique_strings(values: list[Any], path: str, allowed: set[str] | None = None) -> list[str]:
    result: list[str] = []
    for index, value in enumerate(values):
        text = _string(value, f"{path}[{index}]")
        if allowed is not None and text not in allowed:
            raise ValidationError(f"{path}[{index}]", f"unsupported value: {text}")
        if text in result:
            raise ValidationError(f"{path}[{index}]", f"duplicate value: {text}")
        result.append(text)
    return result


def _validate_value(value: Any, path: str) -> dict[str, Any]:
    obj = _object(value, path)
    _exact_keys(obj, path, {"name", "type"}, {"value", "from"})
    _identifier(obj["name"], f"{path}.name")
    value_type = _string(obj["type"], f"{path}.type")
    if value_type not in VALUE_TYPES:
        raise ValidationError(f"{path}.type", f"unsupported type: {value_type}")
    if "value" in obj and "from" in obj:
        raise ValidationError(path, "value and from are mutually exclusive")
    if "from" in obj:
        _identifier(obj["from"], f"{path}.from")
    if "value" in obj:
        literal = obj["value"]
        if isinstance(literal, float) or isinstance(literal, (list, dict)):
            raise ValidationError(f"{path}.value", "must be a scalar AILIG 0.1 literal")
        if value_type == "bool" and not isinstance(literal, bool):
            raise ValidationError(f"{path}.value", "must be a bool literal")
    return obj


def _validate_integer_literal(value: Any, value_type: str, path: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(path, f"must be a {value_type} integer")
    minimum, maximum = INTEGER_RANGES[value_type]
    if not minimum <= value <= maximum:
        raise ValidationError(path, f"is outside the {value_type} range")


def _validate_contract(value: Any, path: str) -> None:
    obj = _object(value, path)
    _exact_keys(obj, path, {"phase", "predicate", "severity"})
    if obj["phase"] not in {"requires", "ensures", "invariant"}:
        raise ValidationError(f"{path}.phase", "unsupported contract phase")
    _string(obj["predicate"], f"{path}.predicate", maximum=1024)
    if obj["severity"] not in {"error", "warning"}:
        raise ValidationError(f"{path}.severity", "unsupported severity")


def validate_module(value: Any) -> dict[str, Any]:
    _reject_floats(value, "$")
    module = _object(value, "$")
    _exact_keys(module, "$", {"schema", "module", "profile", "capabilities", "operations", "entrypoints", "provenance"})
    if module["schema"] != "ailig.module/0.1":
        raise ValidationError("$.schema", "unsupported module schema")
    _identifier(module["module"], "$.module")
    profile = _string(module["profile"], "$.profile")
    if profile not in PROFILES:
        raise ValidationError("$.profile", f"unsupported profile: {profile}")

    capabilities: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(_array(module["capabilities"], "$.capabilities")):
        path = f"$.capabilities[{index}]"
        cap = _object(item, path)
        _exact_keys(cap, path, {"id", "kind", "rights", "resource"})
        cap_id = _identifier(cap["id"], f"{path}.id")
        if cap_id in capabilities:
            raise ValidationError(f"{path}.id", f"duplicate capability: {cap_id}")
        kind = _string(cap["kind"], f"{path}.kind")
        if kind not in CAPABILITY_KINDS:
            raise ValidationError(f"{path}.kind", f"unsupported capability kind: {kind}")
        rights = _unique_strings(_array(cap["rights"], f"{path}.rights", nonempty=True), f"{path}.rights", RIGHTS)
        _string(cap["resource"], f"{path}.resource", maximum=512)
        capabilities[cap_id] = {"kind": kind, "rights": set(rights)}
    if profile == "pure" and capabilities:
        raise ValidationError("$.capabilities", "pure modules cannot declare capabilities")

    operations: dict[str, dict[str, Any]] = {}
    all_effects: list[dict[str, Any]] = []
    for index, item in enumerate(_array(module["operations"], "$.operations", nonempty=True)):
        path = f"$.operations[{index}]"
        operation = _object(item, path)
        _exact_keys(operation, path, {"id", "op", "inputs", "outputs", "effects", "contracts"}, {"attributes"})
        op_id = _identifier(operation["id"], f"{path}.id")
        if op_id in operations:
            raise ValidationError(f"{path}.id", f"duplicate operation: {op_id}")
        op_name = _string(operation["op"], f"{path}.op")
        if op_name not in OPERATIONS:
            raise ValidationError(f"{path}.op", f"unsupported operation: {op_name}")
        inputs = [_validate_value(v, f"{path}.inputs[{i}]") for i, v in enumerate(_array(operation["inputs"], f"{path}.inputs"))]
        outputs = [_validate_value(v, f"{path}.outputs[{i}]") for i, v in enumerate(_array(operation["outputs"], f"{path}.outputs"))]
        for input_index, input_value in enumerate(inputs):
            if "from" not in input_value and "value" not in input_value:
                raise ValidationError(f"{path}.inputs[{input_index}]", "must contain from or value")
            if "value" in input_value and input_value["type"] in INTEGER_RANGES:
                _validate_integer_literal(
                    input_value["value"], input_value["type"], f"{path}.inputs[{input_index}].value"
                )
        effects = _array(operation["effects"], f"{path}.effects")
        for effect_index, effect_value in enumerate(effects):
            effect_path = f"{path}.effects[{effect_index}]"
            effect = _object(effect_value, effect_path)
            _exact_keys(effect, effect_path, {"kind", "mode", "capability"})
            kind = _string(effect["kind"], f"{effect_path}.kind")
            mode = _string(effect["mode"], f"{effect_path}.mode")
            cap_id = _identifier(effect["capability"], f"{effect_path}.capability")
            if kind not in CAPABILITY_KINDS:
                raise ValidationError(f"{effect_path}.kind", f"unsupported effect kind: {kind}")
            if mode not in MODES:
                raise ValidationError(f"{effect_path}.mode", f"unsupported effect mode: {mode}")
            if cap_id not in capabilities:
                raise ValidationError(f"{effect_path}.capability", f"undeclared capability: {cap_id}")
            cap = capabilities[cap_id]
            required_right = "control" if mode == "irreversible" else mode
            if cap["kind"] != kind or required_right not in cap["rights"]:
                raise ValidationError(effect_path, "effect is incompatible with the referenced capability")
            all_effects.append(effect)
        for contract_index, contract in enumerate(_array(operation["contracts"], f"{path}.contracts")):
            _validate_contract(contract, f"{path}.contracts[{contract_index}]")
        expected_kind = next((kind for prefix, kind in OP_KIND.items() if op_name.startswith(prefix)), None)
        if expected_kind is not None and not any(effect["kind"] == expected_kind for effect in effects):
            raise ValidationError(f"{path}.effects", f"{op_name} requires a {expected_kind} effect")
        if op_name == "const.int":
            if inputs or len(outputs) != 1 or outputs[0]["type"] not in {"i32", "i64"} or "value" not in outputs[0]:
                raise ValidationError(path, "const.int requires no inputs and one integer literal output")
            _validate_integer_literal(outputs[0]["value"], outputs[0]["type"], f"{path}.outputs[0].value")
        elif op_name == "const.bool":
            if inputs or len(outputs) != 1 or outputs[0]["type"] != "bool" or not isinstance(outputs[0].get("value"), bool):
                raise ValidationError(path, "const.bool requires no inputs and one boolean literal output")
        elif op_name in {"arith.add", "arith.sub", "arith.mul"}:
            if len(inputs) != 2 or len(outputs) != 1 or len({v["type"] for v in inputs + outputs}) != 1:
                raise ValidationError(path, f"{op_name} requires two inputs and one output of the same type")
        elif op_name in {"cmp.eq", "cmp.lt"}:
            if len(inputs) != 2 or len(outputs) != 1 or inputs[0]["type"] not in {"i32", "i64"} or inputs[0]["type"] != inputs[1]["type"] or outputs[0]["type"] != "bool":
                raise ValidationError(path, f"{op_name} requires two equal integer inputs and one bool output")
        elif op_name == "value.select":
            if len(inputs) != 3 or len(outputs) != 1 or inputs[0]["type"] != "bool" or inputs[1]["type"] != inputs[2]["type"] or outputs[0]["type"] != inputs[1]["type"]:
                raise ValidationError(path, "value.select requires bool, two equal alternatives and one matching output")
        elif op_name == "result.return" and len(inputs) != 1:
            raise ValidationError(path, "result.return requires exactly one input")
        if op_name not in {"const.int", "const.bool"}:
            for output_index, output in enumerate(outputs):
                if "value" in output or "from" in output:
                    raise ValidationError(
                        f"{path}.outputs[{output_index}]", "computed outputs cannot contain value or from"
                    )
        operations[op_id] = operation
    if profile == "pure" and all_effects:
        raise ValidationError("$.operations", "pure modules cannot contain effects")

    produced_values: dict[str, dict[str, str]] = {}
    for op_id, operation in operations.items():
        outputs: dict[str, str] = {}
        for output in operation["outputs"]:
            if output["name"] in outputs:
                raise ValidationError(f"$.operations.{op_id}.outputs", f"duplicate output: {output['name']}")
            outputs[output["name"]] = output["type"]
        produced_values[op_id] = outputs
    for op_id, operation in operations.items():
        input_names: set[str] = set()
        for input_index, input_value in enumerate(operation["inputs"]):
            input_path = f"$.operations.{op_id}.inputs[{input_index}]"
            if input_value["name"] in input_names:
                raise ValidationError(input_path, f"duplicate input: {input_value['name']}")
            input_names.add(input_value["name"])
            source = input_value.get("from")
            if source is None:
                continue
            if source not in produced_values:
                raise ValidationError(f"{input_path}.from", f"unknown source operation: {source}")
            source_type = produced_values[source].get(input_value["name"])
            if source_type is None:
                raise ValidationError(input_path, f"source {source} does not produce {input_value['name']}")
            if source_type != input_value["type"]:
                raise ValidationError(input_path, f"source type is {source_type}, not {input_value['type']}")

    visit_state: dict[str, int] = {}

    def visit(operation_id: str) -> None:
        state = visit_state.get(operation_id, 0)
        if state == 1:
            raise ValidationError(f"$.operations.{operation_id}", "dependency cycle detected")
        if state == 2:
            return
        visit_state[operation_id] = 1
        for input_value in operations[operation_id]["inputs"]:
            if "from" in input_value:
                visit(input_value["from"])
        visit_state[operation_id] = 2

    for op_id in operations:
        visit(op_id)

    entries = _array(module["entrypoints"], "$.entrypoints", nonempty=True)
    entry_ids = _unique_strings(entries, "$.entrypoints")
    for index, entry in enumerate(entry_ids):
        _identifier(entry, f"$.entrypoints[{index}]")
        if entry not in operations:
            raise ValidationError(f"$.entrypoints[{index}]", f"unknown operation: {entry}")

    provenance = _object(module["provenance"], "$.provenance")
    _exact_keys(provenance, "$.provenance", {"author", "license", "source"})
    _string(provenance["author"], "$.provenance.author", maximum=200)
    _string(provenance["license"], "$.provenance.license", maximum=100)
    _string(provenance["source"], "$.provenance.source", maximum=512)
    return module


def validate_patch(value: Any, base: Any | None = None) -> dict[str, Any]:
    _reject_floats(value, "$")
    patch = _object(value, "$")
    _exact_keys(patch, "$", {"schema", "base_hash", "objective", "changes", "expected_effects", "requested_evidence"})
    if patch["schema"] != "ailig.patch/0.1":
        raise ValidationError("$.schema", "unsupported patch schema")
    base_hash = _hash(patch["base_hash"], "$.base_hash")
    _string(patch["objective"], "$.objective", maximum=2000)
    if base is not None:
        validate_module(base)
        actual_hash = canonical_hash(base)
        if actual_hash != base_hash:
            raise ValidationError("$.base_hash", f"base hash mismatch: expected {actual_hash}")
        base_ids = {op["id"] for op in base["operations"]}
    else:
        base_ids = set()
    targets: set[str] = set()
    for index, item in enumerate(_array(patch["changes"], "$.changes", nonempty=True)):
        path = f"$.changes[{index}]"
        change = _object(item, path)
        _exact_keys(change, path, {"action", "target"}, {"node"})
        action = _string(change["action"], f"{path}.action")
        if action not in {"add", "replace", "remove"}:
            raise ValidationError(f"{path}.action", f"unsupported action: {action}")
        target = _identifier(change["target"], f"{path}.target")
        if target in targets:
            raise ValidationError(f"{path}.target", f"duplicate patch target: {target}")
        targets.add(target)
        if action in {"add", "replace"} and "node" not in change:
            raise ValidationError(path, f"{action} requires node")
        if action == "remove" and "node" in change:
            raise ValidationError(path, "remove must not contain node")
        if base is not None:
            if action == "add" and target in base_ids:
                raise ValidationError(f"{path}.target", "add target already exists")
            if action in {"replace", "remove"} and target not in base_ids:
                raise ValidationError(f"{path}.target", f"{action} target does not exist")
    _unique_strings(_array(patch["expected_effects"], "$.expected_effects"), "$.expected_effects")
    evidence = _unique_strings(
        _array(patch["requested_evidence"], "$.requested_evidence", nonempty=True),
        "$.requested_evidence",
        {"validate", "build", "test", "simulate", "proof", "review"},
    )
    if "validate" not in evidence:
        raise ValidationError("$.requested_evidence", "validate evidence is mandatory")
    return patch


def validate_evidence(value: Any) -> dict[str, Any]:
    _reject_floats(value, "$")
    evidence = _object(value, "$")
    _exact_keys(evidence, "$", {"schema", "id", "subject_hash", "event", "status", "actor", "parents", "observations"})
    if evidence["schema"] != "ailig.evidence/0.1":
        raise ValidationError("$.schema", "unsupported evidence schema")
    _identifier(evidence["id"], "$.id")
    _hash(evidence["subject_hash"], "$.subject_hash")
    if evidence["event"] not in {"validated", "built", "tested", "simulated", "authorized", "executed", "rolled_back"}:
        raise ValidationError("$.event", "unsupported evidence event")
    if evidence["status"] not in {"passed", "failed", "blocked"}:
        raise ValidationError("$.status", "unsupported evidence status")
    _string(evidence["actor"], "$.actor", maximum=200)
    parents = _array(evidence["parents"], "$.parents")
    for index, parent in enumerate(_unique_strings(parents, "$.parents")):
        _identifier(parent, f"$.parents[{index}]")
    observations = _array(evidence["observations"], "$.observations")
    if evidence["status"] == "passed" and not observations:
        raise ValidationError("$.observations", "passed evidence requires observations")
    keys: set[str] = set()
    for index, item in enumerate(observations):
        path = f"$.observations[{index}]"
        observation = _object(item, path)
        _exact_keys(observation, path, {"key", "value"})
        key = _identifier(observation["key"], f"{path}.key")
        if key in keys:
            raise ValidationError(f"{path}.key", f"duplicate observation: {key}")
        keys.add(key)
        if isinstance(observation["value"], (dict, list, float)):
            raise ValidationError(f"{path}.value", "must be a scalar AILIG 0.1 value")
    return evidence


def _validate_source_location(value: Any, path: str) -> None:
    location = _object(value, path)
    _exact_keys(location, path, {"line", "column", "end_column"})
    for key in ("line", "column", "end_column"):
        coordinate = location[key]
        if isinstance(coordinate, bool) or not isinstance(coordinate, int) or coordinate < 1:
            raise ValidationError(f"{path}.{key}", "must be a positive integer")
    if location["end_column"] < location["column"]:
        raise ValidationError(f"{path}.end_column", "must not precede column")


def validate_source_map(value: Any, module: Any | None = None) -> dict[str, Any]:
    _reject_floats(value, "$")
    source_map = _object(value, "$")
    _exact_keys(source_map, "$", {"schema", "source", "module_sha256", "operations"})
    if source_map["schema"] != "ailig.source-map/0.1":
        raise ValidationError("$.schema", "unsupported source map schema")
    _string(source_map["source"], "$.source", maximum=512)
    module_hash = _hash(source_map["module_sha256"], "$.module_sha256")
    entries = _array(source_map["operations"], "$.operations", nonempty=True)
    operation_ids: list[str] = []
    for index, item in enumerate(entries):
        path = f"$.operations[{index}]"
        entry = _object(item, path)
        _exact_keys(entry, path, {"operation_id", "statement"}, {"expression"})
        operation_id = _identifier(entry["operation_id"], f"{path}.operation_id")
        if operation_id in operation_ids:
            raise ValidationError(f"{path}.operation_id", "duplicate operation")
        operation_ids.append(operation_id)
        _validate_source_location(entry["statement"], f"{path}.statement")
        if "expression" in entry:
            _validate_source_location(entry["expression"], f"{path}.expression")
    if module is not None:
        validated_module = validate_module(module)
        actual_hash = canonical_hash(validated_module)
        if module_hash != actual_hash:
            raise ValidationError("$.module_sha256", f"module hash mismatch: expected {actual_hash}")
        expected_ids = [operation["id"] for operation in validated_module["operations"]]
        if operation_ids != expected_ids:
            raise ValidationError("$.operations", "operation IDs/order differ from module")
    return source_map


def validate_bundle_manifest(value: Any) -> dict[str, Any]:
    manifest = _object(value, "$")
    _exact_keys(manifest, "$", {"schema", "module_sha256", "source_map_sha256"})
    if manifest["schema"] != "ailig.bundle-manifest/0.1":
        raise ValidationError("$.schema", "unsupported bundle manifest schema")
    _hash(manifest["module_sha256"], "$.module_sha256")
    _hash(manifest["source_map_sha256"], "$.source_map_sha256")
    return manifest


def validate_store_recovery_plan(value: Any) -> dict[str, Any]:
    plan = _object(value, "$")
    _exact_keys(
        plan,
        "$",
        {"schema", "generations_preserved", "temporary_files", "orphan_objects", "plan_sha256"},
    )
    if plan["schema"] != "ailig.store-recovery-plan/0.1":
        raise ValidationError("$.schema", "unsupported store recovery plan schema")
    for field in ("generations_preserved", "orphan_objects"):
        values = _array(plan[field], f"$.{field}")
        identities = [_hash(value, f"$.{field}[{index}]") for index, value in enumerate(values)]
        if identities != sorted(set(identities)):
            raise ValidationError(f"$.{field}", "must be sorted and unique")
    temporary_files = _unique_strings(_array(plan["temporary_files"], "$.temporary_files"), "$.temporary_files")
    if temporary_files != sorted(temporary_files):
        raise ValidationError("$.temporary_files", "must be sorted")
    for index, path in enumerate(temporary_files):
        if not re.fullmatch(r"(?:objects|generations|refs)/\.[^/]{1,255}", path):
            raise ValidationError(f"$.temporary_files[{index}]", "invalid temporary store path")
    declared_hash = _hash(plan["plan_sha256"], "$.plan_sha256")
    unsigned = {key: item for key, item in plan.items() if key != "plan_sha256"}
    if declared_hash != canonical_hash(unsigned):
        raise ValidationError("$.plan_sha256", "recovery plan identity mismatch")
    return plan


def validate_store_usage(value: Any) -> dict[str, Any]:
    usage = _object(value, "$")
    _exact_keys(
        usage,
        "$",
        {
            "schema", "generations", "objects", "object_bytes", "generation_bytes",
            "current_bundle", "usage_sha256",
            "state_sha256",
        },
    )
    if usage["schema"] != "ailig.store-usage/0.1":
        raise ValidationError("$.schema", "unsupported store usage schema")
    for field in ("generations", "objects", "object_bytes", "generation_bytes"):
        number = usage[field]
        if isinstance(number, bool) or not isinstance(number, int) or number < 0:
            raise ValidationError(f"$.{field}", "must be a non-negative integer")
    if usage["current_bundle"] is not None:
        _hash(usage["current_bundle"], "$.current_bundle")
    _hash(usage["state_sha256"], "$.state_sha256")
    declared_hash = _hash(usage["usage_sha256"], "$.usage_sha256")
    unsigned = {key: item for key, item in usage.items() if key != "usage_sha256"}
    if declared_hash != canonical_hash(unsigned):
        raise ValidationError("$.usage_sha256", "store usage identity mismatch")
    return usage


def validate_store_quota_evaluation(value: Any) -> dict[str, Any]:
    evaluation = _object(value, "$")
    _exact_keys(evaluation, "$", {"schema", "scope", "limits", "observed", "usage_sha256", "allowed", "violations", "evaluation_sha256"})
    if evaluation["schema"] != "ailig.store-quota-evaluation/0.1" or evaluation["scope"] not in {"store", "current"}:
        raise ValidationError("$.schema", "unsupported store quota evaluation")
    limits = _object(evaluation["limits"], "$.limits")
    observed = _object(evaluation["observed"], "$.observed")
    _exact_keys(limits, "$.limits", {"max_generations", "max_objects", "max_bytes"})
    _exact_keys(observed, "$.observed", {"generations", "objects", "bytes"})
    for path, obj in (("$.limits", limits), ("$.observed", observed)):
        for key, number in obj.items():
            if isinstance(number, bool) or not isinstance(number, int) or number < 0:
                raise ValidationError(f"{path}.{key}", "must be a non-negative integer")
    expected = []
    if observed["generations"] > limits["max_generations"]: expected.append("generations")
    if observed["objects"] > limits["max_objects"]: expected.append("objects")
    if observed["bytes"] > limits["max_bytes"]: expected.append("bytes")
    if evaluation["violations"] != expected or evaluation["allowed"] is not (not expected):
        raise ValidationError("$.violations", "quota decision does not match limits")
    _hash(evaluation["usage_sha256"], "$.usage_sha256")
    declared = _hash(evaluation["evaluation_sha256"], "$.evaluation_sha256")
    unsigned = {key: item for key, item in evaluation.items() if key != "evaluation_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.evaluation_sha256", "quota evaluation identity mismatch")
    return evaluation


def validate_namespace_policy(value: Any) -> dict[str, Any]:
    policy = _object(value, "$")
    _exact_keys(policy, "$", {"schema", "namespace", "owner", "capabilities", "policy_sha256"})
    if policy["schema"] != "ailig.namespace-policy/0.1":
        raise ValidationError("$.schema", "unsupported namespace policy schema")
    _identifier(policy["namespace"], "$.namespace")
    _identifier(policy["owner"], "$.owner")
    capabilities = _unique_strings(_array(policy["capabilities"], "$.capabilities"), "$.capabilities", {"namespace.bind", "namespace.read", "quota.evaluate"})
    if capabilities != sorted(capabilities):
        raise ValidationError("$.capabilities", "must be sorted")
    declared = _hash(policy["policy_sha256"], "$.policy_sha256")
    unsigned = {key: item for key, item in policy.items() if key != "policy_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.policy_sha256", "namespace policy identity mismatch")
    return policy


def validate_principal(value: Any) -> dict[str, Any]:
    principal = _object(value, "$")
    _exact_keys(
        principal,
        "$",
        {"schema", "principal", "algorithm", "public_key", "principal_sha256"},
    )
    if principal["schema"] != "ailig.principal/0.1":
        raise ValidationError("$.schema", "unsupported principal schema")
    if principal["algorithm"] != "ed25519":
        raise ValidationError("$.algorithm", "unsupported principal algorithm")
    public_key = _hash(principal["public_key"], "$.public_key")
    expected = f"principal.{hashlib.sha256(bytes.fromhex(public_key)).hexdigest()[:32]}"
    if principal["principal"] != expected:
        raise ValidationError("$.principal", "principal does not derive from public key")
    declared = _hash(principal["principal_sha256"], "$.principal_sha256")
    unsigned = {key: item for key, item in principal.items() if key != "principal_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.principal_sha256", "principal artifact identity mismatch")
    return principal


def validate_principal_proof(value: Any) -> dict[str, Any]:
    proof = _object(value, "$")
    _exact_keys(proof, "$", {"schema", "principal", "algorithm", "public_key", "audience", "action", "nonce", "issued_at", "expires_at", "signature", "proof_sha256"})
    if proof["schema"] != "ailig.principal-proof/0.1" or proof["algorithm"] != "ed25519":
        raise ValidationError("$.schema", "unsupported principal proof")
    public_key = _hash(proof["public_key"], "$.public_key")
    expected = f"principal.{hashlib.sha256(bytes.fromhex(public_key)).hexdigest()[:32]}"
    if proof["principal"] != expected:
        raise ValidationError("$.principal", "principal does not derive from public key")
    _identifier(proof["audience"], "$.audience")
    _identifier(proof["action"], "$.action")
    _hash(proof["nonce"], "$.nonce")
    for field in ("issued_at", "expires_at"):
        if isinstance(proof[field], bool) or not isinstance(proof[field], int) or proof[field] < 0:
            raise ValidationError(f"$.{field}", "must be a non-negative Unix timestamp")
    if not proof["issued_at"] < proof["expires_at"] <= proof["issued_at"] + 300:
        raise ValidationError("$.expires_at", "proof lifetime must be between 1 and 300 seconds")
    signature = proof["signature"]
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{128}", signature):
        raise ValidationError("$.signature", "must be a lowercase Ed25519 signature")
    signed = {key: item for key, item in proof.items() if key not in {"signature", "proof_sha256"}}
    if not verify_ed25519(bytes.fromhex(public_key), canonical_bytes(signed), bytes.fromhex(signature)):
        raise ValidationError("$.signature", "Ed25519 proof verification failed")
    declared = _hash(proof["proof_sha256"], "$.proof_sha256")
    unsigned = {key: item for key, item in proof.items() if key != "proof_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.proof_sha256", "principal proof identity mismatch")
    return proof


def validate_principal_acceptance(value: Any) -> dict[str, Any]:
    receipt = _object(value, "$")
    _exact_keys(receipt, "$", {"schema", "proof_sha256", "principal", "audience", "action", "nonce", "accepted_at", "acceptance_sha256"})
    if receipt["schema"] != "ailig.principal-acceptance/0.1":
        raise ValidationError("$.schema", "unsupported principal acceptance schema")
    _hash(receipt["proof_sha256"], "$.proof_sha256")
    if not isinstance(receipt["principal"], str) or not re.fullmatch(r"principal\.[0-9a-f]{32}", receipt["principal"]):
        raise ValidationError("$.principal", "invalid principal identity")
    _identifier(receipt["audience"], "$.audience")
    _identifier(receipt["action"], "$.action")
    _hash(receipt["nonce"], "$.nonce")
    if isinstance(receipt["accepted_at"], bool) or not isinstance(receipt["accepted_at"], int) or receipt["accepted_at"] < 0:
        raise ValidationError("$.accepted_at", "must be a non-negative Unix timestamp")
    declared = _hash(receipt["acceptance_sha256"], "$.acceptance_sha256")
    unsigned = {key: item for key, item in receipt.items() if key != "acceptance_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.acceptance_sha256", "principal acceptance identity mismatch")
    return receipt


def validate_authorization_decision(value: Any) -> dict[str, Any]:
    decision = _object(value, "$")
    _exact_keys(decision, "$", {"schema", "acceptance", "policy", "capability", "allowed", "reasons", "decision_sha256"})
    if decision["schema"] != "ailig.authorization-decision/0.1":
        raise ValidationError("$.schema", "unsupported authorization decision schema")
    acceptance = validate_principal_acceptance(decision["acceptance"])
    policy = validate_namespace_policy(decision["policy"])
    capability = _identifier(decision["capability"], "$.capability")
    expected: list[str] = []
    if acceptance["principal"] != policy["owner"]:
        expected.append("principal_mismatch")
    if acceptance["action"] != capability:
        expected.append("action_mismatch")
    if capability not in policy["capabilities"]:
        expected.append("capability_not_granted")
    if decision["reasons"] != expected or decision["allowed"] is not (not expected):
        raise ValidationError("$.reasons", "authorization decision does not match inputs")
    declared = _hash(decision["decision_sha256"], "$.decision_sha256")
    unsigned = {key: item for key, item in decision.items() if key != "decision_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.decision_sha256", "authorization decision identity mismatch")
    return decision


def validate_authorization_ticket(value: Any) -> dict[str, Any]:
    ticket = _object(value, "$")
    _exact_keys(ticket, "$", {"schema", "decision_sha256", "principal", "namespace", "capability", "issued_at", "expires_at", "ticket_sha256"})
    if ticket["schema"] != "ailig.authorization-ticket/0.1":
        raise ValidationError("$.schema", "unsupported authorization ticket schema")
    _hash(ticket["decision_sha256"], "$.decision_sha256")
    if not isinstance(ticket["principal"], str) or not re.fullmatch(r"principal\.[0-9a-f]{32}", ticket["principal"]):
        raise ValidationError("$.principal", "invalid principal identity")
    _identifier(ticket["namespace"], "$.namespace")
    _identifier(ticket["capability"], "$.capability")
    for field in ("issued_at", "expires_at"):
        if isinstance(ticket[field], bool) or not isinstance(ticket[field], int) or ticket[field] < 0:
            raise ValidationError(f"$.{field}", "must be a non-negative Unix timestamp")
    if not ticket["issued_at"] < ticket["expires_at"] <= ticket["issued_at"] + 300:
        raise ValidationError("$.expires_at", "ticket lifetime must be between 1 and 300 seconds")
    declared = _hash(ticket["ticket_sha256"], "$.ticket_sha256")
    unsigned = {key: item for key, item in ticket.items() if key != "ticket_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.ticket_sha256", "authorization ticket identity mismatch")
    return ticket


def validate_authorization_record(value: Any) -> dict[str, Any]:
    record = _object(value, "$")
    _exact_keys(record, "$", {"schema", "decision", "recorded_at", "ticket", "record_sha256"})
    if record["schema"] != "ailig.authorization-record/0.1":
        raise ValidationError("$.schema", "unsupported authorization record schema")
    decision = validate_authorization_decision(record["decision"])
    if isinstance(record["recorded_at"], bool) or not isinstance(record["recorded_at"], int) or record["recorded_at"] < 0:
        raise ValidationError("$.recorded_at", "must be a non-negative Unix timestamp")
    if decision["allowed"]:
        ticket = validate_authorization_ticket(record["ticket"])
        expected = (decision["decision_sha256"], decision["acceptance"]["principal"], decision["policy"]["namespace"], decision["capability"], record["recorded_at"])
        actual = (ticket["decision_sha256"], ticket["principal"], ticket["namespace"], ticket["capability"], ticket["issued_at"])
        if actual != expected:
            raise ValidationError("$.ticket", "ticket does not match authorization decision")
    elif record["ticket"] is not None:
        raise ValidationError("$.ticket", "denied decision cannot issue a ticket")
    declared = _hash(record["record_sha256"], "$.record_sha256")
    unsigned = {key: item for key, item in record.items() if key != "record_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.record_sha256", "authorization record identity mismatch")
    return record


def validate_ticket_consumption(value: Any) -> dict[str, Any]:
    receipt = _object(value, "$")
    _exact_keys(receipt, "$", {"schema", "ticket_sha256", "decision_sha256", "principal", "namespace", "capability", "consumed_at", "consumption_sha256"})
    if receipt["schema"] != "ailig.ticket-consumption/0.1":
        raise ValidationError("$.schema", "unsupported ticket consumption schema")
    _hash(receipt["ticket_sha256"], "$.ticket_sha256")
    _hash(receipt["decision_sha256"], "$.decision_sha256")
    if not isinstance(receipt["principal"], str) or not re.fullmatch(r"principal\.[0-9a-f]{32}", receipt["principal"]):
        raise ValidationError("$.principal", "invalid principal identity")
    _identifier(receipt["namespace"], "$.namespace")
    _identifier(receipt["capability"], "$.capability")
    if isinstance(receipt["consumed_at"], bool) or not isinstance(receipt["consumed_at"], int) or receipt["consumed_at"] < 0:
        raise ValidationError("$.consumed_at", "must be a non-negative Unix timestamp")
    declared = _hash(receipt["consumption_sha256"], "$.consumption_sha256")
    unsigned = {key: item for key, item in receipt.items() if key != "consumption_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.consumption_sha256", "ticket consumption identity mismatch")
    return receipt


def validate_simulated_effect(value: Any) -> dict[str, Any]:
    effect = _object(value, "$")
    _exact_keys(effect, "$", {"schema", "consumption_sha256", "operation", "namespace", "simulated", "result", "effect_sha256"})
    if effect["schema"] != "ailig.simulated-effect/0.1" or effect["operation"] != "namespace.read" or effect["simulated"] is not True:
        raise ValidationError("$.schema", "unsupported or non-simulated effect")
    _hash(effect["consumption_sha256"], "$.consumption_sha256")
    _identifier(effect["namespace"], "$.namespace")
    result = _object(effect["result"], "$.result")
    _exact_keys(result, "$.result", {"exists"})
    if result["exists"] is not True:
        raise ValidationError("$.result.exists", "simulation result must be true")
    declared = _hash(effect["effect_sha256"], "$.effect_sha256")
    unsigned = {key: item for key, item in effect.items() if key != "effect_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.effect_sha256", "simulated effect identity mismatch")
    return effect


def validate_read_effect(value: Any) -> dict[str, Any]:
    effect=_object(value,"$"); _exact_keys(effect,"$",{"schema","consumption_sha256","operation","namespace","generation","read_only","effect_sha256"})
    if effect["schema"]!="ailig.read-effect/0.1" or effect["operation"]!="namespace.read" or effect["read_only"] is not True: raise ValidationError("$.schema","unsupported or mutating read effect")
    _hash(effect["consumption_sha256"],"$.consumption_sha256"); _identifier(effect["namespace"],"$.namespace"); _hash(effect["generation"],"$.generation")
    declared=_hash(effect["effect_sha256"],"$.effect_sha256"); unsigned={k:v for k,v in effect.items() if k!="effect_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.effect_sha256","read effect identity mismatch")
    return effect


def validate_effect_context(value: Any) -> dict[str, Any]:
    context=_object(value,"$"); _exact_keys(context,"$",{"schema","authorization_root","store_root","context_sha256"})
    if context["schema"]!="ailig.effect-context/0.1": raise ValidationError("$.schema","unsupported effect context schema")
    authorization=_identifier(context["authorization_root"],"$.authorization_root"); store=_identifier(context["store_root"],"$.store_root")
    if authorization==store: raise ValidationError("$.store_root","authorization and store roots must be distinct")
    declared=_hash(context["context_sha256"],"$.context_sha256"); unsigned={k:v for k,v in context.items() if k!="context_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.context_sha256","effect context identity mismatch")
    return context


def validate_effect_session_receipt(value: Any) -> dict[str, Any]:
    receipt=_object(value,"$"); _exact_keys(receipt,"$",{"schema","context_sha256","operator_config_sha256","authorization_root","store_root","receipt_sha256"})
    if receipt["schema"]!="ailig.effect-session-receipt/0.1": raise ValidationError("$.schema","unsupported effect session receipt schema")
    _hash(receipt["context_sha256"],"$.context_sha256"); _hash(receipt["operator_config_sha256"],"$.operator_config_sha256")
    authorization=_identifier(receipt["authorization_root"],"$.authorization_root"); store=_identifier(receipt["store_root"],"$.store_root")
    if authorization==store: raise ValidationError("$.store_root","authorization and store roots must be distinct")
    declared=_hash(receipt["receipt_sha256"],"$.receipt_sha256"); unsigned={k:v for k,v in receipt.items() if k!="receipt_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.receipt_sha256","effect session receipt identity mismatch")
    return receipt


def validate_effect_outcome(value: Any) -> dict[str, Any]:
    outcome=_object(value,"$"); _exact_keys(outcome,"$",{"schema","operation","request_sha256","status","effect","error","outcome_sha256"})
    if outcome["schema"]!="ailig.effect-outcome/0.1" or outcome["operation"]!="namespace.read": raise ValidationError("$.schema","unsupported effect outcome")
    _hash(outcome["request_sha256"],"$.request_sha256"); status=_string(outcome["status"],"$.status")
    if status=="ok":
        validate_read_effect(outcome["effect"])
        if outcome["error"] is not None: raise ValidationError("$.error","success outcome cannot contain error")
    elif status=="error":
        if outcome["effect"] is not None: raise ValidationError("$.effect","error outcome cannot contain effect")
        error=_object(outcome["error"],"$.error"); _exact_keys(error,"$.error",{"code","retryable"})
        code=_string(error["code"],"$.error.code")
        if code not in {"authorization_unavailable","authorization_mismatch","namespace_unbound","invalid_context","invalid_request","store_unavailable"}: raise ValidationError("$.error.code","unknown effect error code")
        if type(error["retryable"]) is not bool: raise ValidationError("$.error.retryable","expected boolean")
    else: raise ValidationError("$.status","unknown effect outcome status")
    declared=_hash(outcome["outcome_sha256"],"$.outcome_sha256"); unsigned={k:v for k,v in outcome.items() if k!="outcome_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.outcome_sha256","effect outcome identity mismatch")
    return outcome


def validate_retry_policy(value: Any) -> dict[str, Any]:
    policy=_object(value,"$"); _exact_keys(policy,"$",{"schema","operation","retryable_codes","max_attempts","initial_delay_ms","backoff_multiplier","max_delay_ms","require_idempotency_key","policy_sha256"})
    if policy["schema"]!="ailig.retry-policy/0.1" or policy["operation"]!="namespace.read": raise ValidationError("$.schema","unsupported retry policy")
    codes=_array(policy["retryable_codes"],"$.retryable_codes",nonempty=True)
    if len(codes)!=len(set(codes)) or any(code not in {"authorization_unavailable","store_unavailable"} for code in codes): raise ValidationError("$.retryable_codes","unsafe or duplicate retry code")
    limits={"max_attempts":(1,5),"initial_delay_ms":(1,10000),"backoff_multiplier":(1,4),"max_delay_ms":(1,60000)}
    for field,(minimum,maximum) in limits.items():
        number=policy[field]
        if isinstance(number,bool) or not isinstance(number,int) or not minimum<=number<=maximum: raise ValidationError(f"$.{field}","retry bound out of range")
    if policy["max_delay_ms"]<policy["initial_delay_ms"]: raise ValidationError("$.max_delay_ms","maximum delay precedes initial delay")
    if policy["require_idempotency_key"] is not False: raise ValidationError("$.require_idempotency_key","read policy must not require mutation key")
    declared=_hash(policy["policy_sha256"],"$.policy_sha256"); unsigned={k:v for k,v in policy.items() if k!="policy_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.policy_sha256","retry policy identity mismatch")
    return policy


def validate_retry_plan(value: Any) -> dict[str, Any]:
    plan=_object(value,"$"); _exact_keys(plan,"$",{"schema","policy_sha256","outcome_sha256","decision","reason","delays_ms","plan_sha256"})
    if plan["schema"]!="ailig.retry-plan/0.1": raise ValidationError("$.schema","unsupported retry plan")
    _hash(plan["policy_sha256"],"$.policy_sha256"); _hash(plan["outcome_sha256"],"$.outcome_sha256")
    decision=_string(plan["decision"],"$.decision"); reason=_string(plan["reason"],"$.reason"); delays=_array(plan["delays_ms"],"$.delays_ms")
    if len(delays)>4 or any(isinstance(delay,bool) or not isinstance(delay,int) or not 1<=delay<=60000 for delay in delays): raise ValidationError("$.delays_ms","invalid retry delays")
    if decision=="retry":
        if reason!="transient" or not delays: raise ValidationError("$.decision","retry requires transient delays")
    elif decision=="stop":
        if reason not in {"success","non_retryable"} or delays: raise ValidationError("$.decision","stop cannot contain delays")
    else: raise ValidationError("$.decision","unknown retry decision")
    declared=_hash(plan["plan_sha256"],"$.plan_sha256"); unsigned={k:v for k,v in plan.items() if k!="plan_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.plan_sha256","retry plan identity mismatch")
    return plan


def validate_idempotency_key(value: Any) -> dict[str, Any]:
    key=_object(value,"$"); _exact_keys(key,"$",{"schema","principal_sha256","operation","target","request_sha256","key_sha256"})
    if key["schema"]!="ailig.idempotency-key/0.1": raise ValidationError("$.schema","unsupported idempotency key")
    _hash(key["principal_sha256"],"$.principal_sha256"); _identifier(key["operation"],"$.operation"); _identifier(key["target"],"$.target"); _hash(key["request_sha256"],"$.request_sha256")
    declared=_hash(key["key_sha256"],"$.key_sha256"); unsigned={k:v for k,v in key.items() if k!="key_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.key_sha256","idempotency key identity mismatch")
    return key


def validate_idempotency_reservation(value: Any) -> dict[str, Any]:
    receipt=_object(value,"$"); _exact_keys(receipt,"$",{"schema","key","reserved_at","state","reservation_sha256"})
    if receipt["schema"]!="ailig.idempotency-reservation/0.1" or receipt["state"]!="reserved": raise ValidationError("$.schema","unsupported idempotency reservation")
    validate_idempotency_key(receipt["key"]); reserved=receipt["reserved_at"]
    if isinstance(reserved,bool) or not isinstance(reserved,int) or reserved<0: raise ValidationError("$.reserved_at","invalid reservation time")
    declared=_hash(receipt["reservation_sha256"],"$.reservation_sha256"); unsigned={k:v for k,v in receipt.items() if k!="reservation_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.reservation_sha256","reservation identity mismatch")
    return receipt


def validate_idempotency_result(value: Any) -> dict[str, Any]:
    result=_object(value,"$"); _exact_keys(result,"$",{"schema","reservation_sha256","completed_at","status","changed","result_sha256"})
    if result["schema"]!="ailig.idempotency-result/0.1" or result["status"]!="simulated" or result["changed"] is not False: raise ValidationError("$.schema","unsupported or mutating idempotency result")
    _hash(result["reservation_sha256"],"$.reservation_sha256"); completed=result["completed_at"]
    if isinstance(completed,bool) or not isinstance(completed,int) or completed<0: raise ValidationError("$.completed_at","invalid completion time")
    declared=_hash(result["result_sha256"],"$.result_sha256"); unsigned={k:v for k,v in result.items() if k!="result_sha256"}
    if declared!=canonical_hash(unsigned): raise ValidationError("$.result_sha256","idempotency result identity mismatch")
    return result


def validate_mutation_plan(value: Any) -> dict[str, Any]:
    plan=_object(value,"$");_exact_keys(plan,"$",{"schema","reservation_sha256","idempotency_key","operation","target","precondition","request","dry_run","plan_sha256"})
    if plan["schema"]!="ailig.mutation-plan/0.1" or plan["operation"]!="namespace.bind" or plan["dry_run"] is not True: raise ValidationError("$.schema","unsupported or applying mutation plan")
    _hash(plan["reservation_sha256"],"$.reservation_sha256");key=validate_idempotency_key(plan["idempotency_key"]);target=_identifier(plan["target"],"$.target")
    if key["operation"]!="namespace.bind" or key["target"]!=target: raise ValidationError("$.idempotency_key","key scope mismatch")
    pre=_object(plan["precondition"],"$.precondition");_exact_keys(pre,"$.precondition",{"current_generation"});current=pre["current_generation"]
    if current is not None:_hash(current,"$.precondition.current_generation")
    request=_object(plan["request"],"$.request");_exact_keys(request,"$.request",{"generation"});_hash(request["generation"],"$.request.generation")
    if canonical_hash(request)!=key["request_sha256"]: raise ValidationError("$.request","request identity mismatch")
    declared=_hash(plan["plan_sha256"],"$.plan_sha256");unsigned={k:v for k,v in plan.items() if k!="plan_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.plan_sha256","mutation plan identity mismatch")
    return plan


def validate_mutation_state(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","plan_sha256","state","previous_state","sequence","predecessor_sha256","authority_sha256","state_sha256"})
    if item["schema"]!="ailig.mutation-state/0.1":raise ValidationError("$.schema","unsupported mutation state")
    _hash(item["plan_sha256"],"$.plan_sha256");state=item["state"];previous=item["previous_state"];sequence=item["sequence"]
    if isinstance(sequence,bool) or not isinstance(sequence,int) or sequence<0:raise ValidationError("$.sequence","invalid sequence")
    rules={"planned":(None,0,False),"approved":("planned",None,True),"commit-ready":("approved",None,True),"simulated":("commit-ready",None,False)}
    if state=="rejected":
        if previous not in {"planned","approved","commit-ready"} or sequence<1:raise ValidationError("$.previous_state","invalid rejection transition")
        authority_required=True
    elif state in rules:
        expected,exact,authority_required=rules[state]
        if previous!=expected or (exact is not None and sequence!=exact) or (state!="planned" and sequence<1):raise ValidationError("$.previous_state","invalid state transition shape")
    else:raise ValidationError("$.state","unknown mutation state")
    predecessor=item["predecessor_sha256"];authority=item["authority_sha256"]
    if state=="planned":
        if predecessor is not None:raise ValidationError("$.predecessor_sha256","initial state has predecessor")
    else:_hash(predecessor,"$.predecessor_sha256")
    if authority_required:_hash(authority,"$.authority_sha256")
    elif authority is not None:raise ValidationError("$.authority_sha256","unexpected transition authority")
    declared=_hash(item["state_sha256"],"$.state_sha256");unsigned={k:v for k,v in item.items() if k!="state_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.state_sha256","mutation state identity mismatch")
    return item


def validate_mutation_precondition_evidence(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","plan_sha256","read_effect_sha256","expected_generation","observed_generation","observed_at","valid_until","matches","evidence_sha256"})
    if item["schema"]!="ailig.mutation-precondition-evidence/0.1":raise ValidationError("$.schema","unsupported mutation precondition evidence")
    _hash(item["plan_sha256"],"$.plan_sha256");_hash(item["read_effect_sha256"],"$.read_effect_sha256")
    for key in ("expected_generation","observed_generation"):
        if item[key] is not None:_hash(item[key],f"$.{key}")
    observed=item["observed_at"]
    if isinstance(observed,bool) or not isinstance(observed,int) or observed<0:raise ValidationError("$.observed_at","invalid observation time")
    valid_until=item["valid_until"]
    if isinstance(valid_until,bool) or not isinstance(valid_until,int) or not observed<valid_until<=observed+30:raise ValidationError("$.valid_until","invalid evidence lifetime")
    if not isinstance(item["matches"],bool) or item["matches"] is not (item["expected_generation"]==item["observed_generation"]):raise ValidationError("$.matches","precondition comparison mismatch")
    declared=_hash(item["evidence_sha256"],"$.evidence_sha256");unsigned={k:v for k,v in item.items() if k!="evidence_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.evidence_sha256","precondition evidence identity mismatch")
    return item


def validate_mutation_commit_intent(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","plan_sha256","state_sha256","evidence_sha256","target","expected_generation","new_generation","issued_at","expires_at","apply","intent_sha256"})
    if item["schema"]!="ailig.mutation-commit-intent/0.1" or item["apply"] is not False:raise ValidationError("$.schema","unsupported or applying commit intent")
    for key in ("plan_sha256","state_sha256","evidence_sha256","new_generation"):_hash(item[key],f"$.{key}")
    _identifier(item["target"],"$.target");expected=item["expected_generation"]
    if expected is not None:_hash(expected,"$.expected_generation")
    issued=item["issued_at"];expires=item["expires_at"]
    if isinstance(issued,bool) or not isinstance(issued,int) or isinstance(expires,bool) or not isinstance(expires,int) or not 0<=issued<expires<=issued+10:raise ValidationError("$.expires_at","invalid commit intent lifetime")
    declared=_hash(item["intent_sha256"],"$.intent_sha256");unsigned={k:v for k,v in item.items() if k!="intent_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.intent_sha256","commit intent identity mismatch")
    return item


def validate_mutation_commit_outcome(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","intent_sha256","status","reason","observed_generation","completed_at","changed","outcome_sha256"})
    if item["schema"]!="ailig.mutation-commit-outcome/0.1" or item["changed"] is not False:raise ValidationError("$.schema","unsupported or mutating commit outcome")
    _hash(item["intent_sha256"],"$.intent_sha256");status=item["status"];reason=item["reason"]
    if (status,reason) not in {("simulated",None),("aborted","expired"),("aborted","precondition_changed")}:raise ValidationError("$.status","invalid commit outcome")
    if item["observed_generation"] is not None:_hash(item["observed_generation"],"$.observed_generation")
    completed=item["completed_at"]
    if isinstance(completed,bool) or not isinstance(completed,int) or completed<0:raise ValidationError("$.completed_at","invalid completion time")
    declared=_hash(item["outcome_sha256"],"$.outcome_sha256");unsigned={k:v for k,v in item.items() if k!="outcome_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.outcome_sha256","commit outcome identity mismatch")
    return item


def validate_mutation_pending_action(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","intent_sha256","intent_status","requested_action","allowed","reason","observed_at","apply","action_sha256"})
    if item["schema"]!="ailig.mutation-pending-action/0.1" or item["apply"] is not False:raise ValidationError("$.schema","unsupported or applying pending action")
    _hash(item["intent_sha256"],"$.intent_sha256");status=item["intent_status"];action=item["requested_action"];allowed=item["allowed"];reason=item["reason"]
    if status not in {"pending","expired"} or action not in {"inspect","abort-simulated"} or not isinstance(allowed,bool):raise ValidationError("$.requested_action","invalid pending action")
    expected=action=="inspect" or status=="expired"
    if allowed is not expected or reason!=(None if expected else "intent_not_expired"):raise ValidationError("$.allowed","pending action policy mismatch")
    observed=item["observed_at"]
    if isinstance(observed,bool) or not isinstance(observed,int) or observed<0:raise ValidationError("$.observed_at","invalid observation time")
    declared=_hash(item["action_sha256"],"$.action_sha256");unsigned={k:v for k,v in item.items() if k!="action_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.action_sha256","pending action identity mismatch")
    return item


def validate_mutation_pending_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","observed_at","filter","entries","read_only","inventory_sha256"})
    if item["schema"]!="ailig.mutation-pending-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating pending inventory")
    observed=item["observed_at"]
    if isinstance(observed,bool) or not isinstance(observed,int) or observed<0:raise ValidationError("$.observed_at","invalid observation time")
    status_filter=item["filter"]
    if status_filter not in {"all","pending","expired"}:raise ValidationError("$.filter","invalid pending inventory filter")
    entries=_array(item["entries"],"$.entries");ids=[]
    for index,raw in enumerate(entries):
        entry=_object(raw,f"$.entries[{index}]");_exact_keys(entry,f"$.entries[{index}]",{"intent_sha256","status","expires_at","action_sha256"});ids.append(_hash(entry["intent_sha256"],f"$.entries[{index}].intent_sha256"))
        expires=entry["expires_at"]
        if isinstance(expires,bool) or not isinstance(expires,int) or expires<0 or entry["status"]!=("expired" if observed>expires else "pending"):raise ValidationError(f"$.entries[{index}].status","pending status mismatch")
        if status_filter!="all" and entry["status"]!=status_filter:raise ValidationError(f"$.entries[{index}].status","entry does not match filter")
        if entry["action_sha256"] is not None:_hash(entry["action_sha256"],f"$.entries[{index}].action_sha256")
    if ids!=sorted(ids) or len(ids)!=len(set(ids)):raise ValidationError("$.entries","entries must be unique and sorted")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","pending inventory identity mismatch")
    return item


def validate_mutation_transcript(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","plan_sha256","events","result","changed","transcript_sha256"})
    if item["schema"]!="ailig.mutation-transcript/0.1" or item["result"]!="simulated" or item["changed"] is not False:raise ValidationError("$.schema","unsupported or mutating transcript")
    plan=_hash(item["plan_sha256"],"$.plan_sha256");events=_array(item["events"],"$.events");kinds=["plan","state.planned","state.approved","read-effect","precondition-evidence","state.commit-ready","commit-intent","commit-outcome"]
    if len(events)!=len(kinds):raise ValidationError("$.events","incomplete mutation transcript")
    for index,(raw,kind) in enumerate(zip(events,kinds,strict=True)):
        event=_object(raw,f"$.events[{index}]");_exact_keys(event,f"$.events[{index}]",{"kind","sha256"})
        if event["kind"]!=kind:raise ValidationError(f"$.events[{index}].kind","mutation transcript order mismatch")
        _hash(event["sha256"],f"$.events[{index}].sha256")
    if events[0]["sha256"]!=plan:raise ValidationError("$.events[0].sha256","transcript plan mismatch")
    declared=_hash(item["transcript_sha256"],"$.transcript_sha256");unsigned={k:v for k,v in item.items() if k!="transcript_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.transcript_sha256","mutation transcript identity mismatch")
    return item


def validate_mutation_transcript_receipt(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","plan_sha256","transcript_sha256","recorded_at","persisted","created","apply","changed","receipt_sha256"})
    if item["schema"]!="ailig.mutation-transcript-receipt/0.1" or item["persisted"] is not True or item["apply"] is not False or item["changed"] is not False:raise ValidationError("$.schema","unsupported, unpersisted, or mutating transcript receipt")
    _hash(item["plan_sha256"],"$.plan_sha256");_hash(item["transcript_sha256"],"$.transcript_sha256")
    if isinstance(item["recorded_at"],bool) or not isinstance(item["recorded_at"],int) or item["recorded_at"]<0:raise ValidationError("$.recorded_at","invalid receipt time")
    if not isinstance(item["created"],bool):raise ValidationError("$.created","must be boolean")
    declared=_hash(item["receipt_sha256"],"$.receipt_sha256");unsigned={k:v for k,v in item.items() if k!="receipt_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.receipt_sha256","transcript receipt identity mismatch")
    return item


def validate_mutation_recovery_report(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","plan_sha256","status","reason","transcript_sha256","receipt_count","latest_receipt_sha256","read_only","report_sha256"})
    if item["schema"]!="ailig.mutation-recovery-report/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating recovery report")
    _hash(item["plan_sha256"],"$.plan_sha256");status=item["status"];reason=item["reason"]
    allowed={"complete":{None},"incomplete":{"transcript_missing","receipt_missing"},"corrupt":{"transcript_invalid","receipt_invalid"}}
    if status not in allowed or reason not in allowed[status]:raise ValidationError("$.status","invalid recovery classification")
    transcript=item["transcript_sha256"];latest=item["latest_receipt_sha256"];count=item["receipt_count"]
    if transcript is not None:_hash(transcript,"$.transcript_sha256")
    if latest is not None:_hash(latest,"$.latest_receipt_sha256")
    if isinstance(count,bool) or not isinstance(count,int) or count<0:raise ValidationError("$.receipt_count","invalid receipt count")
    if (status=="complete") is not (transcript is not None and count>0 and latest is not None):raise ValidationError("$.status","recovery completeness mismatch")
    if status=="incomplete" and (count!=0 or latest is not None):raise ValidationError("$.receipt_count","incomplete recovery cannot contain receipts")
    if reason=="transcript_missing" and transcript is not None:raise ValidationError("$.transcript_sha256","missing transcript must have null identity")
    declared=_hash(item["report_sha256"],"$.report_sha256");unsigned={k:v for k,v in item.items() if k!="report_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.report_sha256","recovery report identity mismatch")
    return item


def validate_mutation_recovery_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","entries","counts","invalid_entries","read_only","inventory_sha256"})
    if item["schema"]!="ailig.mutation-recovery-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating recovery inventory")
    entries=_array(item["entries"],"$.entries");validated=[validate_mutation_recovery_report(entry) for entry in entries];plans=[entry["plan_sha256"] for entry in validated]
    if plans!=sorted(plans) or len(plans)!=len(set(plans)):raise ValidationError("$.entries","recovery reports must be unique and sorted")
    counts=_object(item["counts"],"$.counts");_exact_keys(counts,"$.counts",{"complete","incomplete","corrupt"})
    for status in counts:
        count=counts[status]
        if isinstance(count,bool) or not isinstance(count,int) or count<0 or count!=sum(entry["status"]==status for entry in validated):raise ValidationError(f"$.counts.{status}","recovery count mismatch")
    invalid=item["invalid_entries"]
    if isinstance(invalid,bool) or not isinstance(invalid,int) or invalid<0:raise ValidationError("$.invalid_entries","invalid storage entry count")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","recovery inventory identity mismatch")
    return item


def validate_mutation_recovery_scan(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","status","before_sha256","after_sha256","inventory","attempts","read_only","scan_sha256"})
    if item["schema"]!="ailig.mutation-recovery-scan/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating recovery scan")
    before=_hash(item["before_sha256"],"$.before_sha256");after=_hash(item["after_sha256"],"$.after_sha256");status=item["status"]
    if status not in {"stable","changed"} or (status=="stable") is not (before==after):raise ValidationError("$.status","recovery scan stability mismatch")
    inventory=item["inventory"]
    if status=="stable":validate_mutation_recovery_inventory(inventory)
    elif inventory is not None:raise ValidationError("$.inventory","changed scan cannot expose inventory")
    if item["attempts"]!=1:raise ValidationError("$.attempts","unsupported scan attempt count")
    declared=_hash(item["scan_sha256"],"$.scan_sha256");unsigned={k:v for k,v in item.items() if k!="scan_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.scan_sha256","recovery scan identity mismatch")
    return item


def validate_mutation_recovery_scan_session(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","result","attempts","max_attempts","inventory","read_only","session_sha256"})
    if item["schema"]!="ailig.mutation-recovery-scan-session/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating scan session")
    maximum=item["max_attempts"]
    if isinstance(maximum,bool) or not isinstance(maximum,int) or not 1<=maximum<=3:raise ValidationError("$.max_attempts","invalid retry limit")
    attempts=_array(item["attempts"],"$.attempts")
    if not attempts or len(attempts)>maximum:raise ValidationError("$.attempts","invalid scan attempt count")
    validated=[validate_mutation_recovery_scan(attempt) for attempt in attempts];result=item["result"]
    if result=="stable":
        if validated[-1]["status"]!="stable" or any(attempt["status"]!="changed" for attempt in validated[:-1]) or item["inventory"]!=validated[-1]["inventory"]:raise ValidationError("$.result","invalid stable retry result")
        validate_mutation_recovery_inventory(item["inventory"])
    elif result=="exhausted":
        if len(validated)!=maximum or any(attempt["status"]!="changed" for attempt in validated) or item["inventory"] is not None:raise ValidationError("$.result","invalid exhausted retry result")
    else:raise ValidationError("$.result","invalid scan session result")
    declared=_hash(item["session_sha256"],"$.session_sha256");unsigned={k:v for k,v in item.items() if k!="session_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.session_sha256","scan session identity mismatch")
    return item


def validate_mutation_recovery_scan_record(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","context_sha256","storage_epoch_sha256","session","record_sha256"})
    if item["schema"]!="ailig.mutation-recovery-scan-record/0.1":raise ValidationError("$.schema","unsupported recovery scan record")
    _hash(item["context_sha256"],"$.context_sha256");epoch=_hash(item["storage_epoch_sha256"],"$.storage_epoch_sha256")
    session=validate_mutation_recovery_scan_session(item["session"])
    if epoch!=session["attempts"][-1]["after_sha256"]:raise ValidationError("$.storage_epoch_sha256","recovery scan storage epoch mismatch")
    declared=_hash(item["record_sha256"],"$.record_sha256");unsigned={k:v for k,v in item.items() if k!="record_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.record_sha256","recovery scan record identity mismatch")
    return item


def validate_mutation_recovery_scan_selection(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","context_sha256","storage_epoch_sha256","matched","records","selection_sha256"})
    if item["schema"]!="ailig.mutation-recovery-scan-selection/0.1":raise ValidationError("$.schema","unsupported recovery scan selection")
    context=_hash(item["context_sha256"],"$.context_sha256");epoch=_hash(item["storage_epoch_sha256"],"$.storage_epoch_sha256")
    records=[validate_mutation_recovery_scan_record(record) for record in _array(item["records"],"$.records")]
    identities=[record["record_sha256"] for record in records]
    if identities!=sorted(set(identities)):raise ValidationError("$.records","recovery scan records must be unique and sorted")
    if any(record["context_sha256"]!=context or record["storage_epoch_sha256"]!=epoch for record in records):raise ValidationError("$.records","recovery scan selection binding mismatch")
    if item["matched"] is not bool(records):raise ValidationError("$.matched","recovery scan selection match mismatch")
    declared=_hash(item["selection_sha256"],"$.selection_sha256");unsigned={k:v for k,v in item.items() if k!="selection_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.selection_sha256","recovery scan selection identity mismatch")
    return item


def validate_mutation_recovery_decision(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","selection_sha256","status","reason","record_sha256s","inventory","read_only","decision_sha256"})
    if item["schema"]!="ailig.mutation-recovery-decision/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating recovery decision")
    _hash(item["selection_sha256"],"$.selection_sha256");identities=[_hash(value,f"$.record_sha256s[{index}]") for index,value in enumerate(_array(item["record_sha256s"],"$.record_sha256s"))]
    if identities!=sorted(set(identities)):raise ValidationError("$.record_sha256s","recovery decision records must be unique and sorted")
    status=item["status"];reason=item["reason"]
    if status=="ready":
        if reason!="stable_inventory" or not identities:raise ValidationError("$.reason","invalid ready recovery decision")
        validate_mutation_recovery_inventory(item["inventory"])
    elif status=="blocked":
        if reason not in {"no_matching_record","unstable_scan","conflicting_inventory"} or item["inventory"] is not None:raise ValidationError("$.reason","invalid blocked recovery decision")
        if (reason=="no_matching_record") is not (not identities):raise ValidationError("$.record_sha256s","blocked recovery decision record mismatch")
    else:raise ValidationError("$.status","invalid recovery decision status")
    declared=_hash(item["decision_sha256"],"$.decision_sha256");unsigned={k:v for k,v in item.items() if k!="decision_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.decision_sha256","recovery decision identity mismatch")
    return item


def validate_mutation_recovery_simulation_plan(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","decision","status","reason","targets","invalid_entries","apply","changed","plan_sha256"})
    if item["schema"]!="ailig.mutation-recovery-simulation-plan/0.1" or item["apply"] is not False or item["changed"] is not False:raise ValidationError("$.schema","unsupported or mutating recovery simulation plan")
    decision=validate_mutation_recovery_decision(item["decision"]);targets=[]
    for index,target in enumerate(_array(item["targets"],"$.targets")):
        target=_object(target,f"$.targets[{index}]");_exact_keys(target,f"$.targets[{index}]",{"plan_sha256","report_sha256","observed_status","recommendation"});_hash(target["plan_sha256"],f"$.targets[{index}].plan_sha256");_hash(target["report_sha256"],f"$.targets[{index}].report_sha256")
        if target["observed_status"] not in {"incomplete","corrupt"}:raise ValidationError(f"$.targets[{index}].observed_status","invalid recovery target status")
        expected="inspect_missing_artifacts" if target["observed_status"]=="incomplete" else "quarantine_candidate"
        if target["recommendation"]!=expected:raise ValidationError(f"$.targets[{index}].recommendation","invalid recovery recommendation")
        targets.append(target)
    ids=[target["plan_sha256"] for target in targets]
    if ids!=sorted(set(ids)):raise ValidationError("$.targets","recovery targets must be unique and sorted")
    invalid=item["invalid_entries"]
    if isinstance(invalid,bool) or not isinstance(invalid,int) or invalid<0:raise ValidationError("$.invalid_entries","invalid recovery storage count")
    if decision["status"]=="ready":
        expected=[{"plan_sha256":entry["plan_sha256"],"report_sha256":entry["report_sha256"],"observed_status":entry["status"],"recommendation":"inspect_missing_artifacts" if entry["status"]=="incomplete" else "quarantine_candidate"} for entry in decision["inventory"]["entries"] if entry["status"]!="complete"]
        if item["status"]!="planned" or item["reason"]!="stable_inventory" or targets!=expected or invalid!=decision["inventory"]["invalid_entries"]:raise ValidationError("$.status","recovery simulation plan does not match ready decision")
    elif item["status"]!="blocked" or item["reason"]!=decision["reason"] or targets or invalid!=0:raise ValidationError("$.status","blocked recovery simulation plan mismatch")
    declared=_hash(item["plan_sha256"],"$.plan_sha256");unsigned={k:v for k,v in item.items() if k!="plan_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.plan_sha256","recovery simulation plan identity mismatch")
    return item


def validate_mutation_recovery_simulation_receipt(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","plan","created","persisted","apply","changed","receipt_sha256"})
    if item["schema"]!="ailig.mutation-recovery-simulation-receipt/0.1" or not isinstance(item["created"],bool) or item["persisted"] is not True or item["apply"] is not False or item["changed"] is not False:raise ValidationError("$.schema","invalid recovery simulation persistence receipt")
    validate_mutation_recovery_simulation_plan(item["plan"]);declared=_hash(item["receipt_sha256"],"$.receipt_sha256");unsigned={k:v for k,v in item.items() if k!="receipt_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.receipt_sha256","recovery simulation receipt identity mismatch")
    return item


def validate_mutation_recovery_simulation_audit(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","plan_sha256","status","reason","receipts","read_only","audit_sha256"})
    if item["schema"]!="ailig.mutation-recovery-simulation-audit/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating recovery simulation audit")
    plan_sha256=_hash(item["plan_sha256"],"$.plan_sha256");receipts=[validate_mutation_recovery_simulation_receipt(receipt) for receipt in _array(item["receipts"],"$.receipts")];identities=[receipt["receipt_sha256"] for receipt in receipts]
    if identities!=sorted(set(identities)):raise ValidationError("$.receipts","recovery simulation receipts must be unique and sorted")
    if any(receipt["plan"]["plan_sha256"]!=plan_sha256 for receipt in receipts):raise ValidationError("$.receipts","foreign recovery simulation receipt")
    created=[receipt for receipt in receipts if receipt["created"]];replayed=[receipt for receipt in receipts if not receipt["created"]]
    if len(created)>1 or len(replayed)>1:raise ValidationError("$.receipts","ambiguous recovery simulation receipt history")
    if created:expected_status="verified";expected_reason="creation_and_replay" if replayed else "creation_only"
    else:expected_status="blocked";expected_reason="missing_creation" if replayed else "no_receipts"
    if item["status"]!=expected_status or item["reason"]!=expected_reason:raise ValidationError("$.status","recovery simulation audit result mismatch")
    declared=_hash(item["audit_sha256"],"$.audit_sha256");unsigned={k:v for k,v in item.items() if k!="audit_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.audit_sha256","recovery simulation audit identity mismatch")
    return item


def validate_mutation_recovery_simulation_attestation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","audit","algorithm","public_key","signature","read_only","attestation_sha256"})
    if item["schema"]!="ailig.mutation-recovery-simulation-attestation/0.1" or item["algorithm"]!="ed25519" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating recovery simulation attestation")
    validate_mutation_recovery_simulation_audit(item["audit"]);public_key=_hash(item["public_key"],"$.public_key");signature=item["signature"]
    if not isinstance(signature,str) or not re.fullmatch(r"[0-9a-f]{128}",signature):raise ValidationError("$.signature","must be a lowercase Ed25519 signature")
    signed={k:v for k,v in item.items() if k not in {"signature","attestation_sha256"}}
    if not verify_ed25519(bytes.fromhex(public_key),canonical_bytes(signed),bytes.fromhex(signature)):raise ValidationError("$.signature","Ed25519 attestation verification failed")
    declared=_hash(item["attestation_sha256"],"$.attestation_sha256");unsigned={k:v for k,v in item.items() if k!="attestation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.attestation_sha256","recovery simulation attestation identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_policy(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","policy","trusted_public_keys","read_only","policy_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-policy/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating audit trust policy")
    _identifier(item["policy"],"$.policy");keys=[_hash(key,f"$.trusted_public_keys[{index}]") for index,key in enumerate(_array(item["trusted_public_keys"],"$.trusted_public_keys"))]
    if keys!=sorted(set(keys)):raise ValidationError("$.trusted_public_keys","trusted public keys must be unique and sorted")
    declared=_hash(item["policy_sha256"],"$.policy_sha256");unsigned={k:v for k,v in item.items() if k!="policy_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.policy_sha256","audit trust policy identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","policy","attestation","status","reason","read_only","evaluation_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating audit trust evaluation")
    policy=validate_mutation_recovery_audit_trust_policy(item["policy"]);attestation=validate_mutation_recovery_simulation_attestation(item["attestation"]);trusted=attestation["public_key"] in policy["trusted_public_keys"]
    if item["status"]!=("trusted" if trusted else "untrusted") or item["reason"]!=("key_allowlisted" if trusted else "key_not_allowlisted"):raise ValidationError("$.status","audit trust evaluation mismatch")
    declared=_hash(item["evaluation_sha256"],"$.evaluation_sha256");unsigned={k:v for k,v in item.items() if k!="evaluation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.evaluation_sha256","audit trust evaluation identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_session_receipt(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","policy_sha256","max_policy_bytes","regular_file","symlink_allowed","immutable_snapshot","read_only","receipt_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-session-receipt/0.1" or item["max_policy_bytes"]!=65536 or item["regular_file"] is not True or item["symlink_allowed"] is not False or item["immutable_snapshot"] is not True or item["read_only"] is not True:raise ValidationError("$.schema","invalid audit trust session guarantees")
    _hash(item["policy_sha256"],"$.policy_sha256");declared=_hash(item["receipt_sha256"],"$.receipt_sha256");unsigned={k:v for k,v in item.items() if k!="receipt_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.receipt_sha256","audit trust session receipt identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_session_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","policy_sha256","entries","count","read_only","inventory_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-session-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating audit trust session inventory")
    policy=item["policy_sha256"]
    if policy is not None:_hash(policy,"$.policy_sha256")
    entries=[validate_mutation_recovery_audit_trust_session_receipt(entry) for entry in _array(item["entries"],"$.entries")];identities=[entry["receipt_sha256"] for entry in entries]
    if identities!=sorted(set(identities)):raise ValidationError("$.entries","audit trust session receipts must be unique and sorted")
    if policy is not None and any(entry["policy_sha256"]!=policy for entry in entries):raise ValidationError("$.entries","audit trust session inventory filter mismatch")
    if isinstance(item["count"],bool) or not isinstance(item["count"],int) or item["count"]!=len(entries):raise ValidationError("$.count","audit trust session inventory count mismatch")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","audit trust session inventory identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_session_evaluation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","session_receipt","evaluation","read_only","binding_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-session-evaluation/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating session-bound trust evaluation")
    receipt=validate_mutation_recovery_audit_trust_session_receipt(item["session_receipt"]);evaluation=validate_mutation_recovery_audit_trust_evaluation(item["evaluation"])
    if receipt["policy_sha256"]!=evaluation["policy"]["policy_sha256"]:raise ValidationError("$.evaluation.policy","session trust policy binding mismatch")
    declared=_hash(item["binding_sha256"],"$.binding_sha256");unsigned={k:v for k,v in item.items() if k!="binding_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.binding_sha256","session-bound trust evaluation identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","policy_sha256","status","entries","count","read_only","inventory_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating audit trust evaluation inventory")
    policy=item["policy_sha256"]
    if policy is not None:_hash(policy,"$.policy_sha256")
    status=item["status"]
    if status not in (None,"trusted","untrusted"):raise ValidationError("$.status","invalid audit trust evaluation status filter")
    entries=[validate_mutation_recovery_audit_trust_session_evaluation(entry) for entry in _array(item["entries"],"$.entries")];identities=[entry["binding_sha256"] for entry in entries]
    if identities!=sorted(set(identities)):raise ValidationError("$.entries","audit trust evaluations must be unique and sorted")
    if policy is not None and any(entry["session_receipt"]["policy_sha256"]!=policy for entry in entries):raise ValidationError("$.entries","audit trust evaluation policy filter mismatch")
    if status is not None and any(entry["evaluation"]["status"]!=status for entry in entries):raise ValidationError("$.entries","audit trust evaluation status filter mismatch")
    if isinstance(item["count"],bool) or not isinstance(item["count"],int) or item["count"]!=len(entries):raise ValidationError("$.count","audit trust evaluation inventory count mismatch")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","audit trust evaluation inventory identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","inventory","verified","read_only","checkpoint_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint/0.1" or item["verified"] is not True or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating audit trust evaluation checkpoint")
    inventory=validate_mutation_recovery_audit_trust_evaluation_inventory(item["inventory"])
    if inventory["policy_sha256"] is not None or inventory["status"] is not None:raise ValidationError("$.inventory","checkpoint requires an unfiltered evaluation inventory")
    declared=_hash(item["checkpoint_sha256"],"$.checkpoint_sha256");unsigned={k:v for k,v in item.items() if k!="checkpoint_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.checkpoint_sha256","audit trust evaluation checkpoint identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","previous_checkpoint","current_checkpoint","added_binding_sha256","append_only","changed","read_only","transition_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-transition/0.1" or item["append_only"] is not True or item["changed"] is not True or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or non-append-only checkpoint transition")
    previous=validate_mutation_recovery_audit_trust_evaluation_checkpoint(item["previous_checkpoint"]);current=validate_mutation_recovery_audit_trust_evaluation_checkpoint(item["current_checkpoint"]);previous_ids={entry["binding_sha256"] for entry in previous["inventory"]["entries"]};current_ids={entry["binding_sha256"] for entry in current["inventory"]["entries"]}
    if not previous_ids<current_ids:raise ValidationError("$.current_checkpoint","checkpoint transition must be strict append-only growth")
    added=[_hash(identity,f"$.added_binding_sha256[{index}]") for index,identity in enumerate(_array(item["added_binding_sha256"],"$.added_binding_sha256"))]
    if added!=sorted(current_ids-previous_ids):raise ValidationError("$.added_binding_sha256","checkpoint transition additions mismatch")
    declared=_hash(item["transition_sha256"],"$.transition_sha256");unsigned={k:v for k,v in item.items() if k!="transition_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.transition_sha256","checkpoint transition identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","genesis_checkpoint_sha256","target_checkpoint_sha256","transitions","checkpoint_path","length","reachable","read_only","chain_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain/0.1" or item["reachable"] is not True or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or unresolved checkpoint chain")
    genesis=_hash(item["genesis_checkpoint_sha256"],"$.genesis_checkpoint_sha256");target=_hash(item["target_checkpoint_sha256"],"$.target_checkpoint_sha256");transitions=[validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition(value) for value in _array(item["transitions"],"$.transitions",nonempty=True)];path=[_hash(value,f"$.checkpoint_path[{index}]") for index,value in enumerate(_array(item["checkpoint_path"],"$.checkpoint_path",nonempty=True))]
    if not path or path[0]!=genesis or path[-1]!=target or len(path)!=len(set(path)):raise ValidationError("$.checkpoint_path","checkpoint chain path is invalid")
    if isinstance(item["length"],bool) or not isinstance(item["length"],int) or item["length"]!=len(transitions) or len(path)!=len(transitions)+1:raise ValidationError("$.length","checkpoint chain length mismatch")
    for index,transition in enumerate(transitions):
     if transition["previous_checkpoint"]["checkpoint_sha256"]!=path[index] or transition["current_checkpoint"]["checkpoint_sha256"]!=path[index+1]:raise ValidationError(f"$.transitions[{index}]","checkpoint chain has a gap")
    declared=_hash(item["chain_sha256"],"$.chain_sha256");unsigned={k:v for k,v in item.items() if k!="chain_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.chain_sha256","checkpoint chain identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","chain_sha256","genesis_checkpoint_sha256","target_checkpoint_sha256","terminal_checkpoint_sha256","checkpoint_path_sha256","length","verified","read_only","receipt_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt/0.1" or item["verified"] is not True or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or unverified checkpoint chain receipt")
    for key in ("chain_sha256","genesis_checkpoint_sha256","target_checkpoint_sha256","terminal_checkpoint_sha256","checkpoint_path_sha256"):_hash(item[key],f"$.{key}")
    if item["terminal_checkpoint_sha256"]!=item["target_checkpoint_sha256"]:raise ValidationError("$.terminal_checkpoint_sha256","checkpoint chain receipt terminal mismatch")
    if isinstance(item["length"],bool) or not isinstance(item["length"],int) or item["length"]<0:raise ValidationError("$.length","invalid checkpoint chain receipt length")
    declared=_hash(item["receipt_sha256"],"$.receipt_sha256");unsigned={k:v for k,v in item.items() if k!="receipt_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.receipt_sha256","checkpoint chain receipt identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","genesis_checkpoint_sha256","target_checkpoint_sha256","entries","count","read_only","inventory_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating checkpoint chain receipt inventory")
    genesis=item["genesis_checkpoint_sha256"];target=item["target_checkpoint_sha256"]
    if genesis is not None:_hash(genesis,"$.genesis_checkpoint_sha256")
    if target is not None:_hash(target,"$.target_checkpoint_sha256")
    entries=[validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(entry) for entry in _array(item["entries"],"$.entries")];identities=[entry["receipt_sha256"] for entry in entries]
    if identities!=sorted(set(identities)):raise ValidationError("$.entries","checkpoint chain receipts must be unique and sorted")
    if genesis is not None and any(entry["genesis_checkpoint_sha256"]!=genesis for entry in entries):raise ValidationError("$.entries","checkpoint chain receipt genesis filter mismatch")
    if target is not None and any(entry["target_checkpoint_sha256"]!=target for entry in entries):raise ValidationError("$.entries","checkpoint chain receipt target filter mismatch")
    if isinstance(item["count"],bool) or not isinstance(item["count"],int) or item["count"]!=len(entries):raise ValidationError("$.count","checkpoint chain receipt inventory count mismatch")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","checkpoint chain receipt inventory identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","requested_receipt_sha256","found","receipt","read_only","selection_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating checkpoint chain receipt selection")
    requested=_hash(item["requested_receipt_sha256"],"$.requested_receipt_sha256")
    if not isinstance(item["found"],bool):raise ValidationError("$.found","checkpoint chain receipt selection found must be boolean")
    receipt=item["receipt"]
    if item["found"]:
     receipt=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(receipt)
     if receipt["receipt_sha256"]!=requested:raise ValidationError("$.receipt","checkpoint chain receipt selection identity mismatch")
    elif receipt is not None:raise ValidationError("$.receipt","absent checkpoint chain receipt selection must contain null")
    declared=_hash(item["selection_sha256"],"$.selection_sha256");unsigned={k:v for k,v in item.items() if k!="selection_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.selection_sha256","checkpoint chain receipt selection identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","selection","supplied_chain_sha256","receipt_matches","verified","read_only","verification_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification/0.1" or item["receipt_matches"] is not True or item["verified"] is not True or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or unverified checkpoint chain selection verification")
    selection=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection(item["selection"]);supplied=_hash(item["supplied_chain_sha256"],"$.supplied_chain_sha256")
    if not selection["found"]:raise ValidationError("$.selection","checkpoint chain selection verification requires a found receipt")
    if selection["receipt"]["chain_sha256"]!=supplied:raise ValidationError("$.selection.receipt","selected checkpoint chain receipt does not match supplied chain")
    declared=_hash(item["verification_sha256"],"$.verification_sha256");unsigned={k:v for k,v in item.items() if k!="verification_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.verification_sha256","checkpoint chain selection verification identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","supplied_chain_sha256","requested_receipt_sha256","entries","count","read_only","inventory_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating checkpoint chain verification inventory")
    chain=item["supplied_chain_sha256"];receipt=item["requested_receipt_sha256"]
    if chain is not None:_hash(chain,"$.supplied_chain_sha256")
    if receipt is not None:_hash(receipt,"$.requested_receipt_sha256")
    entries=[validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification(entry) for entry in _array(item["entries"],"$.entries")];identities=[entry["verification_sha256"] for entry in entries]
    if identities!=sorted(set(identities)):raise ValidationError("$.entries","checkpoint chain verifications must be unique and sorted")
    if chain is not None and any(entry["supplied_chain_sha256"]!=chain for entry in entries):raise ValidationError("$.entries","checkpoint chain verification chain filter mismatch")
    if receipt is not None and any(entry["selection"]["requested_receipt_sha256"]!=receipt for entry in entries):raise ValidationError("$.entries","checkpoint chain verification receipt filter mismatch")
    if isinstance(item["count"],bool) or not isinstance(item["count"],int) or item["count"]!=len(entries):raise ValidationError("$.count","checkpoint chain verification inventory count mismatch")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","checkpoint chain verification inventory identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","requested_verification_sha256","found","verification","read_only","selection_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating checkpoint chain verification selection")
    requested=_hash(item["requested_verification_sha256"],"$.requested_verification_sha256");found=item["found"]
    if not isinstance(found,bool):raise ValidationError("$.found","checkpoint chain verification selection found must be boolean")
    verification=item["verification"]
    if found:
        verification=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification(verification)
        if verification["verification_sha256"]!=requested:raise ValidationError("$.verification","selected checkpoint chain verification does not match request")
    elif verification is not None:raise ValidationError("$.verification","absent checkpoint chain verification selection must be null")
    declared=_hash(item["selection_sha256"],"$.selection_sha256");unsigned={k:v for k,v in item.items() if k!="selection_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.selection_sha256","checkpoint chain verification selection identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","selection","purpose","authorize","apply","read_only","request_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request/0.1" or item["purpose"]!="integrity-review" or item["authorize"] is not False or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or authorizing checkpoint chain verification audit request")
    selection=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection(item["selection"])
    if not selection["found"]:raise ValidationError("$.selection","checkpoint chain verification audit request requires an exact match")
    declared=_hash(item["request_sha256"],"$.request_sha256");unsigned={k:v for k,v in item.items() if k!="request_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.request_sha256","checkpoint chain verification audit request identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","request_sha256","verification_sha256","status","authorize","apply","read_only","result_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result/0.1" or item["status"]!="confirmed" or item["authorize"] is not False or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or authorizing checkpoint chain verification audit result")
    _hash(item["request_sha256"],"$.request_sha256");_hash(item["verification_sha256"],"$.verification_sha256");declared=_hash(item["result_sha256"],"$.result_sha256");unsigned={k:v for k,v in item.items() if k!="result_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.result_sha256","checkpoint chain verification audit result identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","entries","pending_count","complete_count","count","read_only","inventory_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating verification audit inventory")
    entries=[];identities=[];pending=complete=0
    for index,value_entry in enumerate(_array(item["entries"],"$.entries")):
        entry=_object(value_entry,f"$.entries[{index}]");_exact_keys(entry,f"$.entries[{index}]",{"request","result","status"});request=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(entry["request"]);result=entry["result"];status=entry["status"]
        if status=="pending":
            if result is not None:raise ValidationError(f"$.entries[{index}]","pending verification audit must not have a result")
            pending+=1
        elif status=="complete":
            result=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result(result)
            if result["request_sha256"]!=request["request_sha256"] or result["verification_sha256"]!=request["selection"]["requested_verification_sha256"]:raise ValidationError(f"$.entries[{index}]","verification audit result binding mismatch")
            complete+=1
        else:raise ValidationError(f"$.entries[{index}].status","invalid verification audit status")
        entries.append(entry);identities.append(request["request_sha256"])
    if identities!=sorted(set(identities)):raise ValidationError("$.entries","verification audit requests must be unique and sorted")
    for key,expected in (("pending_count",pending),("complete_count",complete),("count",len(entries))):
        if isinstance(item[key],bool) or not isinstance(item[key],int) or item[key]!=expected:raise ValidationError(f"$.{key}","verification audit inventory count mismatch")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","verification audit inventory identity mismatch")
    return item


def validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_selection(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","requested_request_sha256","found","entry","read_only","selection_sha256"})
    if item["schema"]!="ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating verification audit selection")
    requested=_hash(item["requested_request_sha256"],"$.requested_request_sha256");found=item["found"]
    if not isinstance(found,bool):raise ValidationError("$.found","verification audit selection found must be boolean")
    entry=item["entry"]
    if found:
        entry=_object(entry,"$.entry");_exact_keys(entry,"$.entry",{"request","result","status"});request=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(entry["request"])
        if request["request_sha256"]!=requested:raise ValidationError("$.entry.request","verification audit selection request mismatch")
        if entry["status"]=="pending":
            if entry["result"] is not None:raise ValidationError("$.entry","pending verification audit selection must not have a result")
        elif entry["status"]=="complete":
            result=validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result(entry["result"])
            if result["request_sha256"]!=requested or result["verification_sha256"]!=request["selection"]["requested_verification_sha256"]:raise ValidationError("$.entry.result","verification audit selection result binding mismatch")
        else:raise ValidationError("$.entry.status","invalid verification audit selection status")
    elif entry is not None:raise ValidationError("$.entry","absent verification audit selection must be null")
    declared=_hash(item["selection_sha256"],"$.selection_sha256");unsigned={k:v for k,v in item.items() if k!="selection_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.selection_sha256","verification audit selection identity mismatch")
    return item


def validate_resource_budget(value: Any) -> dict[str, Any]:
    item=_object(value,"$");keys={"schema","max_wall_time_ms","max_cpu_time_ms","max_memory_bytes","max_read_bytes","max_write_bytes","max_output_bytes","max_processes","enforcement","authorize","read_only","budget_sha256"};_exact_keys(item,"$",keys)
    if item["schema"]!="ailig.resource-budget/0.1" or item["enforcement"]!="hard" or item["authorize"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or authorizing resource budget")
    limits={"max_wall_time_ms":(1,86400000),"max_cpu_time_ms":(1,86400000),"max_memory_bytes":(1048576,1099511627776),"max_read_bytes":(0,1099511627776),"max_write_bytes":(0,1099511627776),"max_output_bytes":(0,1073741824),"max_processes":(1,4096)}
    for key,(minimum,maximum) in limits.items():
        current=item[key]
        if isinstance(current,bool) or not isinstance(current,int) or not minimum<=current<=maximum:raise ValidationError(f"$.{key}","resource budget limit out of range")
    if item["max_cpu_time_ms"]>item["max_wall_time_ms"]*item["max_processes"]:raise ValidationError("$.max_cpu_time_ms","resource budget CPU time exceeds process-wall envelope")
    declared=_hash(item["budget_sha256"],"$.budget_sha256");unsigned={k:v for k,v in item.items() if k!="budget_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.budget_sha256","resource budget identity mismatch")
    return item


def validate_async_task(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","operation","arguments","resource_budget_sha256","idempotency_key_sha256","dependencies","state","authorize","apply","read_only","task_sha256"})
    if item["schema"]!="ailig.async-task/0.1" or item["state"]!="proposed" or item["authorize"] is not False or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or executable asynchronous task")
    _identifier(item["operation"],"$.operation");arguments=_object(item["arguments"],"$.arguments")
    if len(arguments)>32:raise ValidationError("$.arguments","too many asynchronous task arguments")
    for name,current in arguments.items():
        _identifier(name,f"$.arguments.{name}")
        if isinstance(current,float) or not (current is None or isinstance(current,(str,int,bool))):raise ValidationError(f"$.arguments.{name}","asynchronous task arguments must be scalar")
    _hash(item["resource_budget_sha256"],"$.resource_budget_sha256");_hash(item["idempotency_key_sha256"],"$.idempotency_key_sha256");dependencies=_array(item["dependencies"],"$.dependencies")
    if len(dependencies)>64:raise ValidationError("$.dependencies","too many asynchronous task dependencies")
    identities=[]
    for index,value_dependency in enumerate(dependencies):
        dependency=_object(value_dependency,f"$.dependencies[{index}]");_exact_keys(dependency,f"$.dependencies[{index}]",{"task_sha256","policy"});identities.append(_hash(dependency["task_sha256"],f"$.dependencies[{index}].task_sha256"))
        if dependency["policy"] not in {"require-success","require-completion","optional","continue-on-failure","cancel-with-parent"}:raise ValidationError(f"$.dependencies[{index}].policy","invalid asynchronous dependency policy")
    if identities!=sorted(set(identities)):raise ValidationError("$.dependencies","asynchronous task dependencies must be unique and sorted")
    declared=_hash(item["task_sha256"],"$.task_sha256");unsigned={k:v for k,v in item.items() if k!="task_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.task_sha256","asynchronous task identity mismatch")
    return item


def validate_executor_capacity(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","executor_id","observed_epoch_sha256","max_wall_time_ms","max_cpu_time_ms","max_memory_bytes","max_read_bytes","max_write_bytes","max_output_bytes","max_processes","queue_capacity","queue_depth","recovery_reserved","supports_hard_budget","read_only","capacity_sha256"})
    if item["schema"]!="ailig.executor-capacity/0.1" or item["read_only"] is not True or not isinstance(item["supports_hard_budget"],bool):raise ValidationError("$.schema","unsupported or mutating executor capacity")
    _identifier(item["executor_id"],"$.executor_id");_hash(item["observed_epoch_sha256"],"$.observed_epoch_sha256");limits={"max_wall_time_ms":(1,86400000),"max_cpu_time_ms":(1,86400000),"max_memory_bytes":(1048576,1099511627776),"max_read_bytes":(0,1099511627776),"max_write_bytes":(0,1099511627776),"max_output_bytes":(0,1073741824),"max_processes":(1,4096),"queue_capacity":(1,65536),"queue_depth":(0,65536),"recovery_reserved":(0,65535)}
    for key,(minimum,maximum) in limits.items():
        current=item[key]
        if isinstance(current,bool) or not isinstance(current,int) or not minimum<=current<=maximum:raise ValidationError(f"$.{key}","executor capacity limit out of range")
    if item["max_cpu_time_ms"]>item["max_wall_time_ms"]*item["max_processes"]:raise ValidationError("$.max_cpu_time_ms","executor CPU capacity exceeds process-wall envelope")
    if item["queue_depth"]>item["queue_capacity"] or item["recovery_reserved"]>=item["queue_capacity"]:raise ValidationError("$.queue_capacity","invalid executor queue capacity")
    declared=_hash(item["capacity_sha256"],"$.capacity_sha256");unsigned={k:v for k,v in item.items() if k!="capacity_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.capacity_sha256","executor capacity identity mismatch")
    return item


def validate_task_admission(value: Any) -> dict[str, Any]:
    item=_object(value,"$");schema=item.get("schema")
    common={"schema","task_sha256","resource_budget_sha256","capacity_sha256","decision","reason","enqueue","authorize","apply","read_only","admission_sha256"}
    if schema=="ailig.task-admission/0.1":
        _exact_keys(item,"$",common);hashes=("task_sha256","resource_budget_sha256","capacity_sha256");pairs={("accepted","capacity-available"),("deferred","general-queue-capacity-reserved"),("rejected-budget","hard-budget-unsupported"),("rejected-budget","budget-exceeds-capacity")}
    elif schema=="ailig.task-admission/0.2":
        _exact_keys(item,"$",common|{"schedule_sha256","observed_elapsed_ms"});hashes=("task_sha256","resource_budget_sha256","capacity_sha256","schedule_sha256");pairs={("accepted","capacity-and-schedule-available"),("deferred","not-yet-eligible"),("deferred","general-queue-capacity-reserved"),("rejected-budget","hard-budget-unsupported"),("rejected-budget","budget-exceeds-capacity"),("rejected-schedule","schedule-expired")}
        elapsed=item["observed_elapsed_ms"]
        if isinstance(elapsed,bool) or not isinstance(elapsed,int) or not 0<=elapsed<=604800000:raise ValidationError("$.observed_elapsed_ms","observed elapsed time out of range")
    else:raise ValidationError("$.schema","unsupported or effectful task admission")
    if item["enqueue"] is not False or item["authorize"] is not False or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or effectful task admission")
    for key in hashes:_hash(item[key],f"$.{key}")
    if (item["decision"],item["reason"]) not in pairs:raise ValidationError("$.decision","invalid task admission decision/reason pair")
    declared=_hash(item["admission_sha256"],"$.admission_sha256");unsigned={k:v for k,v in item.items() if k!="admission_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.admission_sha256","task admission identity mismatch")
    return item


def validate_task_schedule(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","observed_epoch_sha256","eligible_after_ms","deadline_ms","priority_class","criticality","cancellation_policy","cancellation_grace_ms","authorize","enqueue","read_only","schedule_sha256"})
    if item["schema"]!="ailig.task-schedule/0.1" or item["authorize"] is not False or item["enqueue"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or effectful task schedule")
    _hash(item["observed_epoch_sha256"],"$.observed_epoch_sha256")
    for key,minimum,maximum in (("eligible_after_ms",0,604800000),("deadline_ms",1,604800000),("cancellation_grace_ms",0,60000)):
        current=item[key]
        if isinstance(current,bool) or not isinstance(current,int) or not minimum<=current<=maximum:raise ValidationError(f"$.{key}","task schedule time out of range")
    if item["eligible_after_ms"]>=item["deadline_ms"]:raise ValidationError("$.deadline_ms","task deadline must follow eligibility")
    if item["priority_class"] not in {"background","normal","urgent"}:raise ValidationError("$.priority_class","invalid task priority class")
    if item["criticality"] not in {"cognitive","infrastructure","recovery"}:raise ValidationError("$.criticality","invalid task criticality")
    if item["cancellation_policy"] not in {"cooperative","terminate-after-grace"}:raise ValidationError("$.cancellation_policy","invalid task cancellation policy")
    if item["cancellation_policy"]=="cooperative" and item["cancellation_grace_ms"]!=0:raise ValidationError("$.cancellation_grace_ms","cooperative cancellation cannot declare termination grace")
    declared=_hash(item["schedule_sha256"],"$.schedule_sha256");unsigned={k:v for k,v in item.items() if k!="schedule_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.schedule_sha256","task schedule identity mismatch")
    return item


def validate_task_queue_entry(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","queue_id","task_sha256","admission_sha256","schedule_sha256","idempotency_key_sha256","observed_epoch_sha256","queued_elapsed_ms","state","authorize","apply","read_only","entry_sha256"})
    if item["schema"]!="ailig.task-queue-entry/0.1" or item["state"]!="queued" or item["authorize"] is not False or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or effectful task queue entry")
    _identifier(item["queue_id"],"$.queue_id")
    for key in ("task_sha256","admission_sha256","schedule_sha256","idempotency_key_sha256","observed_epoch_sha256"):_hash(item[key],f"$.{key}")
    elapsed=item["queued_elapsed_ms"]
    if isinstance(elapsed,bool) or not isinstance(elapsed,int) or not 0<=elapsed<=604800000:raise ValidationError("$.queued_elapsed_ms","queued elapsed time out of range")
    declared=_hash(item["entry_sha256"],"$.entry_sha256");unsigned={k:v for k,v in item.items() if k!="entry_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.entry_sha256","task queue entry identity mismatch")
    return item


def validate_task_queue_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","entries","total","criticality_counts","read_only","inventory_sha256"})
    if item["schema"]!="ailig.task-queue-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating task queue inventory")
    entries=_array(item["entries"],"$.entries")
    if len(entries)>65536:raise ValidationError("$.entries","too many task queue entries")
    identities=[];counts={"cognitive":0,"infrastructure":0,"recovery":0}
    for index,value_entry in enumerate(entries):
        pair=_object(value_entry,f"$.entries[{index}]");_exact_keys(pair,f"$.entries[{index}]",{"entry","schedule"});entry=validate_task_queue_entry(pair["entry"]);schedule=validate_task_schedule(pair["schedule"])
        if entry["schedule_sha256"]!=schedule["schedule_sha256"] or entry["observed_epoch_sha256"]!=schedule["observed_epoch_sha256"]:raise ValidationError(f"$.entries[{index}]","task queue schedule binding mismatch")
        identities.append(entry["entry_sha256"]);counts[schedule["criticality"]]+=1
    if identities!=sorted(set(identities)):raise ValidationError("$.entries","task queue entries must be unique and sorted")
    total=item["total"]
    if isinstance(total,bool) or not isinstance(total,int) or total!=len(entries):raise ValidationError("$.total","task queue inventory total mismatch")
    declared_counts=_object(item["criticality_counts"],"$.criticality_counts");_exact_keys(declared_counts,"$.criticality_counts",set(counts))
    if declared_counts!=counts:raise ValidationError("$.criticality_counts","task queue inventory counts mismatch")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","task queue inventory identity mismatch")
    return item


def validate_task_queue_selection(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","inventory_sha256","observed_epoch_sha256","observed_elapsed_ms","max_priority_burst","consecutive_priority_picks","found","selected_entry_sha256","reason","next_consecutive_priority_picks","dequeue","authorize","read_only","selection_sha256"})
    if item["schema"]!="ailig.task-queue-selection/0.1" or item["dequeue"] is not False or item["authorize"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or effectful task queue selection")
    _hash(item["inventory_sha256"],"$.inventory_sha256");_hash(item["observed_epoch_sha256"],"$.observed_epoch_sha256")
    for key,minimum,maximum in (("observed_elapsed_ms",0,604800000),("max_priority_burst",1,1024),("consecutive_priority_picks",0,1024),("next_consecutive_priority_picks",0,1024)):
        current=item[key]
        if isinstance(current,bool) or not isinstance(current,int) or not minimum<=current<=maximum:raise ValidationError(f"$.{key}","task queue selection integer out of range")
    if item["consecutive_priority_picks"]>item["max_priority_burst"] or item["next_consecutive_priority_picks"]>item["max_priority_burst"]:raise ValidationError("$.max_priority_burst","task queue priority burst state is inconsistent")
    found=item["found"]
    if not isinstance(found,bool):raise ValidationError("$.found","task queue selection found must be boolean")
    selected=item["selected_entry_sha256"];reason=item["reason"]
    if found:
        _hash(selected,"$.selected_entry_sha256")
        if reason not in {"recovery-first","priority-order","priority-burst-relief"}:raise ValidationError("$.reason","invalid found task queue selection reason")
    elif selected is not None or reason!="no-eligible-task":raise ValidationError("$.selected_entry_sha256","empty task queue selection must be canonical")
    declared=_hash(item["selection_sha256"],"$.selection_sha256");unsigned={k:v for k,v in item.items() if k!="selection_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.selection_sha256","task queue selection identity mismatch")
    return item


def validate_task_queue_claim(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","sequence","previous_claim_sha256","queue_entry_sha256","selection_sha256","executor_id","capacity_sha256","observed_epoch_sha256","claimed_elapsed_ms","lease_deadline_ms","fairness_before","fairness_after","state","start","authorize","apply","read_only","claim_sha256"})
    if item["schema"]!="ailig.task-queue-claim/0.1" or item["state"]!="claimed" or item["start"] is not False or item["authorize"] is not False or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or executing task queue claim")
    sequence=item["sequence"]
    if isinstance(sequence,bool) or not isinstance(sequence,int) or not 0<=sequence<=4294967295:raise ValidationError("$.sequence","task queue claim sequence out of range")
    previous=item["previous_claim_sha256"]
    if previous is not None:_hash(previous,"$.previous_claim_sha256")
    if (sequence==0)!=(previous is None):raise ValidationError("$.previous_claim_sha256","task queue claim predecessor mismatch")
    for key in ("queue_entry_sha256","selection_sha256","capacity_sha256","observed_epoch_sha256"):_hash(item[key],f"$.{key}")
    _identifier(item["executor_id"],"$.executor_id")
    for key,minimum,maximum in (("claimed_elapsed_ms",0,604800000),("lease_deadline_ms",1,604800000),("fairness_before",0,1024),("fairness_after",0,1024)):
        current=item[key]
        if isinstance(current,bool) or not isinstance(current,int) or not minimum<=current<=maximum:raise ValidationError(f"$.{key}","task queue claim integer out of range")
    if item["lease_deadline_ms"]<=item["claimed_elapsed_ms"]:raise ValidationError("$.lease_deadline_ms","task queue claim lease must follow claim")
    declared=_hash(item["claim_sha256"],"$.claim_sha256");unsigned={k:v for k,v in item.items() if k!="claim_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.claim_sha256","task queue claim identity mismatch")
    return item


def validate_task_queue_claim_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","observed_epoch_sha256","observed_elapsed_ms","entries","total","status_counts","read_only","inventory_sha256"})
    if item["schema"]!="ailig.task-queue-claim-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating task queue claim inventory")
    epoch=_hash(item["observed_epoch_sha256"],"$.observed_epoch_sha256");elapsed=item["observed_elapsed_ms"]
    if isinstance(elapsed,bool) or not isinstance(elapsed,int) or not 0<=elapsed<=604800000:raise ValidationError("$.observed_elapsed_ms","observed elapsed time out of range")
    entries=_array(item["entries"],"$.entries")
    if len(entries)>65536:raise ValidationError("$.entries","too many task queue claims")
    previous=None;seen=set();counts={"active":0,"expired":0,"stale-epoch":0}
    for index,value_entry in enumerate(entries):
        pair=_object(value_entry,f"$.entries[{index}]");_exact_keys(pair,f"$.entries[{index}]",{"claim","status"});claim=validate_task_queue_claim(pair["claim"])
        if claim["sequence"]!=index or claim["previous_claim_sha256"]!=previous or claim["queue_entry_sha256"] in seen:raise ValidationError(f"$.entries[{index}]","task queue claim chain is invalid")
        previous=claim["claim_sha256"];seen.add(claim["queue_entry_sha256"]);expected="stale-epoch" if claim["observed_epoch_sha256"]!=epoch else ("active" if elapsed<claim["lease_deadline_ms"] else "expired")
        if pair["status"]!=expected:raise ValidationError(f"$.entries[{index}].status","task queue claim status mismatch")
        counts[expected]+=1
    if item["total"]!=len(entries) or isinstance(item["total"],bool):raise ValidationError("$.total","task queue claim inventory total mismatch")
    declared_counts=_object(item["status_counts"],"$.status_counts");_exact_keys(declared_counts,"$.status_counts",set(counts))
    if declared_counts!=counts:raise ValidationError("$.status_counts","task queue claim inventory counts mismatch")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","task queue claim inventory identity mismatch")
    return item


def validate_task_start_request(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","claim_sha256","claim_inventory_sha256","consumption_sha256","principal","executor_id","backend_operation","state","authorized","start","apply","read_only","request_sha256"})
    if item["schema"]!="ailig.task-start-request/0.1" or item["backend_operation"]!="process.start" or item["state"]!="dispatch-requested" or item["authorized"] is not True or item["start"] is not False or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or executing task start request")
    for key in ("claim_sha256","claim_inventory_sha256","consumption_sha256"):_hash(item[key],f"$.{key}")
    if not isinstance(item["principal"],str) or not re.fullmatch(r"principal\.[0-9a-f]{32}",item["principal"]):raise ValidationError("$.principal","invalid principal identity")
    _identifier(item["executor_id"],"$.executor_id");declared=_hash(item["request_sha256"],"$.request_sha256");unsigned={k:v for k,v in item.items() if k!="request_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.request_sha256","task start request identity mismatch")
    return item


def validate_task_backend_start_evidence(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","request_sha256","claim_sha256","executor_id","observed_epoch_sha256","started_elapsed_ms","backend_instance_sha256","process_identity_sha256","control_channel_sha256","observation_sha256","observed_running","exit_observed","read_only","evidence_sha256"})
    if item["schema"]!="ailig.task-backend-start-evidence/0.1" or item["observed_running"] is not True or item["exit_observed"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported backend start evidence")
    _identifier(item["executor_id"],"$.executor_id")
    for key in ("request_sha256","claim_sha256","observed_epoch_sha256","backend_instance_sha256","process_identity_sha256","control_channel_sha256","observation_sha256"):_hash(item[key],f"$.{key}")
    elapsed=item["started_elapsed_ms"]
    if isinstance(elapsed,bool) or not isinstance(elapsed,int) or not 0<=elapsed<=604800000:raise ValidationError("$.started_elapsed_ms","backend start time out of range")
    declared=_hash(item["evidence_sha256"],"$.evidence_sha256");unsigned={k:v for k,v in item.items() if k!="evidence_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.evidence_sha256","backend start evidence identity mismatch")
    return item


def validate_task_running_receipt(value: Any) -> dict[str, Any]:
    item=_object(value,"$");schema=item.get("schema");common={"schema","request_sha256","claim_sha256","evidence_sha256","executor_id","process_identity_sha256","control_channel_sha256","state","start","apply","read_only","receipt_sha256"}
    if schema=="ailig.task-running-receipt/0.1":_exact_keys(item,"$",common)
    elif schema=="ailig.task-running-receipt/0.2":
        _exact_keys(item,"$",common|{"attestation_sha256","trust_evaluation_sha256","trusted"})
        if item["trusted"] is not True:raise ValidationError("$.trusted","running receipt 0.2 requires trusted evaluation")
        _hash(item["attestation_sha256"],"$.attestation_sha256");_hash(item["trust_evaluation_sha256"],"$.trust_evaluation_sha256")
    else:raise ValidationError("$.schema","unsupported task running receipt")
    if item["state"]!="running" or item["start"] is not True or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported task running receipt")
    _identifier(item["executor_id"],"$.executor_id")
    for key in ("request_sha256","claim_sha256","evidence_sha256","process_identity_sha256","control_channel_sha256"):_hash(item[key],f"$.{key}")
    declared=_hash(item["receipt_sha256"],"$.receipt_sha256");unsigned={k:v for k,v in item.items() if k!="receipt_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.receipt_sha256","task running receipt identity mismatch")
    return item


def validate_task_process_outcome(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","running_receipt_sha256","executor_id","process_identity_sha256","control_channel_sha256","observed_elapsed_ms","termination","exit_code","success","cancelled","deadline_exceeded","terminal","read_only","outcome_sha256"})
    if item["schema"]!="ailig.task-process-outcome/0.1" or item["terminal"] is not True or item["read_only"] is not True:raise ValidationError("$.schema","unsupported task process outcome")
    _hash(item["running_receipt_sha256"],"$.running_receipt_sha256");_identifier(item["executor_id"],"$.executor_id");_hash(item["process_identity_sha256"],"$.process_identity_sha256");_hash(item["control_channel_sha256"],"$.control_channel_sha256")
    elapsed=item["observed_elapsed_ms"];code=item["exit_code"]
    if isinstance(elapsed,bool) or not isinstance(elapsed,int) or not 0<=elapsed<=604800000:raise ValidationError("$.observed_elapsed_ms","process outcome time out of range")
    if isinstance(code,bool) or not isinstance(code,int) or not -2147483648<=code<=2147483647:raise ValidationError("$.exit_code","process exit code out of range")
    states={"completed":(True,False,False),"failed":(False,False,False),"cancelled":(False,True,False),"deadline":(False,False,True)}
    expected=states.get(item["termination"])
    if expected is None or (item["success"],item["cancelled"],item["deadline_exceeded"])!=expected or ((item["termination"]=="completed")!=(code==0)):raise ValidationError("$.termination","process outcome state mismatch")
    declared=_hash(item["outcome_sha256"],"$.outcome_sha256");unsigned={k:v for k,v in item.items() if k!="outcome_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.outcome_sha256","task process outcome identity mismatch")
    return item


def validate_task_process_identity(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","pid","platform","start_token","executable_sha256","observer_nonce","read_only","identity_sha256"})
    if item["schema"]!="ailig.task-process-identity/0.1" or item["platform"] not in {"windows","linux"} or item["read_only"] is not True:raise ValidationError("$.schema","unsupported task process identity")
    pid=item["pid"]
    if isinstance(pid,bool) or not isinstance(pid,int) or not 1<=pid<=4294967295:raise ValidationError("$.pid","invalid process id")
    if not isinstance(item["start_token"],str) or not re.fullmatch(r"[0-9]{1,32}",item["start_token"]):raise ValidationError("$.start_token","invalid process start token")
    _hash(item["executable_sha256"],"$.executable_sha256");_hash(item["observer_nonce"],"$.observer_nonce")
    declared=_hash(item["identity_sha256"],"$.identity_sha256");unsigned={k:v for k,v in item.items() if k!="identity_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.identity_sha256","task process identity mismatch")
    return item


def validate_task_process_reconciliation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","entries","count","mutated","read_only","reconciliation_sha256"})
    if item["schema"]!="ailig.task-process-reconciliation/0.1" or item["mutated"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating process reconciliation")
    actions={"running":"live-unmanaged","gone":"terminal-unobserved","reused-or-changed":"identity-conflict","identity-unavailable":"manual-reconciliation"};entries=[]
    for index,raw in enumerate(_array(item["entries"],"$.entries")):
        entry=_object(raw,f"$.entries[{index}]");_exact_keys(entry,f"$.entries[{index}]",{"request_sha256","running_receipt_sha256","process_identity_sha256","state","reattachable","action"})
        _hash(entry["request_sha256"],f"$.entries[{index}].request_sha256");_hash(entry["running_receipt_sha256"],f"$.entries[{index}].running_receipt_sha256")
        if entry["process_identity_sha256"] is not None:_hash(entry["process_identity_sha256"],f"$.entries[{index}].process_identity_sha256")
        if entry["state"] not in actions or entry["action"]!=actions[entry["state"]] or entry["reattachable"] is not False:raise ValidationError(f"$.entries[{index}]","invalid process reconciliation classification")
        if (entry["state"]=="identity-unavailable")!=(entry["process_identity_sha256"] is None):raise ValidationError(f"$.entries[{index}]","process reconciliation identity mismatch")
        entries.append(entry)
    identities=[entry["request_sha256"] for entry in entries]
    if len(entries)>65536 or identities!=sorted(set(identities)):raise ValidationError("$.entries","process reconciliation entries must be unique and sorted")
    if isinstance(item["count"],bool) or not isinstance(item["count"],int) or item["count"]!=len(entries):raise ValidationError("$.count","process reconciliation count mismatch")
    declared=_hash(item["reconciliation_sha256"],"$.reconciliation_sha256");unsigned={k:v for k,v in item.items() if k!="reconciliation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.reconciliation_sha256","process reconciliation identity mismatch")
    return item


def validate_task_process_adoption_request(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","reconciliation_sha256","request_sha256","running_receipt_sha256","process_identity_sha256","consumption_sha256","principal","executor_id","state","authorized","adopted","mutated","read_only","adoption_request_sha256"})
    if item["schema"]!="ailig.task-process-adoption-request/0.1" or item["state"]!="adoption-requested" or item["authorized"] is not True or item["adopted"] is not False or item["mutated"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported or mutating process adoption request")
    for key in ("reconciliation_sha256","request_sha256","running_receipt_sha256","process_identity_sha256","consumption_sha256"):_hash(item[key],f"$.{key}")
    if not isinstance(item["principal"],str) or not re.fullmatch(r"principal\.[0-9a-f]{32}",item["principal"]):raise ValidationError("$.principal","invalid principal identity")
    _identifier(item["executor_id"],"$.executor_id");declared=_hash(item["adoption_request_sha256"],"$.adoption_request_sha256");unsigned={k:v for k,v in item.items() if k!="adoption_request_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.adoption_request_sha256","process adoption request identity mismatch")
    return item


def validate_task_process_adoption_evidence(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","adoption_request_sha256","process_identity_sha256","platform","handle_instance_sha256","rights","identity_revalidated","control_handle_opened","adopted","effect","read_only","evidence_sha256"})
    if item["schema"]!="ailig.task-process-adoption-evidence/0.1" or item["platform"]!="windows" or item["rights"]!=["query","synchronize","terminate"] or item["identity_revalidated"] is not True or item["control_handle_opened"] is not True or item["adopted"] is not True or item["effect"] is not True or item["read_only"] is not False:raise ValidationError("$.schema","unsupported process adoption evidence")
    for key in ("adoption_request_sha256","process_identity_sha256","handle_instance_sha256"):_hash(item[key],f"$.{key}")
    declared=_hash(item["evidence_sha256"],"$.evidence_sha256");unsigned={k:v for k,v in item.items() if k!="evidence_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.evidence_sha256","process adoption evidence identity mismatch")
    return item


def validate_task_process_adoption_attestation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","evidence","algorithm","public_key","signature","read_only","attestation_sha256"})
    if item["schema"]!="ailig.task-process-adoption-attestation/0.1" or item["algorithm"]!="ed25519" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported process adoption attestation")
    validate_task_process_adoption_evidence(item["evidence"]);public=_hash(item["public_key"],"$.public_key");signature=item["signature"]
    if not isinstance(signature,str) or not re.fullmatch(r"[0-9a-f]{128}",signature):raise ValidationError("$.signature","must be a lowercase Ed25519 signature")
    signed={k:v for k,v in item.items() if k not in {"signature","attestation_sha256"}}
    if not verify_ed25519(bytes.fromhex(public),canonical_bytes(signed),bytes.fromhex(signature)):raise ValidationError("$.signature","Ed25519 process adoption attestation verification failed")
    declared=_hash(item["attestation_sha256"],"$.attestation_sha256");unsigned={k:v for k,v in item.items() if k!="attestation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.attestation_sha256","process adoption attestation identity mismatch")
    return item
def validate_task_process_adoption_trust_evaluation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","policy_sha256","adoption_request_sha256","attestation_sha256","executor_id","public_key","status","reason","read_only","evaluation_sha256"})
    if item["schema"]!="ailig.task-process-adoption-trust-evaluation/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported process adoption trust evaluation")
    for key in ("policy_sha256","adoption_request_sha256","attestation_sha256","public_key"):_hash(item[key],f"$.{key}")
    _identifier(item["executor_id"],"$.executor_id")
    if (item["status"],item["reason"]) not in {("trusted","trusted-key"),("untrusted","untrusted-key"),("untrusted","executor-mismatch")}:raise ValidationError("$.status","invalid process adoption trust result")
    declared=_hash(item["evaluation_sha256"],"$.evaluation_sha256");unsigned={k:v for k,v in item.items() if k!="evaluation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.evaluation_sha256","process adoption trust evaluation identity mismatch")
    return item
def validate_task_adopted_control_receipt(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","adoption_request_sha256","adoption_evidence_sha256","attestation_sha256","trust_evaluation_sha256","executor_id","process_identity_sha256","handle_instance_sha256","state","trusted","control_available","apply","read_only","receipt_sha256"})
    if item["schema"]!="ailig.task-adopted-control-receipt/0.1" or item["state"]!="adopted-control" or item["trusted"] is not True or item["control_available"] is not True or item["apply"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported adopted control receipt")
    for key in ("adoption_request_sha256","adoption_evidence_sha256","attestation_sha256","trust_evaluation_sha256","process_identity_sha256","handle_instance_sha256"):_hash(item[key],f"$.{key}")
    _identifier(item["executor_id"],"$.executor_id");declared=_hash(item["receipt_sha256"],"$.receipt_sha256");unsigned={k:v for k,v in item.items() if k!="receipt_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.receipt_sha256","adopted control receipt identity mismatch")
    return item
def validate_task_adopted_termination_receipt(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","adoption_request_sha256","adopted_control_receipt_sha256","termination_consumption_sha256","process_outcome_sha256","executor_id","process_identity_sha256","termination","exit_code","effect","terminal","read_only","receipt_sha256"})
    if item["schema"]!="ailig.task-adopted-termination-receipt/0.1" or item["termination"] not in {"failed","cancelled","deadline"} or item["effect"] is not True or item["terminal"] is not True or item["read_only"] is not True:raise ValidationError("$.schema","unsupported adopted termination receipt")
    for key in ("adoption_request_sha256","adopted_control_receipt_sha256","termination_consumption_sha256","process_outcome_sha256","process_identity_sha256"):_hash(item[key],f"$.{key}")
    _identifier(item["executor_id"],"$.executor_id");code=item["exit_code"]
    if isinstance(code,bool) or not isinstance(code,int) or not -2147483648<=code<=2147483647:raise ValidationError("$.exit_code","must be a signed 32-bit integer")
    declared=_hash(item["receipt_sha256"],"$.receipt_sha256");unsigned={k:v for k,v in item.items() if k!="receipt_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.receipt_sha256","adopted termination receipt identity mismatch")
    return item
def validate_task_adopted_termination_intent(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","adoption_request_sha256","adopted_control_receipt_sha256","termination_consumption_sha256","executor_id","process_identity_sha256","exit_code","state","effect","terminal","read_only","intent_sha256"})
    if item["schema"]!="ailig.task-adopted-termination-intent/0.1" or item["state"]!="termination-intent" or item["effect"] is not True or item["terminal"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported adopted termination intent")
    for key in ("adoption_request_sha256","adopted_control_receipt_sha256","termination_consumption_sha256","process_identity_sha256"):_hash(item[key],f"$.{key}")
    _identifier(item["executor_id"],"$.executor_id");code=item["exit_code"]
    if isinstance(code,bool) or not isinstance(code,int) or not -2147483648<=code<=2147483647:raise ValidationError("$.exit_code","must be a signed 32-bit integer")
    declared=_hash(item["intent_sha256"],"$.intent_sha256");unsigned={k:v for k,v in item.items() if k!="intent_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.intent_sha256","adopted termination intent identity mismatch")
    return item
def validate_task_adopted_termination_reconciliation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","adoption_request_sha256","termination_intent_sha256","process_identity_sha256","observation","action","retry_automatic","mutated","read_only","reconciliation_sha256"});actions={"running":"manual-review","gone":"terminal-outcome-missing","reused-or-changed":"identity-conflict"}
    if item["schema"]!="ailig.task-adopted-termination-reconciliation/0.1" or actions.get(item["observation"])!=item["action"] or item["retry_automatic"] is not False or item["mutated"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported adopted termination reconciliation")
    for key in ("adoption_request_sha256","termination_intent_sha256","process_identity_sha256"):_hash(item[key],f"$.{key}")
    declared=_hash(item["reconciliation_sha256"],"$.reconciliation_sha256");unsigned={k:v for k,v in item.items() if k!="reconciliation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.reconciliation_sha256","adopted termination reconciliation identity mismatch")
    return item
def validate_task_adopted_termination_resolution(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","adoption_request_sha256","termination_reconciliation_sha256","resolution_consumption_sha256","executor_id","process_identity_sha256","observation","resolution","state","closed","effect","read_only","resolution_sha256"});mapping={"running":("retain-pending","pending",False),"gone":("close-terminal-unobserved","resolved-unobserved",True),"reused-or-changed":("quarantine-identity-conflict","resolved-conflict",True)}
    if item["schema"]!="ailig.task-adopted-termination-resolution/0.1" or mapping.get(item["observation"])!=(item["resolution"],item["state"],item["closed"]) or item["effect"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported adopted termination resolution")
    for key in ("adoption_request_sha256","termination_reconciliation_sha256","resolution_consumption_sha256","process_identity_sha256"):_hash(item[key],f"$.{key}")
    _identifier(item["executor_id"],"$.executor_id");declared=_hash(item["resolution_sha256"],"$.resolution_sha256");unsigned={k:v for k,v in item.items() if k!="resolution_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.resolution_sha256","adopted termination resolution identity mismatch")
    return item
def validate_task_process_adoption_inventory(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","observed_elapsed_ms","entries","counts","read_only","inventory_sha256"});statuses={"authorized","adopted","attested","evaluated","controlled","termination-pending","termination-pending:running","termination-pending:gone","termination-pending:reused-or-changed","pending","resolved-unobserved","resolved-conflict","cancelled","failed","deadline"};closed={"resolved-unobserved","resolved-conflict","cancelled","failed","deadline"};pending={"termination-pending","termination-pending:running","termination-pending:gone","termination-pending:reused-or-changed","pending"};resolved={"resolved-unobserved","resolved-conflict"};terminal={"cancelled","failed","deadline"}
    if item["schema"]!="ailig.task-process-adoption-inventory/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported process adoption inventory")
    elapsed=item["observed_elapsed_ms"]
    if isinstance(elapsed,bool) or not isinstance(elapsed,int) or not 0<=elapsed<=604800000:raise ValidationError("$.observed_elapsed_ms","invalid observation time")
    entries=_array(item["entries"],"$.entries")
    if len(entries)>65536:raise ValidationError("$.entries","too many adoption entries")
    keys=[]
    for index,raw in enumerate(entries):
        entry=_object(raw,f"$.entries[{index}]");_exact_keys(entry,f"$.entries[{index}]",{"adoption_request_sha256","process_identity_sha256","status","head_sha256","open"});keys.append(_hash(entry["adoption_request_sha256"],f"$.entries[{index}].adoption_request_sha256"));_hash(entry["process_identity_sha256"],f"$.entries[{index}].process_identity_sha256");_hash(entry["head_sha256"],f"$.entries[{index}].head_sha256")
        if entry["status"] not in statuses or entry["open"] is not (entry["status"] not in closed):raise ValidationError(f"$.entries[{index}].status","invalid adoption inventory state")
    if keys!=sorted(set(keys)):raise ValidationError("$.entries","adoption inventory entries must be unique and sorted")
    counts=_object(item["counts"],"$.counts");_exact_keys(counts,"$.counts",{"total","open","pending","resolved","terminal"});expected={"total":len(entries),"open":sum(entry["open"] for entry in entries),"pending":sum(entry["status"] in pending for entry in entries),"resolved":sum(entry["status"] in resolved for entry in entries),"terminal":sum(entry["status"] in terminal for entry in entries)}
    if counts!=expected:raise ValidationError("$.counts","adoption inventory counts mismatch")
    declared=_hash(item["inventory_sha256"],"$.inventory_sha256");unsigned={k:v for k,v in item.items() if k!="inventory_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.inventory_sha256","process adoption inventory identity mismatch")
    return item
def validate_task_process_adoption_inventory_diff(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","previous_inventory_sha256","current_inventory_sha256","transitions","counts","changed","read_only","diff_sha256"})
    if item["schema"]!="ailig.task-process-adoption-inventory-diff/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported process adoption inventory diff")
    if item["previous_inventory_sha256"] is not None:_hash(item["previous_inventory_sha256"],"$.previous_inventory_sha256")
    _hash(item["current_inventory_sha256"],"$.current_inventory_sha256");transitions=_array(item["transitions"],"$.transitions")
    if len(transitions)>65536:raise ValidationError("$.transitions","too many inventory transitions")
    keys=[];kinds={"added":0,"changed":0,"removed":0}
    for index,raw in enumerate(transitions):
        path=f"$.transitions[{index}]";entry=_object(raw,path);_exact_keys(entry,path,{"adoption_request_sha256","kind","from_status","to_status","from_head_sha256","to_head_sha256"});keys.append(_hash(entry["adoption_request_sha256"],f"{path}.adoption_request_sha256"));kind=entry["kind"]
        if kind not in kinds:raise ValidationError(f"{path}.kind","invalid inventory transition kind")
        kinds[kind]+=1
        for name in ("from_head_sha256","to_head_sha256"):
            if entry[name] is not None:_hash(entry[name],f"{path}.{name}")
        if (kind=="added")!=(entry["from_status"] is None and entry["from_head_sha256"] is None) or (kind=="removed")!=(entry["to_status"] is None and entry["to_head_sha256"] is None):raise ValidationError(path,"inventory transition shape mismatch")
        if kind=="changed" and (entry["from_status"] is None or entry["to_status"] is None or entry["from_head_sha256"] is None or entry["to_head_sha256"] is None):raise ValidationError(path,"changed transition is incomplete")
    if keys!=sorted(set(keys)):raise ValidationError("$.transitions","inventory transitions must be unique and sorted")
    counts=_object(item["counts"],"$.counts");_exact_keys(counts,"$.counts",{"added","changed","removed","total"});expected={**kinds,"total":len(transitions)}
    if counts!=expected or item["changed"] is not bool(transitions):raise ValidationError("$.counts","inventory diff counts mismatch")
    declared=_hash(item["diff_sha256"],"$.diff_sha256");unsigned={k:v for k,v in item.items() if k!="diff_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.diff_sha256","process adoption inventory diff identity mismatch")
    return item
def validate_task_process_adoption_watchdog_evaluation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","inventory_diff_sha256","severity","alerts","counts","effect","read_only","evaluation_sha256"});levels={"info","warning","critical"};reasons={"chain-added","state-changed","termination-pending","terminal-outcome-missing","identity-conflict","chain-removed"}
    if item["schema"]!="ailig.task-process-adoption-watchdog-evaluation/0.1" or item["effect"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported process adoption watchdog evaluation")
    _hash(item["inventory_diff_sha256"],"$.inventory_diff_sha256");alerts=_array(item["alerts"],"$.alerts")
    if len(alerts)>65536:raise ValidationError("$.alerts","too many watchdog alerts")
    keys=[]
    for index,raw in enumerate(alerts):
        path=f"$.alerts[{index}]";alert=_object(raw,path);_exact_keys(alert,path,{"adoption_request_sha256","severity","reason","route","action"});keys.append(_hash(alert["adoption_request_sha256"],f"{path}.adoption_request_sha256"))
        if alert["severity"] not in levels or alert["reason"] not in reasons or alert["route"] not in {"orchestrator","operator"} or alert["action"]!="notify-only":raise ValidationError(path,"invalid watchdog alert")
    if keys!=sorted(set(keys)):raise ValidationError("$.alerts","watchdog alerts must be unique and sorted")
    counts=_object(item["counts"],"$.counts");_exact_keys(counts,"$.counts",{"info","warning","critical","total"});expected={level:sum(alert["severity"]==level for alert in alerts) for level in ("info","warning","critical")};expected["total"]=len(alerts);overall=next((level for level in ("critical","warning","info") if expected[level]),"none")
    if counts!=expected or item["severity"]!=overall:raise ValidationError("$.counts","watchdog severity counts mismatch")
    declared=_hash(item["evaluation_sha256"],"$.evaluation_sha256");unsigned={k:v for k,v in item.items() if k!="evaluation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.evaluation_sha256","watchdog evaluation identity mismatch")
    return item
def validate_task_process_adoption_watchdog_acknowledgement(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","watchdog_evaluation_sha256","acknowledgement_consumption_sha256","principal","namespace","severity","alert_count","state","effect","read_only","acknowledgement_sha256"})
    if item["schema"]!="ailig.task-process-adoption-watchdog-acknowledgement/0.1" or item["namespace"]!="watchdog.process-adoption" or item["severity"] not in {"none","info","warning","critical"} or item["state"]!="acknowledged" or item["effect"] is not False or item["read_only"] is not True:raise ValidationError("$.schema","unsupported watchdog acknowledgement")
    _hash(item["watchdog_evaluation_sha256"],"$.watchdog_evaluation_sha256");_hash(item["acknowledgement_consumption_sha256"],"$.acknowledgement_consumption_sha256");_string(item["principal"],"$.principal");count=item["alert_count"]
    if isinstance(count,bool) or not isinstance(count,int) or not 0<=count<=65536:raise ValidationError("$.alert_count","invalid watchdog alert count")
    declared=_hash(item["acknowledgement_sha256"],"$.acknowledgement_sha256");unsigned={k:v for k,v in item.items() if k!="acknowledgement_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.acknowledgement_sha256","watchdog acknowledgement identity mismatch")
    return item
def validate_task_process_adoption_watchdog_backlog(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","observed_elapsed_ms","entries","counts","read_only","backlog_sha256"})
    if item["schema"]!="ailig.task-process-adoption-watchdog-backlog/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported watchdog backlog")
    elapsed=item["observed_elapsed_ms"]
    if isinstance(elapsed,bool) or not isinstance(elapsed,int) or not 0<=elapsed<=604800000:raise ValidationError("$.observed_elapsed_ms","invalid backlog observation time")
    entries=_array(item["entries"],"$.entries")
    if len(entries)>65536:raise ValidationError("$.entries","too many backlog entries")
    keys=[]
    for index,raw in enumerate(entries):
        path=f"$.entries[{index}]";entry=_object(raw,path);_exact_keys(entry,path,{"watchdog_evaluation_sha256","severity","alert_count","status","head_sha256"});keys.append(_hash(entry["watchdog_evaluation_sha256"],f"{path}.watchdog_evaluation_sha256"));_hash(entry["head_sha256"],f"{path}.head_sha256")
        if entry["severity"] not in {"none","info","warning","critical"} or entry["status"] not in {"pending","acknowledged"}:raise ValidationError(path,"invalid watchdog backlog entry")
        count=entry["alert_count"]
        if isinstance(count,bool) or not isinstance(count,int) or not 0<=count<=65536:raise ValidationError(f"{path}.alert_count","invalid alert count")
    if keys!=sorted(set(keys)):raise ValidationError("$.entries","backlog entries must be unique and sorted")
    counts=_object(item["counts"],"$.counts");_exact_keys(counts,"$.counts",{"total","pending","acknowledged","pending_info","pending_warning","pending_critical"});expected={"total":len(entries),"pending":sum(e["status"]=="pending" for e in entries),"acknowledged":sum(e["status"]=="acknowledged" for e in entries),"pending_info":sum(e["status"]=="pending" and e["severity"]=="info" for e in entries),"pending_warning":sum(e["status"]=="pending" and e["severity"]=="warning" for e in entries),"pending_critical":sum(e["status"]=="pending" and e["severity"]=="critical" for e in entries)}
    if counts!=expected:raise ValidationError("$.counts","watchdog backlog counts mismatch")
    declared=_hash(item["backlog_sha256"],"$.backlog_sha256");unsigned={k:v for k,v in item.items() if k!="backlog_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.backlog_sha256","watchdog backlog identity mismatch")
    return item
_TYPE_PROFILES={"pure","hosted","systems","freestanding"}
_TYPE_PRIMITIVES={"unit","bool","u8","u16","u32","u64","u128","i8","i16","i32","i64","i128","f32","f64","char","address"}
def _validate_type_node(node:Any,profile:str,path:str,depth:int=0,version:int=2)->dict[str,Any]:
    if depth>128:raise ValidationError(path,"type nesting exceeds limit")
    item=_object(node,path);kind=item.get("kind")
    if kind in {"bytes","string"}:
        if version < 3:raise ValidationError(f"{path}.kind","unknown type constructor")
        if kind=="bytes":
            _exact_keys(item,path,{"kind","max_bytes"})
        else:
            _exact_keys(item,path,{"kind","max_utf8_bytes","normalization"})
            if item["normalization"]!="none":raise ValidationError(f"{path}.normalization","implicit Unicode normalization is forbidden")
        key="max_bytes" if kind=="bytes" else "max_utf8_bytes";capacity=item[key]
        if isinstance(capacity,bool) or not isinstance(capacity,int) or not 0<=capacity<=1048576:raise ValidationError(f"{path}.{key}","bounded value capacity is outside bootstrap limit")
    elif kind=="primitive":
        _exact_keys(item,path,{"kind","name"});name=item["name"]
        if name not in _TYPE_PRIMITIVES or (name=="address" and profile not in {"systems","freestanding"}):raise ValidationError(f"{path}.name","primitive is unavailable in profile")
    elif kind=="array":
        _exact_keys(item,path,{"kind","element","length"});_validate_type_node(item["element"],profile,f"{path}.element",depth+1,version);length=item["length"]
        if isinstance(length,bool) or not isinstance(length,int) or not 0<=length<=18446744073709551615:raise ValidationError(f"{path}.length","invalid array length")
    elif kind in {"slice","option"}:
        _exact_keys(item,path,{"kind","value" if kind=="option" else "element"})
        if kind=="slice" and profile=="pure":raise ValidationError(path,"slice is unavailable in pure profile")
        key="value" if kind=="option" else "element";_validate_type_node(item[key],profile,f"{path}.{key}",depth+1,version)
    elif kind=="tuple":
        _exact_keys(item,path,{"kind","elements"});elements=_array(item["elements"],f"{path}.elements")
        if len(elements)>65536:raise ValidationError(f"{path}.elements","too many tuple elements")
        for index,value in enumerate(elements):_validate_type_node(value,profile,f"{path}.elements[{index}]",depth+1,version)
    elif kind in {"record","variant"}:
        key="fields" if kind=="record" else "cases";_exact_keys(item,path,{"kind",key});values=_array(item[key],f"{path}.{key}")
        if len(values)>65536:raise ValidationError(f"{path}.{key}","too many named type members")
        names=[]
        for index,value in enumerate(values):
            member=_object(value,f"{path}.{key}[{index}]");_exact_keys(member,f"{path}.{key}[{index}]",{"name","type"});names.append(_identifier(member["name"],f"{path}.{key}[{index}].name"));_validate_type_node(member["type"],profile,f"{path}.{key}[{index}].type",depth+1,version)
        if names!=sorted(set(names)):raise ValidationError(f"{path}.{key}","named type members must be unique and sorted")
    elif kind=="result":
        _exact_keys(item,path,{"kind","ok","error"});_validate_type_node(item["ok"],profile,f"{path}.ok",depth+1,version);_validate_type_node(item["error"],profile,f"{path}.error",depth+1,version)
    elif kind=="reference":
        _exact_keys(item,path,{"kind","region","access","target"});_identifier(item["region"],f"{path}.region")
        if item["access"] not in {"shared","unique"}:raise ValidationError(f"{path}.access","invalid reference access")
        _validate_type_node(item["target"],profile,f"{path}.target",depth+1,version)
    elif kind=="pointer":
        _exact_keys(item,path,{"kind","address_space","mutable","target"})
        if profile not in {"systems","freestanding"}:raise ValidationError(path,"pointer is unavailable in profile")
        _identifier(item["address_space"],f"{path}.address_space")
        if not isinstance(item["mutable"],bool):raise ValidationError(f"{path}.mutable","must be boolean")
        _validate_type_node(item["target"],profile,f"{path}.target",depth+1,version)
    elif kind=="function":
        _exact_keys(item,path,{"kind","parameters","result","effects","abi"});parameters=_array(item["parameters"],f"{path}.parameters")
        if len(parameters)>65536:raise ValidationError(f"{path}.parameters","too many function parameters")
        for index,value in enumerate(parameters):_validate_type_node(value,profile,f"{path}.parameters[{index}]",depth+1,version)
        _validate_type_node(item["result"],profile,f"{path}.result",depth+1,version);effects=[_identifier(value,f"{path}.effects[{index}]") for index,value in enumerate(_array(item["effects"],f"{path}.effects"))]
        if effects!=sorted(set(effects)) or (profile=="pure" and effects):raise ValidationError(f"{path}.effects","effects must be unique, sorted and profile-compatible")
        if item["abi"] not in {"ailig","c","system"} or (item["abi"]!="ailig" and profile not in {"systems","freestanding"}):raise ValidationError(f"{path}.abi","ABI is unavailable in profile")
    elif kind in {"graph", "graph-ref"} and version >= 3:
        from ailig.recursive_graph_0_4 import validate_type
        validate_type(item)
    else:raise ValidationError(f"{path}.kind","unknown type constructor")
    return item
def validate_language_type_descriptor(value:Any)->dict[str,Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","profile","type","read_only","type_sha256"})
    if item["schema"]!="ailig.language-type-descriptor/0.2" or item["profile"] not in _TYPE_PROFILES or item["read_only"] is not True:raise ValidationError("$.schema","unsupported language type descriptor")
    _validate_type_node(item["type"],item["profile"],"$.type");declared=_hash(item["type_sha256"],"$.type_sha256");unsigned={k:v for k,v in item.items() if k!="type_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.type_sha256","language type descriptor identity mismatch")
    return item
def validate_language_type_descriptor_0_3(value:Any)->dict[str,Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","profile","type","read_only","type_sha256"})
    if item["schema"]!="ailig.language-type-descriptor/0.3" or item["profile"] not in _TYPE_PROFILES or item["read_only"] is not True:raise ValidationError("$.schema","unsupported language type descriptor")
    _validate_type_node(item["type"],item["profile"],"$.type",version=3);declared=_hash(item["type_sha256"],"$.type_sha256");unsigned={k:v for k,v in item.items() if k!="type_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.type_sha256","language type descriptor identity mismatch")
    return item


def _validate_typed_module_interface(
    value: Any,
    *,
    schema: str,
    descriptor_validator: Any,
) -> dict[str, Any]:
    item = _object(value, "$")
    _exact_keys(
        item,
        "$",
        {
            "schema",
            "module",
            "profile",
            "types",
            "functions",
            "read_only",
            "module_sha256",
        },
    )
    if item["schema"] != schema or item["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported typed module interface")
    _identifier(item["module"], "$.module")
    profile = _string(item["profile"], "$.profile")
    if profile not in _TYPE_PROFILES:
        raise ValidationError("$.profile", "unsupported language profile")
    types = _array(item["types"], "$.types", nonempty=True)
    identities: list[str] = []
    function_types: set[str] = set()
    for index, descriptor in enumerate(types):
        path = f"$.types[{index}]"
        descriptor_validator(descriptor)
        if descriptor["profile"] != profile:
            raise ValidationError(f"{path}.profile", "type profile differs from module")
        identity = descriptor["type_sha256"]
        identities.append(identity)
        if descriptor["type"]["kind"] == "function":
            function_types.add(identity)
    if identities != sorted(set(identities)):
        raise ValidationError("$.types", "type descriptors must be unique and hash-sorted")
    functions = _array(item["functions"], "$.functions", nonempty=True)
    names: list[str] = []
    referenced: set[str] = set()
    exported = 0
    for index, raw in enumerate(functions):
        path = f"$.functions[{index}]"
        function = _object(raw, path)
        _exact_keys(function, path, {"name", "type_sha256", "export"})
        names.append(_identifier(function["name"], f"{path}.name"))
        identity = _hash(function["type_sha256"], f"{path}.type_sha256")
        if identity not in function_types:
            raise ValidationError(f"{path}.type_sha256", "does not resolve to a function type")
        if not isinstance(function["export"], bool):
            raise ValidationError(f"{path}.export", "must be boolean")
        exported += int(function["export"])
        referenced.add(identity)
    if names != sorted(set(names)):
        raise ValidationError("$.functions", "functions must be unique and name-sorted")
    if exported == 0:
        raise ValidationError("$.functions", "module must export at least one function")
    if referenced != function_types:
        raise ValidationError("$.types", "function type descriptors must be referenced")
    declared = _hash(item["module_sha256"], "$.module_sha256")
    unsigned = {key: member for key, member in item.items() if key != "module_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.module_sha256", "typed module interface identity mismatch")
    return item


def validate_typed_module_interface(value: Any) -> dict[str, Any]:
    return _validate_typed_module_interface(
        value,
        schema="ailig.typed-module-interface/0.2",
        descriptor_validator=validate_language_type_descriptor,
    )


def validate_typed_module_interface_0_3(value: Any) -> dict[str, Any]:
    return _validate_typed_module_interface(
        value,
        schema="ailig.typed-module-interface/0.3",
        descriptor_validator=validate_language_type_descriptor_0_3,
    )


def _validate_cir_0_2_port(
    value: Any,
    path: str,
    *,
    input_port: bool,
) -> dict[str, Any]:
    port = _object(value, path)
    required = {"name", "type_sha256"}
    optional = {"source", "literal"} if input_port else set()
    _exact_keys(port, path, required, optional)
    _identifier(port["name"], f"{path}.name")
    _hash(port["type_sha256"], f"{path}.type_sha256")
    if input_port and ("source" in port) == ("literal" in port):
        raise ValidationError(path, "input must contain exactly one of source or literal")
    if "source" in port:
        source = _string(port["source"], f"{path}.source")
        if not re.fullmatch(r"(param:[a-z][a-z0-9._-]{0,95}|[a-z][a-z0-9._-]{0,95}:[a-z][a-z0-9._-]{0,95})", source):
            raise ValidationError(f"{path}.source", "invalid SSA source")
    if "literal" in port and isinstance(port["literal"], (dict, list, float)):
        raise ValidationError(f"{path}.literal", "must be a scalar deterministic literal")
    return port


def validate_typed_function_body(value: Any) -> dict[str, Any]:
    item = _object(value, "$")
    _exact_keys(
        item,
        "$",
        {
            "schema",
            "interface",
            "function",
            "parameters",
            "operations",
            "read_only",
            "body_sha256",
        },
    )
    if item["schema"] != "ailig.typed-function-body/0.2" or item["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported typed function body")
    interface = validate_typed_module_interface(item["interface"])
    function_name = _identifier(item["function"], "$.function")
    declaration = next(
        (function for function in interface["functions"] if function["name"] == function_name),
        None,
    )
    if declaration is None:
        raise ValidationError("$.function", "function is not declared by interface")
    descriptors = {
        descriptor["type_sha256"]: descriptor for descriptor in interface["types"]
    }
    signature = descriptors[declaration["type_sha256"]]["type"]
    if signature["effects"]:
        raise ValidationError("$.function", "effectful function bodies are not available in CIR 0.2 core")
    parameters = _array(item["parameters"], "$.parameters")
    if len(parameters) != len(signature["parameters"]):
        raise ValidationError("$.parameters", "parameter count differs from function type")
    parameter_types: dict[str, str] = {}
    parameter_names: list[str] = []
    for index, (raw, expected) in enumerate(zip(parameters, signature["parameters"])):
        path = f"$.parameters[{index}]"
        parameter = _object(raw, path)
        _exact_keys(parameter, path, {"name", "type_sha256"})
        name = _identifier(parameter["name"], f"{path}.name")
        identity = _hash(parameter["type_sha256"], f"{path}.type_sha256")
        expected_descriptor = next(
            (
                descriptor
                for descriptor in interface["types"]
                if descriptor["type"] == expected
            ),
            None,
        )
        if expected_descriptor is None or identity != expected_descriptor["type_sha256"]:
            raise ValidationError(f"{path}.type_sha256", "parameter type differs from signature")
        parameter_names.append(name)
        parameter_types[name] = identity
    if parameter_names != sorted(set(parameter_names)):
        raise ValidationError("$.parameters", "parameter names must be unique and sorted")

    available = {f"param:{name}": identity for name, identity in parameter_types.items()}
    operations = _array(item["operations"], "$.operations", nonempty=True)
    operation_ids: set[str] = set()
    returned = 0
    integer_names = {"i8", "i16", "i32", "i64", "i128", "u8", "u16", "u32", "u64", "u128"}

    def primitive_name(identity: str) -> str | None:
        descriptor = descriptors.get(identity)
        if descriptor is None:
            return None
        node = descriptor["type"]
        return node["name"] if node["kind"] == "primitive" else None

    def type_identity(node: dict[str, Any]) -> str | None:
        return next(
            (
                identity
                for identity, descriptor in descriptors.items()
                if descriptor["type"] == node
            ),
            None,
        )

    def integer_literal_fits(name: str, literal: Any) -> bool:
        if isinstance(literal, bool) or not isinstance(literal, int):
            return False
        signed = name.startswith("i")
        bits = int(name[1:])
        minimum = -(2 ** (bits - 1)) if signed else 0
        maximum = 2 ** (bits - int(signed)) - 1
        # CIR JSON 0.2 core has a shared Python/Rust transport envelope. Wider
        # integers will use a future canonical byte-string literal encoding.
        minimum = max(minimum, -(2**63))
        maximum = min(maximum, 2**64 - 1)
        return minimum <= literal <= maximum

    for index, raw in enumerate(operations):
        path = f"$.operations[{index}]"
        operation = _object(raw, path)
        expected_operation_keys = {"id", "op", "inputs", "outputs", "effects"}
        if operation.get("op") == "call.pure":
            expected_operation_keys.add("callee")
        _exact_keys(operation, path, expected_operation_keys)
        operation_id = _identifier(operation["id"], f"{path}.id")
        if operation_id in operation_ids:
            raise ValidationError(f"{path}.id", "duplicate operation")
        operation_ids.add(operation_id)
        opcode = _string(operation["op"], f"{path}.op")
        if opcode not in {"const.int", "const.bool", "arith.add", "arith.sub", "arith.mul", "cmp.eq", "cmp.lt", "value.select", "call.pure", "result.return"}:
            raise ValidationError(f"{path}.op", "opcode is unavailable in CIR 0.2 core")
        inputs = [
            _validate_cir_0_2_port(port, f"{path}.inputs[{port_index}]", input_port=True)
            for port_index, port in enumerate(_array(operation["inputs"], f"{path}.inputs"))
        ]
        outputs = [
            _validate_cir_0_2_port(port, f"{path}.outputs[{port_index}]", input_port=False)
            for port_index, port in enumerate(_array(operation["outputs"], f"{path}.outputs"))
        ]
        for key, ports in (("inputs", inputs), ("outputs", outputs)):
            names = [port["name"] for port in ports]
            if names != sorted(set(names)):
                raise ValidationError(f"{path}.{key}", "port names must be unique and sorted")
        effects = _unique_strings(_array(operation["effects"], f"{path}.effects"), f"{path}.effects")
        if effects:
            raise ValidationError(f"{path}.effects", "core opcodes are effect-free")
        for input_index, port in enumerate(inputs):
            identity = port["type_sha256"]
            if identity not in descriptors:
                raise ValidationError(f"{path}.inputs[{input_index}].type_sha256", "undeclared type")
            if "source" in port and available.get(port["source"]) != identity:
                raise ValidationError(f"{path}.inputs[{input_index}].source", "unknown source or type mismatch")
        for output_index, port in enumerate(outputs):
            if port["type_sha256"] not in descriptors:
                raise ValidationError(f"{path}.outputs[{output_index}].type_sha256", "undeclared type")
        input_types = [port["type_sha256"] for port in inputs]
        output_types = [port["type_sha256"] for port in outputs]
        input_names = [port["name"] for port in inputs]
        output_names = [port["name"] for port in outputs]
        if opcode == "const.int":
            integer_name = primitive_name(input_types[0]) if input_types else None
            if input_names != ["literal"] or output_names != ["value"] or "literal" not in inputs[0] or input_types != output_types or integer_name not in integer_names or not integer_literal_fits(integer_name, inputs[0]["literal"]):
                raise ValidationError(path, "const.int signature mismatch")
        elif opcode == "const.bool":
            if input_names != ["literal"] or output_names != ["value"] or "literal" not in inputs[0] or input_types != output_types or primitive_name(input_types[0]) != "bool" or not isinstance(inputs[0]["literal"], bool):
                raise ValidationError(path, "const.bool signature mismatch")
        elif opcode in {"arith.add", "arith.sub", "arith.mul"}:
            if input_names != ["left", "right"] or output_names != ["value"] or len(set(input_types + output_types)) != 1 or primitive_name(input_types[0]) not in integer_names:
                raise ValidationError(path, "arithmetic signature mismatch")
        elif opcode in {"cmp.eq", "cmp.lt"}:
            if input_names != ["left", "right"] or output_names != ["value"] or input_types[0] != input_types[1] or primitive_name(input_types[0]) not in integer_names or primitive_name(output_types[0]) != "bool":
                raise ValidationError(path, "comparison signature mismatch")
        elif opcode == "value.select":
            if input_names != ["condition", "if_false", "if_true"] or output_names != ["value"] or primitive_name(input_types[0]) != "bool" or input_types[1] != input_types[2] or output_types[0] != input_types[1]:
                raise ValidationError(path, "select signature mismatch")
        elif opcode == "call.pure":
            callee = _identifier(operation["callee"], f"{path}.callee")
            declaration = next(
                (
                    candidate
                    for candidate in interface["functions"]
                    if candidate["name"] == callee
                ),
                None,
            )
            signature_descriptor = (
                descriptors.get(declaration["type_sha256"])
                if declaration is not None
                else None
            )
            signature_node = (
                signature_descriptor["type"]
                if signature_descriptor is not None
                else None
            )
            parameter_identities = (
                [type_identity(node) for node in signature_node["parameters"]]
                if signature_node is not None and signature_node["kind"] == "function"
                else None
            )
            result_identity = (
                type_identity(signature_node["result"])
                if signature_node is not None and signature_node["kind"] == "function"
                else None
            )
            if (
                declaration is None
                or callee == item["function"]
                or parameter_identities is None
                or None in parameter_identities
                or input_types != parameter_identities
                or output_names != ["value"]
                or output_types != [result_identity]
            ):
                raise ValidationError(path, "pure call differs from callee signature")
        else:
            result_descriptor = next(
                (
                    descriptor
                    for descriptor in interface["types"]
                    if descriptor["type"] == signature["result"]
                ),
                None,
            )
            if index != len(operations) - 1 or input_names != ["value"] or outputs or result_descriptor is None or input_types[0] != result_descriptor["type_sha256"]:
                raise ValidationError(path, "return must terminate with the declared result type")
            returned += 1
        for output in outputs:
            origin = f"{operation_id}:{output['name']}"
            if origin in available:
                raise ValidationError(path, f"duplicate value origin {origin}")
            available[origin] = output["type_sha256"]
    if returned != 1:
        raise ValidationError("$.operations", "body must contain exactly one terminal return")
    declared = _hash(item["body_sha256"], "$.body_sha256")
    unsigned = {key: member for key, member in item.items() if key != "body_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.body_sha256", "typed function body identity mismatch")
    return item


def validate_typed_execution_receipt(
    value: Any, *, body: Any | None = None
) -> dict[str, Any]:
    item = _object(value, "$")
    _exact_keys(
        item,
        "$",
        {
            "schema",
            "body_sha256",
            "arguments",
            "status",
            "result",
            "trace",
            "effects",
            "read_only",
            "execution_sha256",
        },
    )
    if (
        item["schema"] != "ailig.typed-execution-receipt/0.2"
        or item["status"] != "succeeded"
        or item["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported typed execution receipt")
    body_identity = _hash(item["body_sha256"], "$.body_sha256")
    arguments = _array(item["arguments"], "$.arguments")
    for index, raw in enumerate(arguments):
        path = f"$.arguments[{index}]"
        argument = _object(raw, path)
        _exact_keys(argument, path, {"name", "type_sha256", "value"})
        _identifier(argument["name"], f"{path}.name")
        _hash(argument["type_sha256"], f"{path}.type_sha256")
        if not isinstance(argument["value"], (bool, int)):
            raise ValidationError(f"{path}.value", "must be integer or boolean")
    result = _object(item["result"], "$.result")
    _exact_keys(result, "$.result", {"type_sha256", "value"})
    _hash(result["type_sha256"], "$.result.type_sha256")
    if not isinstance(result["value"], (bool, int)):
        raise ValidationError("$.result.value", "must be integer or boolean")
    trace = [
        _identifier(entry, f"$.trace[{index}]")
        for index, entry in enumerate(_array(item["trace"], "$.trace", nonempty=True))
    ]
    if _array(item["effects"], "$.effects"):
        raise ValidationError("$.effects", "pure execution cannot contain effects")
    if body is not None:
        validate_typed_function_body(body)
        if body_identity != body["body_sha256"]:
            raise ValidationError("$.body_sha256", "receipt belongs to another body")
        expected_arguments = [
            (parameter["name"], parameter["type_sha256"]) for parameter in body["parameters"]
        ]
        observed_arguments = [
            (argument["name"], argument["type_sha256"]) for argument in arguments
        ]
        if observed_arguments != expected_arguments:
            raise ValidationError("$.arguments", "arguments differ from body parameters")
        expected_trace = [operation["id"] for operation in body["operations"]]
        if trace != expected_trace:
            raise ValidationError("$.trace", "execution trace differs from body")
        return_operation = body["operations"][-1]
        if result["type_sha256"] != return_operation["inputs"][0]["type_sha256"]:
            raise ValidationError("$.result.type_sha256", "result differs from body return")
    declared = _hash(item["execution_sha256"], "$.execution_sha256")
    unsigned = {key: member for key, member in item.items() if key != "execution_sha256"}
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.execution_sha256", "typed execution identity mismatch")
    return item


def validate_task_backend_start_attestation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","evidence","algorithm","public_key","signature","read_only","attestation_sha256"})
    if item["schema"]!="ailig.task-backend-start-attestation/0.1" or item["algorithm"]!="ed25519" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported backend start attestation")
    validate_task_backend_start_evidence(item["evidence"]);public=_hash(item["public_key"],"$.public_key");signature=item["signature"]
    if not isinstance(signature,str) or not re.fullmatch(r"[0-9a-f]{128}",signature):raise ValidationError("$.signature","must be a lowercase Ed25519 signature")
    signed={k:v for k,v in item.items() if k not in {"signature","attestation_sha256"}}
    if not verify_ed25519(bytes.fromhex(public),canonical_bytes(signed),bytes.fromhex(signature)):raise ValidationError("$.signature","Ed25519 backend attestation verification failed")
    declared=_hash(item["attestation_sha256"],"$.attestation_sha256");unsigned={k:v for k,v in item.items() if k!="attestation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.attestation_sha256","backend start attestation identity mismatch")
    return item


def validate_task_backend_trust_policy(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","policy_id","executor_id","trusted_public_keys","read_only","policy_sha256"})
    if item["schema"]!="ailig.task-backend-trust-policy/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported backend trust policy")
    _identifier(item["policy_id"],"$.policy_id");_identifier(item["executor_id"],"$.executor_id");keys=[_hash(key,f"$.trusted_public_keys[{index}]") for index,key in enumerate(_array(item["trusted_public_keys"],"$.trusted_public_keys"))]
    if not 1<=len(keys)<=64 or keys!=sorted(set(keys)):raise ValidationError("$.trusted_public_keys","trusted backend keys must be nonempty, unique and sorted")
    declared=_hash(item["policy_sha256"],"$.policy_sha256");unsigned={k:v for k,v in item.items() if k!="policy_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.policy_sha256","backend trust policy identity mismatch")
    return item


def validate_task_backend_trust_evaluation(value: Any) -> dict[str, Any]:
    item=_object(value,"$");_exact_keys(item,"$",{"schema","policy_sha256","attestation_sha256","executor_id","public_key","status","reason","read_only","evaluation_sha256"})
    if item["schema"]!="ailig.task-backend-trust-evaluation/0.1" or item["read_only"] is not True:raise ValidationError("$.schema","unsupported backend trust evaluation")
    _hash(item["policy_sha256"],"$.policy_sha256");_hash(item["attestation_sha256"],"$.attestation_sha256");_identifier(item["executor_id"],"$.executor_id");_hash(item["public_key"],"$.public_key")
    if (item["status"],item["reason"]) not in {("trusted","trusted-key"),("untrusted","untrusted-key"),("untrusted","executor-mismatch")}:raise ValidationError("$.status","invalid backend trust result")
    declared=_hash(item["evaluation_sha256"],"$.evaluation_sha256");unsigned={k:v for k,v in item.items() if k!="evaluation_sha256"}
    if declared!=canonical_hash(unsigned):raise ValidationError("$.evaluation_sha256","backend trust evaluation identity mismatch")
    return item


def validate_compilation_bundle(bundle: Any) -> dict[str, Any]:
    value = _object(bundle, "$")
    _exact_keys(value, "$", {"schema", "module", "source_map", "manifest", "bundle_sha256"})
    if value["schema"] != "ailig.compilation-bundle/0.1":
        raise ValidationError("$.schema", "unsupported compilation bundle schema")
    module = validate_module(value["module"])
    source_map = validate_source_map(value["source_map"], module)
    manifest = validate_bundle_manifest(value["manifest"])
    if manifest["module_sha256"] != canonical_hash(module):
        raise ValidationError("$.manifest.module_sha256", "module identity mismatch")
    if manifest["source_map_sha256"] != canonical_hash(source_map):
        raise ValidationError("$.manifest.source_map_sha256", "source map identity mismatch")
    if _hash(value["bundle_sha256"], "$.bundle_sha256") != canonical_hash(manifest):
        raise ValidationError("$.bundle_sha256", "bundle identity mismatch")
    return value


VALIDATORS = {"module": validate_module, "patch": validate_patch, "evidence": validate_evidence, "source-map": validate_source_map, "bundle-manifest": validate_bundle_manifest, "store-recovery-plan": validate_store_recovery_plan, "store-usage": validate_store_usage, "store-quota-evaluation": validate_store_quota_evaluation, "namespace-policy": validate_namespace_policy, "principal": validate_principal, "principal-proof": validate_principal_proof, "principal-acceptance": validate_principal_acceptance, "authorization-decision": validate_authorization_decision, "authorization-ticket": validate_authorization_ticket, "authorization-record": validate_authorization_record, "ticket-consumption": validate_ticket_consumption, "simulated-effect": validate_simulated_effect, "read-effect": validate_read_effect, "effect-context": validate_effect_context, "effect-session-receipt": validate_effect_session_receipt, "effect-outcome": validate_effect_outcome, "retry-policy": validate_retry_policy, "retry-plan": validate_retry_plan, "idempotency-key": validate_idempotency_key, "idempotency-reservation": validate_idempotency_reservation, "idempotency-result": validate_idempotency_result, "mutation-plan": validate_mutation_plan, "mutation-state": validate_mutation_state, "mutation-precondition-evidence": validate_mutation_precondition_evidence, "mutation-commit-intent": validate_mutation_commit_intent, "mutation-commit-outcome": validate_mutation_commit_outcome, "mutation-pending-action": validate_mutation_pending_action, "mutation-pending-inventory": validate_mutation_pending_inventory}
VALIDATORS["mutation-transcript"] = validate_mutation_transcript
VALIDATORS["mutation-transcript-receipt"] = validate_mutation_transcript_receipt
VALIDATORS["mutation-recovery-report"] = validate_mutation_recovery_report
VALIDATORS["mutation-recovery-inventory"] = validate_mutation_recovery_inventory
VALIDATORS["mutation-recovery-scan"] = validate_mutation_recovery_scan
VALIDATORS["mutation-recovery-scan-session"] = validate_mutation_recovery_scan_session
VALIDATORS["mutation-recovery-scan-record"] = validate_mutation_recovery_scan_record
VALIDATORS["mutation-recovery-scan-selection"] = validate_mutation_recovery_scan_selection
VALIDATORS["mutation-recovery-decision"] = validate_mutation_recovery_decision
VALIDATORS["mutation-recovery-simulation-plan"] = validate_mutation_recovery_simulation_plan
VALIDATORS["mutation-recovery-simulation-receipt"] = validate_mutation_recovery_simulation_receipt
VALIDATORS["mutation-recovery-simulation-audit"] = validate_mutation_recovery_simulation_audit
VALIDATORS["mutation-recovery-simulation-attestation"] = validate_mutation_recovery_simulation_attestation
VALIDATORS["mutation-recovery-audit-trust-policy"] = validate_mutation_recovery_audit_trust_policy
VALIDATORS["mutation-recovery-audit-trust-evaluation"] = validate_mutation_recovery_audit_trust_evaluation
VALIDATORS["mutation-recovery-audit-trust-session-receipt"] = validate_mutation_recovery_audit_trust_session_receipt
VALIDATORS["mutation-recovery-audit-trust-session-inventory"] = validate_mutation_recovery_audit_trust_session_inventory
VALIDATORS["mutation-recovery-audit-trust-session-evaluation"] = validate_mutation_recovery_audit_trust_session_evaluation
VALIDATORS["mutation-recovery-audit-trust-evaluation-inventory"] = validate_mutation_recovery_audit_trust_evaluation_inventory
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-transition"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_inventory
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_inventory
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_inventory
VALIDATORS["mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection"] = validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_selection
VALIDATORS["resource-budget"] = validate_resource_budget
VALIDATORS["async-task"] = validate_async_task
VALIDATORS["executor-capacity"] = validate_executor_capacity
VALIDATORS["task-admission"] = validate_task_admission
VALIDATORS["task-schedule"] = validate_task_schedule
VALIDATORS["task-queue-entry"] = validate_task_queue_entry
VALIDATORS["task-queue-inventory"] = validate_task_queue_inventory
VALIDATORS["task-queue-selection"] = validate_task_queue_selection
VALIDATORS["task-queue-claim"] = validate_task_queue_claim
VALIDATORS["task-queue-claim-inventory"] = validate_task_queue_claim_inventory
VALIDATORS["task-start-request"] = validate_task_start_request
VALIDATORS["task-backend-start-evidence"] = validate_task_backend_start_evidence
VALIDATORS["task-running-receipt"] = validate_task_running_receipt
VALIDATORS["task-process-outcome"] = validate_task_process_outcome
VALIDATORS["task-process-identity"] = validate_task_process_identity
VALIDATORS["task-process-reconciliation"] = validate_task_process_reconciliation
VALIDATORS["task-process-adoption-request"] = validate_task_process_adoption_request
VALIDATORS["task-process-adoption-evidence"] = validate_task_process_adoption_evidence
VALIDATORS["task-process-adoption-attestation"] = validate_task_process_adoption_attestation
VALIDATORS["task-process-adoption-trust-evaluation"] = validate_task_process_adoption_trust_evaluation
VALIDATORS["task-adopted-control-receipt"] = validate_task_adopted_control_receipt
VALIDATORS["task-adopted-termination-receipt"] = validate_task_adopted_termination_receipt
VALIDATORS["task-adopted-termination-intent"] = validate_task_adopted_termination_intent
VALIDATORS["task-adopted-termination-reconciliation"] = validate_task_adopted_termination_reconciliation
VALIDATORS["task-adopted-termination-resolution"] = validate_task_adopted_termination_resolution
VALIDATORS["task-process-adoption-inventory"] = validate_task_process_adoption_inventory
VALIDATORS["task-process-adoption-inventory-diff"] = validate_task_process_adoption_inventory_diff
VALIDATORS["task-process-adoption-watchdog-evaluation"] = validate_task_process_adoption_watchdog_evaluation
VALIDATORS["task-process-adoption-watchdog-acknowledgement"] = validate_task_process_adoption_watchdog_acknowledgement
VALIDATORS["task-process-adoption-watchdog-backlog"] = validate_task_process_adoption_watchdog_backlog
VALIDATORS["language-type-descriptor"] = validate_language_type_descriptor
VALIDATORS["language-type-descriptor-v3"] = validate_language_type_descriptor_0_3
VALIDATORS["typed-module-interface"] = validate_typed_module_interface
VALIDATORS["typed-module-interface-v3"] = validate_typed_module_interface_0_3
def _validate_typed_function_body_v3_artifact(value:Any)->dict[str,Any]:
    from ailig.typed_function_body_0_3 import validate_typed_function_body_0_3
    return validate_typed_function_body_0_3(value)
VALIDATORS["typed-function-body-v3"] = _validate_typed_function_body_v3_artifact
VALIDATORS["typed-function-body"] = validate_typed_function_body
VALIDATORS["typed-execution-receipt"] = validate_typed_execution_receipt
def _validate_g_function_transaction_artifact(value: Any) -> dict[str, Any]:
    from ailig.g_function_transaction_0_2 import validate_g_function_transaction_0_2
    return validate_g_function_transaction_0_2(value)
VALIDATORS["g-function-transaction"] = _validate_g_function_transaction_artifact
def _validate_g_function_transaction_error_artifact(value: Any) -> dict[str, Any]:
    from ailig.g_function_transaction_0_2 import validate_g_function_transaction_error_0_2
    return validate_g_function_transaction_error_0_2(value)
VALIDATORS["g-function-transaction-error"] = _validate_g_function_transaction_error_artifact
def _validate_g_function_transaction_result_artifact(value: Any) -> dict[str, Any]:
    from ailig.g_function_transaction_0_2 import validate_g_function_transaction_result_0_2
    return validate_g_function_transaction_result_0_2(value)
VALIDATORS["g-function-transaction-result"] = _validate_g_function_transaction_result_artifact
def _validate_project_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_manifest_0_1 import validate_project_manifest_0_1
    return validate_project_manifest_0_1(value)
VALIDATORS["project"] = _validate_project_artifact
def _validate_project_v2_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_manifest_0_2 import validate_project_manifest_0_2
    return validate_project_manifest_0_2(value)
VALIDATORS["project-v2"] = _validate_project_v2_artifact
def _validate_project_v3_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_manifest_0_3 import validate_project_manifest_0_3
    return validate_project_manifest_0_3(value)
VALIDATORS["project-v3"] = _validate_project_v3_artifact
def _validate_project_lock_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_lock_0_1 import validate_project_lock_0_1
    return validate_project_lock_0_1(value)
VALIDATORS["project-lock"] = _validate_project_lock_artifact
def _validate_project_test_case_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_test_0_1 import validate_project_test_case_0_1
    return validate_project_test_case_0_1(value)
def _validate_project_test_report_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_test_0_1 import validate_project_test_report_0_1
    return validate_project_test_report_0_1(value)
VALIDATORS["test-case"] = _validate_project_test_case_artifact
VALIDATORS["test-report"] = _validate_project_test_report_artifact
def _validate_project_test_report_v2_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_test_0_2 import validate_project_test_report_0_2
    return validate_project_test_report_0_2(value)
VALIDATORS["test-report-v2"] = _validate_project_test_report_v2_artifact
def _validate_project_build_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_build_0_1 import validate_project_build_0_1
    return validate_project_build_0_1(value)
VALIDATORS["project-build"] = _validate_project_build_artifact
def _validate_project_build_v2_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_build_0_2 import validate_project_build_0_2
    return validate_project_build_0_2(value)
VALIDATORS["project-build-v2"] = _validate_project_build_v2_artifact
def _validate_project_build_v3_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_build_0_3 import validate_project_build_0_3
    return validate_project_build_0_3(value)
VALIDATORS["project-build-v3"] = _validate_project_build_v3_artifact
def _validate_project_build_v4_artifact(value: Any) -> dict[str, Any]:
    from ailig.project_build_0_4 import validate_project_build_0_4
    return validate_project_build_0_4(value)
VALIDATORS["project-build-v4"] = _validate_project_build_v4_artifact
VALIDATORS["task-backend-start-attestation"] = validate_task_backend_start_attestation
VALIDATORS["task-backend-trust-policy"] = validate_task_backend_trust_policy
VALIDATORS["task-backend-trust-evaluation"] = validate_task_backend_trust_evaluation


def validate_corpus(root: str | Path) -> tuple[int, list[str]]:
    root_path = Path(root)
    messages: list[str] = []
    count = 0
    for expected, directory in ((True, root_path / "positive"), (False, root_path / "negative")):
        for path in sorted(directory.glob("*.json")):
            kind = path.name.split(".")[-2]
            validator = VALIDATORS.get(kind)
            if validator is None:
                raise ValidationError(str(path), f"unknown corpus artifact kind: {kind}")
            count += 1
            try:
                validator(load_json(path))
            except (ValidationError, json.JSONDecodeError) as error:
                if expected:
                    messages.append(f"FAIL expected valid {path}: {error}")
                else:
                    messages.append(f"OK rejected {path}: {error}")
            else:
                if expected:
                    messages.append(f"OK accepted {path}")
                else:
                    messages.append(f"FAIL expected rejection {path}")
    failures = sum(message.startswith("FAIL") for message in messages)
    return count, messages if failures else messages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AILIG 0.1 reference validator")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for kind in VALIDATORS:
        command = subparsers.add_parser(kind)
        command.add_argument("path", type=Path)
        if kind == "patch":
            command.add_argument("--base", type=Path)
    corpus = subparsers.add_parser("corpus")
    corpus.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "corpus":
            count, messages = validate_corpus(args.path)
            for message in messages:
                print(message)
            failures = sum(message.startswith("FAIL") for message in messages)
            print(json.dumps({"artifacts": count, "failures": failures}, sort_keys=True))
            return 1 if failures else 0
        value = load_json(args.path)
        if args.command == "patch":
            base = load_json(args.base) if args.base else None
            validate_patch(value, base)
        else:
            VALIDATORS[args.command](value)
        print(json.dumps({"kind": args.command, "sha256": canonical_hash(value), "valid": True}, sort_keys=True))
        return 0
    except (OSError, json.JSONDecodeError, ValidationError) as error:
        print(json.dumps({"error": str(error), "valid": False}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
