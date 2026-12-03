from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.structured_linked_execution_limits_0_3 import (
    build_structured_linked_execution_limits_0_3,
)
from ailig.structured_linked_executor_0_3 import (
    execute_structured_linked_module_0_3,
)
from ailig.structured_control_flow_0_3 import (
    build_structured_function_body_0_3,
)
from ailig.structured_linked_module_0_3 import (
    build_structured_linked_module_0_3,
)
from ailig.structured_memory_binding_0_3 import (
    build_structured_memory_binding_0_3,
)
from ailig.structured_memory_execution_0_3 import (
    build_structured_memory_execution_plan_0_3,
    execute_structured_memory_plan_0_3,
)
from ailig.tests.test_memory_value_program_0_3 import fixture as value_fixture
from ailig.tests.test_structured_memory_binding_0_3 import (
    fixture as binding_fixture,
)
from ailig.validator import ValidationError


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def fixture() -> dict:
    binding = binding_fixture()
    value_program = value_fixture()
    identity = value_program["access_plan"]["accesses"][0]["type_sha256"]
    limits = build_structured_linked_execution_limits_0_3(
        4, 16, 32, 64, 64
    )
    return build_structured_memory_execution_plan_0_3(
        binding,
        value_program,
        "main",
        [
            {"type_sha256": identity, "value": 42},
            {"type_sha256": identity, "value": 42},
        ],
        limits,
        [
            {
                "operation_id": "write",
                "source": "operation",
                "type_sha256": identity,
                "function": "main",
                "block": "entry",
                "ssa_operation": "answer",
                "output": "value",
            }
        ],
        [
            {
                "operation_id": "read-left",
                "target": "parameter",
                "function": "main",
                "parameter": "left",
                "type_sha256": identity,
            },
            {
                "operation_id": "read-right",
                "target": "operation_input",
                "function": "helper",
                "block": "entry",
                "ssa_operation": "sum",
                "input": "right",
                "type_sha256": identity,
            }
        ],
    )


def call_write_fixture(*, declared: int, inside_callee: bool = False) -> dict:
    from ailig.validator import canonical_hash

    value = fixture()
    memory = deepcopy(value["value_program"])
    memory["writes"][0]["value"] = declared
    memory["value_program_sha256"] = canonical_hash(
        {
            key: member
            for key, member in memory.items()
            if key != "value_program_sha256"
        }
    )
    return build_structured_memory_execution_plan_0_3(
        value["binding"],
        memory,
        value["entrypoint"],
        value["arguments"],
        value["limits"],
        [
            {
                "operation_id": "write",
                "source": "operation",
                "type_sha256": value["write_sources"][0]["type_sha256"],
                "function": "helper" if inside_callee else "main",
                "block": "entry" if inside_callee else "next",
                "ssa_operation": "sum" if inside_callee else "result",
                "output": "value",
            }
        ],
        value["read_targets"],
    )


