"""Linear temporal memory semantics for the AILIG 0.3 bootstrap."""

from __future__ import annotations

from typing import Any

from ailig.memory_model_0_3 import validate_memory_model_0_3
from ailig.validator import ValidationError, canonical_hash


MEMORY_TEMPORAL_OPERATIONS_0_3 = frozenset(
    {
        "memory.borrow",
        "memory.create",
        "memory.read",
        "memory.release-loan",
        "memory.release-region",
        "memory.write",
    }
)


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _identifier(value: Any, path: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 96
        or value[0] not in "abcdefghijklmnopqrstuvwxyz"
        or any(
            character not in "abcdefghijklmnopqrstuvwxyz0123456789._-"
            for character in value
        )
    ):
        _fail(path, "invalid identifier")
    return value


def _simulate(
    memory: dict[str, Any],
    operations: list[dict[str, Any]],
) -> dict[str, Any]:
    regions = {region["name"]: region for region in memory["regions"]}
    loans = {loan["name"]: loan for loan in memory["loans"]}
    region_state = {name: "absent" for name in regions}
    initialized = {name: False for name in regions}
    loan_state = {name: "inactive" for name in loans}
    trace: list[str] = []
    reads = 0
    writes = 0
    operation_ids: set[str] = set()

    for index, operation in enumerate(operations):
        path = f"$.operations[{index}]"
        if not isinstance(operation, dict):
            _fail(path, "operation must be an object")
        opcode = operation.get("op")
        if not isinstance(opcode, str):
            _fail(f"{path}.op", "unsupported temporal memory operation")
        reference = "region" if opcode in {
            "memory.create",
            "memory.release-region",
        } else "loan"
        if set(operation) != {"id", "op", reference}:
            _fail(path, "operation members differ")
        identity = _identifier(operation["id"], f"{path}.id")
        if identity in operation_ids:
            _fail(f"{path}.id", "duplicate operation")
        operation_ids.add(identity)
        if opcode not in MEMORY_TEMPORAL_OPERATIONS_0_3:
            _fail(f"{path}.op", "unsupported temporal memory operation")

        if reference == "region":
            region_name = operation["region"]
            if region_name not in regions:
                _fail(f"{path}.region", "unknown region")
            if opcode == "memory.create":
                if region_state[region_name] != "absent":
                    _fail(f"{path}.region", "region is already created")
                region_state[region_name] = "alive"
                initialized[region_name] = (
                    regions[region_name]["initialization"]
                    != "uninitialized"
                )
            else:
                if region_state[region_name] != "alive":
                    _fail(f"{path}.region", "region is not alive")
                if regions[region_name]["lifetime"] not in {
                    "lexical",
                    "dynamic",
                }:
                    _fail(
                        f"{path}.region",
                        "region lifetime cannot be released",
                    )
                if any(
                    loan_state[name] == "active"
                    and loan["region"] == region_name
                    for name, loan in loans.items()
                ):
                    _fail(
                        f"{path}.region",
                        "region has active loans",
                    )
                region_state[region_name] = "released"
        else:
            loan_name = operation["loan"]
            if loan_name not in loans:
                _fail(f"{path}.loan", "unknown loan")
            loan = loans[loan_name]
            region_name = loan["region"]
            if opcode == "memory.borrow":
                if region_state[region_name] != "alive":
                    _fail(f"{path}.loan", "region is not alive")
                if loan_state[loan_name] == "active":
                    _fail(f"{path}.loan", "loan is already active")
                if loan_state[loan_name] == "released":
                    _fail(f"{path}.loan", "loan is already released")
                active_accesses = [
                    candidate["access"]
                    for name, candidate in loans.items()
                    if candidate["region"] == region_name
                    and loan_state[name] == "active"
                    and candidate["access"] != "raw"
                ]
                if (
                    loan["access"] == "unique" and active_accesses
                ) or (
                    loan["access"] == "shared"
                    and "unique" in active_accesses
                ):
                    _fail(f"{path}.loan", "active safe loans alias region")
                loan_state[loan_name] = "active"
            elif opcode in {"memory.read", "memory.write"}:
                if loan_state[loan_name] != "active":
                    _fail(f"{path}.loan", "loan is not active")
                if region_state[region_name] != "alive":
                    _fail(f"{path}.loan", "region is not alive")
                if loan["access"] == "raw":
                    required = (
                        "memory.volatile-read"
                        if regions[region_name]["storage"] == "device"
                        and opcode == "memory.read"
                        else "memory.volatile-write"
                        if regions[region_name]["storage"] == "device"
                        else "memory.pointer-dereference"
                    )
                    if required not in memory["unsafe_operations"]:
                        _fail(
                            f"{path}.loan",
                            f"raw access requires {required}",
                        )
                if opcode == "memory.read":
                    if not initialized[region_name]:
                        _fail(
                            f"{path}.loan",
                            "read from uninitialized region",
                        )
                    reads += 1
                else:
                    if loan["access"] not in {"unique", "raw"}:
                        _fail(
                            f"{path}.loan",
                            "write requires unique or raw loan",
                        )
                    initialized[region_name] = True
                    writes += 1
            else:
                if loan_state[loan_name] != "active":
                    _fail(f"{path}.loan", "loan is not active")
                loan_state[loan_name] = "released"
        trace.append(identity)

    for name, state in loan_state.items():
        if state == "active":
            _fail("$.operations", f"loan {name} escapes program")
    for name, state in region_state.items():
        if (
            state == "alive"
            and regions[name]["lifetime"] in {"lexical", "dynamic"}
        ):
            _fail("$.operations", f"region {name} escapes program")

    return {
        "trace": trace,
        "reads": reads,
        "writes": writes,
        "regions": [
            {
                "name": name,
                "state": region_state[name],
                "initialized": initialized[name],
            }
            for name in regions
        ],
        "loans": [
            {"name": name, "state": loan_state[name]}
            for name in loans
        ],
    }