def repeated_call_write_fixture(
    *, declared: int, occurrence: int | None
) -> dict:
    from ailig.validator import canonical_hash

    value = fixture()
    binding = value["binding"]
    module = binding["module"]
    bodies = {body["function"]: body for body in module["bodies"]}
    main_blocks = deepcopy(bodies["main"]["blocks"])
    next_block = next(
        block for block in main_blocks if block["name"] == "next"
    )
    integer = value["write_sources"][0]["type_sha256"]
    next_block["operations"].append(
        {
            "id": "result-two",
            "op": "call.pure",
            "callee": "helper",
            "inputs": [
                {
                    "name": "left",
                    "type_sha256": integer,
                    "literal": 2,
                },
                {
                    "name": "right",
                    "type_sha256": integer,
                    "literal": 3,
                },
            ],
            "outputs": [{"name": "value", "type_sha256": integer}],
            "effects": [],
        }
    )
    next_block["terminator"]["value"]["source"] = "result-two:value"
    main = build_structured_function_body_0_3(
        module["interface"], "main", bodies["main"]["entry_block"], main_blocks
    )
    repeated_module = build_structured_linked_module_0_3(
        module["interface"], {"helper": bodies["helper"], "main": main}
    )
    repeated_binding = build_structured_memory_binding_0_3(
        repeated_module, binding["access_plan"], "main", "entry"
    )
    memory = deepcopy(value["value_program"])
    memory["writes"][0]["value"] = declared
    memory["value_program_sha256"] = canonical_hash(
        {
            key: member
            for key, member in memory.items()
            if key != "value_program_sha256"
        }
    )
    source = {
        "operation_id": "write",
        "source": "operation",
        "type_sha256": integer,
        "function": "helper",
        "block": "entry",
        "ssa_operation": "sum",
        "output": "value",
    }
    if occurrence is not None:
        source["occurrence"] = occurrence
    read_targets = [
        {
            "operation_id": operation_id,
            "target": "parameter",
            "function": "main",
            "parameter": parameter,
            "type_sha256": integer,
        }
        for operation_id, parameter in [
            ("read-left", "left"),
            ("read-right", "right"),
        ]
    ]
    return build_structured_memory_execution_plan_0_3(
        repeated_binding,
        memory,
        "main",
        value["arguments"],
        value["limits"],
        [source],
        read_targets,
    )


def repeated_call_read_fixture(
    *, declared: int, occurrence: int | None
) -> dict:
    value = repeated_call_write_fixture(
        declared=declared,
        occurrence=0 if occurrence is None else occurrence,
    )
    integer = value["write_sources"][0]["type_sha256"]
    direct = {
        "operation_id": "read-right",
        "target": "operation_input",
        "function": "helper",
        "block": "entry",
        "ssa_operation": "sum",
        "input": "right",
        "type_sha256": integer,
    }
    if occurrence is not None:
        direct["occurrence"] = occurrence
    return build_structured_memory_execution_plan_0_3(
        value["binding"],
        value["value_program"],
        value["entrypoint"],
        value["arguments"],
        value["limits"],
        value["write_sources"],
        [
            {
                "operation_id": "read-left",
                "target": "parameter",
                "function": "main",
                "parameter": "left",
                "type_sha256": integer,
            },
            direct,
        ],
    )


def branch_target_fixture(*, dead: bool) -> dict:
    value = fixture()
    binding = value["binding"]
    interface = binding["module"]["interface"]
    integer = value["read_targets"][0]["type_sha256"]
    boolean = next(
        descriptor["type_sha256"]
        for descriptor in interface["types"]
        if descriptor["type"] == {"kind": "primitive", "name": "bool"}
    )
    bodies = {
        body["function"]: body for body in binding["module"]["bodies"]
    }
    blocks = deepcopy(bodies["main"]["blocks"])
    blocks[0]["operations"].append(
        {
            "id": "choose",
            "op": "const.bool",
            "inputs": [
                {
                    "name": "literal",
                    "type_sha256": boolean,
                    "literal": True,
                }
            ],
            "outputs": [{"name": "value", "type_sha256": boolean}],
            "effects": [],
        }
    )
    edge = [
        {"source": "param:left", "type_sha256": integer},
        {"source": "param:right", "type_sha256": integer},
    ]
    blocks[0]["terminator"] = {
        "kind": "branch",
        "condition": {
            "source": "choose:value",
            "type_sha256": boolean,
        },
        "true_target": "next",
        "true_arguments": edge,
        "false_target": "unused",
        "false_arguments": edge,
    }
    blocks.append(
        {
            "name": "unused",
            "parameters": [
                {"name": "left", "type_sha256": integer},
                {"name": "right", "type_sha256": integer},
            ],
            "operations": [
                {
                    "id": "dead-sum",
                    "op": "arith.add",
                    "inputs": [
                        {
                            "name": "left",
                            "type_sha256": integer,
                            "source": "param:left",
                        },
                        {
                            "name": "right",
                            "type_sha256": integer,
                            "source": "param:right",
                        },
                    ],
                    "outputs": [
                        {"name": "value", "type_sha256": integer}
                    ],
                    "effects": [],
                }
            ],
            "terminator": {
                "kind": "return",
                "value": {
                    "source": "dead-sum:value",
                    "type_sha256": integer,
                },
            },
        }
    )
    main = build_structured_function_body_0_3(
        interface, "main", "entry", blocks
    )
    module = build_structured_linked_module_0_3(
        interface, {"helper": bodies["helper"], "main": main}
    )
    new_binding = build_structured_memory_binding_0_3(
        module, binding["access_plan"], "main", "entry"
    )
    if dead:
        value["read_targets"][1].update(
            {
                "function": "main",
                "block": "unused",
                "ssa_operation": "dead-sum",
                "input": "right",
            }
        )
    return build_structured_memory_execution_plan_0_3(
        new_binding,
        value["value_program"],
        value["entrypoint"],
        value["arguments"],
        value["limits"],
        value["write_sources"],
        value["read_targets"],
    )