def validate_memory_program_0_3(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "memory",
        "operations",
        "read_only",
        "program_sha256",
    }:
        _fail("$", "memory program members differ")
    if (
        value["schema"] != "ailig.memory-program/0.3"
        or value["read_only"] is not True
        or not isinstance(value["operations"], list)
        or not value["operations"]
        or len(value["operations"]) > 100_000
    ):
        _fail("$.schema", "unsupported memory program")
    memory = validate_memory_model_0_3(value["memory"])
    if memory["profile"] == "pure":
        _fail("$.memory.profile", "memory program unavailable in pure profile")
    _simulate(memory, value["operations"])
    unsigned = {
        key: member
        for key, member in value.items()
        if key != "program_sha256"
    }
    if value["program_sha256"] != canonical_hash(unsigned):
        _fail("$.program_sha256", "memory program identity mismatch")
    return value


def build_memory_program_0_3(
    memory: dict[str, Any],
    operations: list[dict[str, Any]],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.memory-program/0.3",
        "memory": memory,
        "operations": operations,
        "read_only": True,
    }
    return validate_memory_program_0_3(
        {**unsigned, "program_sha256": canonical_hash(unsigned)}
    )


def validate_memory_execution_receipt_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "program_sha256",
        "trace",
        "reads",
        "writes",
        "regions",
        "loans",
        "read_only",
        "execution_sha256",
    }:
        _fail("$", "memory receipt members differ")
    if (
        value["schema"] != "ailig.memory-execution-receipt/0.3"
        or value["read_only"] is not True
        or not isinstance(value["trace"], list)
        or not all(isinstance(item, str) for item in value["trace"])
        or isinstance(value["reads"], bool)
        or not isinstance(value["reads"], int)
        or value["reads"] < 0
        or value["reads"] > 2**64 - 1
        or isinstance(value["writes"], bool)
        or not isinstance(value["writes"], int)
        or value["writes"] < 0
        or value["writes"] > 2**64 - 1
        or not isinstance(value["regions"], list)
        or not isinstance(value["loans"], list)
    ):
        _fail("$.schema", "invalid memory receipt")
    trace = [
        _identifier(item, f"$.trace[{index}]")
        for index, item in enumerate(value["trace"])
    ]
    if len(trace) != len(set(trace)):
        _fail("$.trace", "trace identities must be unique")
    region_names = []
    for index, region in enumerate(value["regions"]):
        if (
            not isinstance(region, dict)
            or set(region) != {"name", "state", "initialized"}
            or region["state"] not in {"absent", "alive", "released"}
            or not isinstance(region["initialized"], bool)
        ):
            _fail(f"$.regions[{index}]", "invalid region state")
        region_names.append(_identifier(region["name"], f"$.regions[{index}].name"))
    loan_names = []
    for index, loan in enumerate(value["loans"]):
        if (
            not isinstance(loan, dict)
            or set(loan) != {"name", "state"}
            or loan["state"] not in {"inactive", "active", "released"}
        ):
            _fail(f"$.loans[{index}]", "invalid loan state")
        loan_names.append(_identifier(loan["name"], f"$.loans[{index}].name"))
    if region_names != sorted(set(region_names)):
        _fail("$.regions", "region states must be unique and sorted")
    if loan_names != sorted(set(loan_names)):
        _fail("$.loans", "loan states must be unique and sorted")
    for member in ("program_sha256", "execution_sha256"):
        identity = value[member]
        if (
            not isinstance(identity, str)
            or len(identity) != 64
            or any(character not in "0123456789abcdef" for character in identity)
        ):
            _fail(f"$.{member}", "invalid identity")
    unsigned = {
        key: member
        for key, member in value.items()
        if key != "execution_sha256"
    }
    if value["execution_sha256"] != canonical_hash(unsigned):
        _fail("$.execution_sha256", "memory receipt identity mismatch")
    return value


def execute_memory_program_0_3(
    program: dict[str, Any],
) -> dict[str, Any]:
    program = validate_memory_program_0_3(program)
    result = _simulate(program["memory"], program["operations"])
    unsigned = {
        "schema": "ailig.memory-execution-receipt/0.3",
        "program_sha256": program["program_sha256"],
        **result,
        "read_only": True,
    }
    return validate_memory_execution_receipt_0_3(
        {**unsigned, "execution_sha256": canonical_hash(unsigned)}
    )