def joined_write_fixture(
    *, take_true: bool, declared: int, internal: bool = False
) -> dict:
    from ailig.validator import canonical_hash

    value = fixture()
    binding = value["binding"]
    interface = binding["module"]["interface"]
    integer = value["read_targets"][0]["type_sha256"]
    boolean = next(
        descriptor["type_sha256"]
        for descriptor in interface["types"]
        if descriptor["type"] == {"kind": "primitive", "name": "bool"}
    )
    original_bodies = {
        body["function"]: body for body in binding["module"]["bodies"]
    }
    edge_left = [{"source": "param:left", "type_sha256": integer}]
    edge_right = [{"source": "param:right", "type_sha256": integer}]
    blocks = [
        {
            "name": "entry",
            "parameters": [
                {"name": "left", "type_sha256": integer},
                {"name": "right", "type_sha256": integer},
            ],
            "operations": [
                {
                    "id": "choose",
                    "op": "const.bool",
                    "inputs": [
                        {
                            "name": "literal",
                            "type_sha256": boolean,
                            "literal": take_true,
                        }
                    ],
                    "outputs": [
                        {"name": "value", "type_sha256": boolean}
                    ],
                    "effects": [],
                }
            ],
            "terminator": {
                "kind": "branch",
                "condition": {
                    "source": "choose:value",
                    "type_sha256": boolean,
                },
                "true_target": "left-path",
                "true_arguments": edge_left,
                "false_target": "right-path",
                "false_arguments": edge_right,
            },
        },
        {
            "name": "left-path",
            "parameters": [{"name": "selected", "type_sha256": integer}],
            "operations": [],
            "terminator": {
                "kind": "jump",
                "target": "join",
                "arguments": [
                    {
                        "source": "param:selected",
                        "type_sha256": integer,
                    }
                ],
            },
        },
        {
            "name": "right-path",
            "parameters": [{"name": "selected", "type_sha256": integer}],
            "operations": [],
            "terminator": {
                "kind": "jump",
                "target": "join",
                "arguments": [
                    {
                        "source": "param:selected",
                        "type_sha256": integer,
                    }
                ],
            },
        },
        {
            "name": "join",
            "parameters": [{"name": "selected", "type_sha256": integer}],
            "operations": (
                [
                    {
                        "id": "increment",
                        "op": "arith.add",
                        "inputs": [
                            {
                                "name": "left",
                                "type_sha256": integer,
                                "source": "param:selected",
                            },
                            {
                                "name": "right",
                                "type_sha256": integer,
                                "literal": 1,
                            },
                        ],
                        "outputs": [
                            {"name": "value", "type_sha256": integer}
                        ],
                        "effects": [],
                    }
                ]
                if internal
                else []
            ),
            "terminator": {
                "kind": "return",
                "value": {
                    "source": (
                        "increment:value" if internal else "param:selected"
                    ),
                    "type_sha256": integer,
                },
            },
        },
    ]
    blocks.sort(key=lambda block: block["name"])
    main = build_structured_function_body_0_3(
        interface, "main", "entry", blocks
    )
    module = build_structured_linked_module_0_3(
        interface,
        {"helper": original_bodies["helper"], "main": main},
    )
    new_binding = build_structured_memory_binding_0_3(
        module, binding["access_plan"], "main", "entry"
    )
    memory = deepcopy(value["value_program"])
    memory["writes"][0]["value"] = declared
    memory["value_program_sha256"] = canonical_hash(
        {
            key: member
            for key, member in memory.items()
            if key != "value_program_sha256"
        }
    )
    read_targets = [
        {
            "operation_id": operation_id,
            "target": "parameter",
            "function": "main",
            "parameter": parameter,
            "type_sha256": integer,
        }
        for operation_id, parameter in [
            ("read-left", "left"),
            ("read-right", "right"),
        ]
    ]
    return build_structured_memory_execution_plan_0_3(
        new_binding,
        memory,
        "main",
        value["arguments"],
        value["limits"],
        [{
            "operation_id": "write",
            "source": "operation" if internal else "return",
            "type_sha256": integer,
            **(
                {
                    "function": "main",
                    "block": "join",
                    "ssa_operation": "increment",
                    "output": "value",
                }
                if internal
                else {}
            ),
        }],
        read_targets,
    )


class StructuredMemoryExecution03Tests(unittest.TestCase):
    def test_reads_cross_block_and_call_into_ssa(self) -> None:
        receipt = execute_structured_memory_plan_0_3(fixture())
        self.assertEqual(16, receipt["result"]["value"])
        self.assertEqual([7, 9], [
            item["value"] for item in receipt["reads"]
        ])
        self.assertEqual([7, 9], [
            item["value"] for item in receipt["read_bindings"]
        ])
        self.assertTrue(
            receipt["final_regions"][0]["bytes_hex"].startswith(
                "2a00000000000000"
            )
        )

    def test_rejects_declared_write_that_differs_from_return(self) -> None:
        value = fixture()
        value["value_program"]["writes"][0]["value"] = 41
        from ailig.validator import canonical_hash

        memory = value["value_program"]
        memory["value_program_sha256"] = canonical_hash(
            {
                key: member
                for key, member in memory.items()
                if key != "value_program_sha256"
            }
        )
        value["execution_plan_sha256"] = canonical_hash(
            {
                key: member
                for key, member in value.items()
                if key != "execution_plan_sha256"
            }
        )
        with self.assertRaisesRegex(ValidationError, "differs"):
            execute_structured_memory_plan_0_3(value)

    def test_write_uses_result_of_executed_pure_call(self) -> None:
        value = call_write_fixture(declared=16)
        receipt = execute_structured_memory_plan_0_3(value)
        self.assertEqual(16, receipt["result"]["value"])
        self.assertTrue(
            receipt["final_regions"][0]["bytes_hex"].startswith(
                (16).to_bytes(8, "little", signed=True).hex()
            )
        )
        with self.assertRaisesRegex(ValidationError, "differs"):
            execute_structured_memory_plan_0_3(
                call_write_fixture(declared=15)
            )
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "call-write.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-memory-plan-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(
                receipt,
                json.loads(completed.stdout),
            )

    def test_write_uses_internal_result_inside_called_function(self) -> None:
        value = call_write_fixture(declared=16, inside_callee=True)
        receipt = execute_structured_memory_plan_0_3(value)
        self.assertEqual(16, receipt["result"]["value"])
        with self.assertRaisesRegex(ValidationError, "differs"):
            execute_structured_memory_plan_0_3(
                call_write_fixture(declared=17, inside_callee=True)
            )
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "callee-internal-write.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-memory-plan-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(receipt, json.loads(completed.stdout))

    def test_write_selects_explicit_repeated_call_occurrence(self) -> None:
        for occurrence, expected in [(0, 16), (1, 5)]:
            with self.subTest(occurrence=occurrence):
                value = repeated_call_write_fixture(
                    declared=expected, occurrence=occurrence
                )
                receipt = execute_structured_memory_plan_0_3(value)
                self.assertEqual(5, receipt["result"]["value"])
                self.assertTrue(
                    receipt["final_regions"][0]["bytes_hex"].startswith(
                        expected.to_bytes(8, "little", signed=True).hex()
                    )
                )
                if RUST_BINARY.exists():
                    with tempfile.TemporaryDirectory() as directory:
                        path = Path(directory) / "repeated-call-write.json"
                        path.write_text(json.dumps(value), encoding="utf-8")
                        completed = subprocess.run(
                            [
                                str(RUST_BINARY),
                                "execute-structured-memory-plan-0.3",
                                str(path),
                            ],
                            check=True,
                            capture_output=True,
                            text=True,
                        )
                    self.assertEqual(receipt, json.loads(completed.stdout))

    def test_rejects_ambiguous_or_missing_write_occurrence(self) -> None:
        with self.assertRaisesRegex(ValidationError, "ambiguous"):
            execute_structured_memory_plan_0_3(
                repeated_call_write_fixture(declared=16, occurrence=None)
            )
        with self.assertRaisesRegex(ValidationError, "was not executed"):
            execute_structured_memory_plan_0_3(
                repeated_call_write_fixture(declared=16, occurrence=2)
            )
        if RUST_BINARY.exists():
            value = repeated_call_write_fixture(
                declared=16, occurrence=None
            )
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "ambiguous-call-write.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-memory-plan-0.3",
                        str(path),
                    ],
                    capture_output=True,
                    text=True,
                )
            self.assertNotEqual(0, completed.returncode)
            self.assertIn("ambiguous", completed.stderr)

    def test_rejects_invalid_write_occurrence(self) -> None:
        from ailig.validator import canonical_hash

        for occurrence in [-1, True, 0x100000000]:
            with self.subTest(occurrence=occurrence):
                value = call_write_fixture(declared=16)
                value["write_sources"][0]["occurrence"] = occurrence
                value["execution_plan_sha256"] = canonical_hash(
                    {
                        key: member
                        for key, member in value.items()
                        if key != "execution_plan_sha256"
                    }
                )
                with self.assertRaisesRegex(ValidationError, "u32"):
                    execute_structured_memory_plan_0_3(value)

    def test_read_targets_explicit_repeated_operation_occurrence(self) -> None:
        for occurrence, declared, result in [(0, 16, 5), (1, 11, 11)]:
            with self.subTest(occurrence=occurrence):
                value = repeated_call_read_fixture(
                    declared=declared, occurrence=occurrence
                )
                receipt = execute_structured_memory_plan_0_3(value)
                self.assertEqual(result, receipt["result"]["value"])
                self.assertTrue(
                    receipt["final_regions"][0]["bytes_hex"].startswith(
                        declared.to_bytes(8, "little", signed=True).hex()
                    )
                )
                if RUST_BINARY.exists():
                    with tempfile.TemporaryDirectory() as directory:
                        path = Path(directory) / "repeated-call-read.json"
                        path.write_text(json.dumps(value), encoding="utf-8")
                        completed = subprocess.run(
                            [
                                str(RUST_BINARY),
                                "execute-structured-memory-plan-0.3",
                                str(path),
                            ],
                            check=True,
                            capture_output=True,
                            text=True,
                        )
                    self.assertEqual(receipt, json.loads(completed.stdout))

    def test_trace_proves_repeated_operation_occurrences(self) -> None:
        value = repeated_call_write_fixture(declared=5, occurrence=1)
        receipt = execute_structured_linked_module_0_3(
            value["binding"]["module"],
            value["entrypoint"],
            value["arguments"],
            value["limits"],
        )
        helper = [
            item
            for item in receipt["trace"]
            if item.get("function") == "helper"
            and item.get("operation") == "sum"
        ]
        self.assertEqual([0, 1], [item["occurrence"] for item in helper])
        self.assertEqual([84, 5], [item["value"] for item in helper])

    def test_rejects_ambiguous_or_missing_read_occurrence(self) -> None:
        with self.assertRaisesRegex(ValidationError, "ambiguous"):
            execute_structured_memory_plan_0_3(
                repeated_call_read_fixture(declared=16, occurrence=None)
            )
        with self.assertRaisesRegex(ValidationError, "was not executed"):
            execute_structured_memory_plan_0_3(
                repeated_call_read_fixture(declared=16, occurrence=2)
            )

    def test_rejects_invalid_read_occurrence(self) -> None:
        from ailig.validator import canonical_hash

        for occurrence in [-1, True, 0x100000000]:
            with self.subTest(occurrence=occurrence):
                value = fixture()
                value["read_targets"][1]["occurrence"] = occurrence
                value["execution_plan_sha256"] = canonical_hash(
                    {
                        key: member
                        for key, member in value.items()
                        if key != "execution_plan_sha256"
                    }
                )
                with self.assertRaisesRegex(ValidationError, "u32"):
                    execute_structured_memory_plan_0_3(value)

    def test_rejects_unknown_or_untyped_internal_ssa_source(self) -> None:
        from ailig.validator import canonical_hash

        value = fixture()
        value["write_sources"][0]["ssa_operation"] = "missing"
        value["execution_plan_sha256"] = canonical_hash(
            {
                key: member
                for key, member in value.items()
                if key != "execution_plan_sha256"
            }
        )
        with self.assertRaisesRegex(ValidationError, "internal SSA source"):
            execute_structured_memory_plan_0_3(value)

    def test_rejects_read_target_with_wrong_parameter_type(self) -> None:
        from ailig.validator import canonical_hash

        value = fixture()
        value["read_targets"][0]["parameter"] = "missing"
        value["execution_plan_sha256"] = canonical_hash(
            {
                key: member
                for key, member in value.items()
                if key != "execution_plan_sha256"
            }
        )
        with self.assertRaisesRegex(ValidationError, "read-to-parameter"):
            execute_structured_memory_plan_0_3(value)

    def test_rejects_unknown_direct_ssa_input_target(self) -> None:
        from ailig.validator import canonical_hash

        value = fixture()
        value["read_targets"][1]["input"] = "missing"
        value["execution_plan_sha256"] = canonical_hash(
            {
                key: member
                for key, member in value.items()
                if key != "execution_plan_sha256"
            }
        )
        with self.assertRaisesRegex(ValidationError, "read-to-parameter"):
            execute_structured_memory_plan_0_3(value)

    def test_rejects_valid_direct_target_on_dead_branch(self) -> None:
        value = branch_target_fixture(dead=True)
        with self.assertRaisesRegex(ValidationError, "was not executed"):
            execute_structured_memory_plan_0_3(value)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "dead-target.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-memory-plan-0.3",
                        str(path),
                    ],
                    capture_output=True,
                    text=True,
                )
            self.assertNotEqual(0, completed.returncode)
            self.assertIn("was not executed", completed.stderr)

    def test_rejects_write_source_on_dead_branch(self) -> None:
        from ailig.validator import canonical_hash

        value = branch_target_fixture(dead=True)
        identity = value["write_sources"][0]["type_sha256"]
        value["write_sources"] = [
            {
                "operation_id": "write",
                "source": "operation",
                "type_sha256": identity,
                "function": "main",
                "block": "unused",
                "ssa_operation": "dead-sum",
                "output": "value",
            }
        ]
        value["execution_plan_sha256"] = canonical_hash(
            {
                key: member
                for key, member in value.items()
                if key != "execution_plan_sha256"
            }
        )
        with self.assertRaisesRegex(ValidationError, "was not executed"):
            execute_structured_memory_plan_0_3(value)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "dead-write-source.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-memory-plan-0.3",
                        str(path),
                    ],
                    capture_output=True,
                    text=True,
                )
            self.assertNotEqual(0, completed.returncode)
            self.assertIn("was not executed", completed.stderr)

    def test_accepts_direct_target_reached_through_live_branch(self) -> None:
        receipt = execute_structured_memory_plan_0_3(
            branch_target_fixture(dead=False)
        )
        self.assertEqual(16, receipt["result"]["value"])

    def test_write_uses_only_value_selected_at_control_flow_join(self) -> None:
        cases = [(True, 7), (False, 9)]
        for take_true, expected in cases:
            with self.subTest(take_true=take_true):
                value = joined_write_fixture(
                    take_true=take_true, declared=expected
                )
                receipt = execute_structured_memory_plan_0_3(value)
                self.assertEqual(expected, receipt["result"]["value"])
                self.assertTrue(
                    receipt["final_regions"][0]["bytes_hex"].startswith(
                        expected.to_bytes(
                            8, "little", signed=True
                        ).hex()
                    )
                )
                main = next(
                    body
                    for body in value["binding"]["module"]["bodies"]
                    if body["function"] == "main"
                )
                self.assertEqual(
                    2,
                    sum(
                        block["terminator"].get("target") == "join"
                        for block in main["blocks"]
                    ),
                )
        with self.assertRaisesRegex(ValidationError, "differs"):
            execute_structured_memory_plan_0_3(
                joined_write_fixture(take_true=True, declared=9)
            )
        if RUST_BINARY.exists():
            value = joined_write_fixture(take_true=False, declared=9)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "joined-write.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-memory-plan-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(
                execute_structured_memory_plan_0_3(value),
                json.loads(completed.stdout),
            )

    def test_write_uses_internal_operation_after_control_flow_join(self) -> None:
        for take_true, expected in [(True, 8), (False, 10)]:
            with self.subTest(take_true=take_true):
                value = joined_write_fixture(
                    take_true=take_true, declared=expected, internal=True
                )
                receipt = execute_structured_memory_plan_0_3(value)
                self.assertEqual(expected, receipt["result"]["value"])
                self.assertTrue(
                    receipt["final_regions"][0]["bytes_hex"].startswith(
                        expected.to_bytes(8, "little", signed=True).hex()
                    )
                )
        with self.assertRaisesRegex(ValidationError, "differs"):
            execute_structured_memory_plan_0_3(
                joined_write_fixture(
                    take_true=True, declared=10, internal=True
                )
            )
        if RUST_BINARY.exists():
            value = joined_write_fixture(
                take_true=False, declared=10, internal=True
            )
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "joined-internal-write.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-memory-plan-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(
                execute_structured_memory_plan_0_3(value),
                json.loads(completed.stdout),
            )

    def test_rejects_incomplete_reordered_or_duplicate_read_targets(self) -> None:
        from ailig.validator import canonical_hash

        cases = []
        incomplete = fixture()
        incomplete["read_targets"] = incomplete["read_targets"][:1]
        cases.append((incomplete, "cover reads"))
        reordered = fixture()
        reordered["read_targets"].reverse()
        cases.append((reordered, "cover reads"))
        duplicate = fixture()
        duplicate["read_targets"][1] = {
            **duplicate["read_targets"][0],
            "operation_id": "read-right",
        }
        cases.append((duplicate, "must be unique"))
        for value, message in cases:
            with self.subTest(message=message):
                value["execution_plan_sha256"] = canonical_hash(
                    {
                        key: member
                        for key, member in value.items()
                        if key != "execution_plan_sha256"
                    }
                )
                with self.assertRaisesRegex(ValidationError, message):
                    execute_structured_memory_plan_0_3(value)

    @unittest.skipUnless(RUST_BINARY.exists(), "Rust validator has not been built")
    def test_python_and_rust_receipts_are_identical(self) -> None:
        for value in [fixture(), branch_target_fixture(dead=False)]:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "execution-plan.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-memory-plan-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(
                execute_structured_memory_plan_0_3(value),
                json.loads(completed.stdout),
            )


if __name__ == "__main__":
    unittest.main()
