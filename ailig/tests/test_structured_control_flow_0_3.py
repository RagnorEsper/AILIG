import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.function_module_0_2 import encode_function_module_0_2
from ailig.semantic_ir import decode_semantic_function_module
from ailig.structured_control_flow_0_3 import (
    build_structured_function_body_0_3,
    validate_structured_function_body_0_3,
)
from ailig.structured_executor_0_3 import (
    StructuredExecutionLimitError,
    execute_structured_function_body_0_3,
    validate_structured_execution_receipt_0_3,
)
from ailig.structured_execution_limits_0_3 import (
    build_structured_execution_limits_0_3,
)
from ailig.structured_execution_requirements_0_3 import (
    build_structured_execution_requirements_0_3,
    validate_structured_execution_requirements_0_3,
)
from ailig.structured_execution_outcome_0_3 import (
    execute_structured_function_body_outcome_0_3,
    validate_structured_execution_outcome_0_3,
)
from ailig.structured_opcode_corpus_0_3 import (
    build_structured_opcode_corpus_0_3,
)
from ailig.structured_graph_corpus_0_3 import (
    build_structured_graph_corpus_0_3,
)
from ailig.structured_seeded_dag_0_3 import (
    build_seeded_structured_dag_0_3,
    mutate_seeded_dag_invalid_0_3,
)
from ailig.structured_dag_campaign_0_3 import (
    build_structured_dag_campaign_0_3,
    validate_structured_dag_campaign_0_3,
)
from ailig.structured_promotion_0_3 import (
    build_structured_coverage_0_3,
    build_structured_promotion_evaluation_0_3,
    validate_structured_coverage_0_3,
    validate_structured_promotion_evaluation_0_3,
)
from ailig.structured_linked_module_0_3 import (
    build_structured_linked_module_0_3,
    validate_structured_linked_module_0_3,
)
from ailig.structured_linked_executor_0_3 import (
    StructuredLinkedExecutionLimitError,
    execute_structured_linked_module_0_3,
    validate_structured_linked_execution_receipt_0_3,
)
from ailig.structured_linked_execution_limits_0_3 import (
    build_structured_linked_execution_limits_0_3,
)
from ailig.structured_linked_execution_requirements_0_3 import (
    build_structured_linked_execution_requirements_0_3,
    validate_structured_linked_execution_requirements_0_3,
)
from ailig.validator import ValidationError, canonical_hash


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = (
    ROOT
    / "validator-rs"
    / "target"
    / "debug"
    / ("ailig-validator.exe" if os.name == "nt" else "ailig-validator")
)


class StructuredControlFlow03Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        raw = json.loads(
            (ROOT / "conformance" / "function_module_0_2.json").read_text(
                encoding="utf-8"
            )
        )
        cls.interface, _ = encode_function_module_0_2(
            decode_semantic_function_module(raw)
        )
        descriptors = {
            item["type"]["name"]: item["type_sha256"]
            for item in cls.interface["types"]
            if item["type"]["kind"] == "primitive"
        }
        cls.bool_type = descriptors["bool"]
        cls.i32_type = descriptors["i32"]
        cls.i64_type = descriptors["i64"]

    def body(self) -> dict:
        entry_parameters = [
            {"name": "condition", "type_sha256": self.bool_type},
            {"name": "no", "type_sha256": self.i64_type},
            {"name": "yes", "type_sha256": self.i64_type},
        ]
        return build_structured_function_body_0_3(
            self.interface,
            "main",
            "entry",
            [
                {
                    "name": "entry",
                    "parameters": entry_parameters,
                    "operations": [],
                    "terminator": {
                        "kind": "branch",
                        "condition": {
                            "source": "param:condition",
                            "type_sha256": self.bool_type,
                        },
                        "true_target": "true",
                        "true_arguments": [
                            {
                                "source": "param:yes",
                                "type_sha256": self.i64_type,
                            }
                        ],
                        "false_target": "false",
                        "false_arguments": [
                            {
                                "source": "param:no",
                                "type_sha256": self.i64_type,
                            }
                        ],
                    },
                },
                {
                    "name": "false",
                    "parameters": [
                        {"name": "value", "type_sha256": self.i64_type}
                    ],
                    "operations": [],
                    "terminator": {
                        "kind": "return",
                        "value": {
                            "source": "param:value",
                            "type_sha256": self.i64_type,
                        },
                    },
                },
                {
                    "name": "true",
                    "parameters": [
                        {"name": "value", "type_sha256": self.i64_type}
                    ],
                    "operations": [],
                    "terminator": {
                        "kind": "return",
                        "value": {
                            "source": "param:value",
                            "type_sha256": self.i64_type,
                        },
                    },
                },
            ],
        )

    def operation_body(self) -> dict:
        body = deepcopy(self.body())
        body["blocks"][2]["operations"] = [
            {
                "id": "double",
                "op": "arith.add",
                "inputs": [
                    {
                        "name": "left",
                        "type_sha256": self.i64_type,
                        "source": "param:value",
                    },
                    {
                        "name": "right",
                        "type_sha256": self.i64_type,
                        "source": "param:value",
                    },
                ],
                "outputs": [
                    {"name": "value", "type_sha256": self.i64_type}
                ],
                "effects": [],
            }
        ]
        body["blocks"][2]["terminator"]["value"]["source"] = "double:value"
        return self.rehash(body)

    def call_bodies(self) -> dict[str, dict]:
        helper = build_structured_function_body_0_3(
            self.interface,
            "helper",
            "entry",
            [
                {
                    "name": "entry",
                    "parameters": [
                        {"name": "left", "type_sha256": self.i32_type},
                        {"name": "right", "type_sha256": self.i32_type},
                    ],
                    "operations": [
                        {
                            "id": "value",
                            "op": "arith.add",
                            "inputs": [
                                {
                                    "name": "left",
                                    "type_sha256": self.i32_type,
                                    "source": "param:left",
                                },
                                {
                                    "name": "right",
                                    "type_sha256": self.i32_type,
                                    "source": "param:right",
                                },
                            ],
                            "outputs": [
                                {
                                    "name": "value",
                                    "type_sha256": self.i32_type,
                                }
                            ],
                            "effects": [],
                        }
                    ],
                    "terminator": {
                        "kind": "return",
                        "value": {
                            "source": "value:value",
                            "type_sha256": self.i32_type,
                        },
                    },
                }
            ],
        )
        wrapper = build_structured_function_body_0_3(
            self.interface,
            "wrapper",
            "entry",
            [
                {
                    "name": "entry",
                    "parameters": [
                        {"name": "left", "type_sha256": self.i32_type},
                        {"name": "right", "type_sha256": self.i32_type},
                    ],
                    "operations": [
                        {
                            "id": "value",
                            "op": "call.pure",
                            "callee": "helper",
                            "inputs": [
                                {
                                    "name": "left",
                                    "type_sha256": self.i32_type,
                                    "source": "param:left",
                                },
                                {
                                    "name": "right",
                                    "type_sha256": self.i32_type,
                                    "source": "param:right",
                                },
                            ],
                            "outputs": [
                                {
                                    "name": "value",
                                    "type_sha256": self.i32_type,
                                }
                            ],
                            "effects": [],
                        }
                    ],
                    "terminator": {
                        "kind": "return",
                        "value": {
                            "source": "value:value",
                            "type_sha256": self.i32_type,
                        },
                    },
                }
            ],
        )
        return {"helper": helper, "main": self.body(), "wrapper": wrapper}

    @staticmethod
    def rehash(body: dict) -> dict:
        body["body_sha256"] = canonical_hash(
            {key: value for key, value in body.items() if key != "body_sha256"}
        )
        return body

    def test_typed_branch_is_content_addressed(self) -> None:
        body = self.body()
        self.assertEqual(body, validate_structured_function_body_0_3(body))
        self.assertEqual(64, len(body["body_sha256"]))

    def test_executes_only_true_edge(self) -> None:
        receipt = execute_structured_function_body_0_3(
            self.body(),
            [
                {"type_sha256": self.bool_type, "value": True},
                {"type_sha256": self.i64_type, "value": 10},
                {"type_sha256": self.i64_type, "value": 42},
            ],
        )
        self.assertEqual(42, receipt["result"]["value"])
        self.assertEqual(["entry", "true"], [
            item["block"] for item in receipt["trace"]
        ])
        self.assertEqual([], receipt["effects"])
        self.assertEqual(64, len(receipt["execution_sha256"]))
        self.assertEqual(
            receipt, validate_structured_execution_receipt_0_3(receipt)
        )

    def test_executes_only_false_edge(self) -> None:
        receipt = execute_structured_function_body_0_3(
            self.body(),
            [
                {"type_sha256": self.bool_type, "value": False},
                {"type_sha256": self.i64_type, "value": 10},
                {"type_sha256": self.i64_type, "value": 42},
            ],
        )
        self.assertEqual(10, receipt["result"]["value"])
        self.assertEqual("false", receipt["trace"][0]["target"])

    def test_python_and_rust_receipts_are_identical(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            for body in (self.body(), self.operation_body()):
                body_path.write_text(
                    json.dumps(body, separators=(",", ":")),
                    encoding="utf-8",
                )
                for condition in (False, True):
                    arguments = [
                        {"type_sha256": self.bool_type, "value": condition},
                        {"type_sha256": self.i64_type, "value": 10},
                        {"type_sha256": self.i64_type, "value": 42},
                    ]
                    arguments_path.write_text(
                        json.dumps(arguments, separators=(",", ":")),
                        encoding="utf-8",
                    )
                    rust = json.loads(
                        subprocess.run(
                            [
                                str(RUST_BINARY),
                                "execute-structured-0.3",
                                str(body_path),
                                str(arguments_path),
                            ],
                            check=True,
                            capture_output=True,
                            text=True,
                        ).stdout
                    )
                    self.assertEqual(
                        execute_structured_function_body_0_3(body, arguments),
                        rust,
                    )

    def test_python_and_rust_reject_invalid_scalar(self) -> None:
        body = self.body()
        arguments = [
            {"type_sha256": self.bool_type, "value": "true"},
            {"type_sha256": self.i64_type, "value": 10},
            {"type_sha256": self.i64_type, "value": 42},
        ]
        with self.assertRaisesRegex(ValidationError, "expected bool"):
            execute_structured_function_body_0_3(body, arguments)
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            body_path.write_text(json.dumps(body), encoding="utf-8")
            arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
            rust = subprocess.run(
                [
                    str(RUST_BINARY),
                    "execute-structured-0.3",
                    str(body_path),
                    str(arguments_path),
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(0, rust.returncode)
            self.assertIn("value differs from bool", rust.stderr)

    def test_dead_branch_overflow_is_lazy_in_both_runtimes(self) -> None:
        body = self.operation_body()
        maximum = 2**63 - 1
        safe_arguments = [
            {"type_sha256": self.bool_type, "value": False},
            {"type_sha256": self.i64_type, "value": 10},
            {"type_sha256": self.i64_type, "value": maximum},
        ]
        self.assertEqual(
            10,
            execute_structured_function_body_0_3(
                body, safe_arguments
            )["result"]["value"],
        )
        failing_arguments = deepcopy(safe_arguments)
        failing_arguments[0]["value"] = True
        with self.assertRaisesRegex(ValidationError, "outside i64"):
            execute_structured_function_body_0_3(body, failing_arguments)
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            body_path.write_text(json.dumps(body), encoding="utf-8")
            for arguments, should_pass in (
                (safe_arguments, True),
                (failing_arguments, False),
            ):
                arguments_path.write_text(
                    json.dumps(arguments), encoding="utf-8"
                )
                rust = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-0.3",
                        str(body_path),
                        str(arguments_path),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(should_pass, rust.returncode == 0)
                if not should_pass:
                    self.assertIn("checked integer overflow", rust.stderr)

    def test_rejects_mistyped_edge(self) -> None:
        body = deepcopy(self.body())
        body["blocks"][0]["terminator"]["true_arguments"][0][
            "type_sha256"
        ] = self.bool_type
        with self.assertRaisesRegex(ValidationError, "mistyped edge source"):
            validate_structured_function_body_0_3(self.rehash(body))

    def test_rejects_cycle(self) -> None:
        body = deepcopy(self.body())
        body["blocks"][2]["terminator"] = {
            "kind": "jump",
            "target": "true",
            "arguments": [
                {"source": "param:value", "type_sha256": self.i64_type}
            ],
        }
        with self.assertRaisesRegex(ValidationError, "acyclic"):
            validate_structured_function_body_0_3(self.rehash(body))

    def test_rejects_unreachable_block(self) -> None:
        body = deepcopy(self.body())
        body["blocks"].append(
            {
                "name": "unused",
                "parameters": [
                    {"name": "value", "type_sha256": self.i64_type}
                ],
                "operations": [],
                "terminator": {
                    "kind": "return",
                    "value": {
                        "source": "param:value",
                        "type_sha256": self.i64_type,
                    },
                },
            }
        )
        with self.assertRaisesRegex(ValidationError, "reachable"):
            validate_structured_function_body_0_3(self.rehash(body))

    def test_executes_operation_only_in_selected_block(self) -> None:
        body = self.operation_body()
        yes = execute_structured_function_body_0_3(
            body,
            [
                {"type_sha256": self.bool_type, "value": True},
                {"type_sha256": self.i64_type, "value": 10},
                {"type_sha256": self.i64_type, "value": 42},
            ],
        )
        no = execute_structured_function_body_0_3(
            body,
            [
                {"type_sha256": self.bool_type, "value": False},
                {"type_sha256": self.i64_type, "value": 10},
                {"type_sha256": self.i64_type, "value": 42},
            ],
        )
        self.assertEqual(84, yes["result"]["value"])
        self.assertEqual(["arith.add"], [
            item["op"] for item in yes["trace"] if "op" in item
        ])
        self.assertEqual(10, no["result"]["value"])
        self.assertFalse([item for item in no["trace"] if "op" in item])

    def test_derives_exact_worst_path_requirements(self) -> None:
        requirements = build_structured_execution_requirements_0_3(
            self.operation_body()
        )
        self.assertEqual(1, requirements["max_operations"])
        self.assertEqual(3, requirements["max_trace_entries"])
        self.assertEqual(17, requirements["argument_bytes"])
        self.assertEqual(17, requirements["peak_live_value_bytes"])
        self.assertEqual(
            requirements,
            validate_structured_execution_requirements_0_3(requirements),
        )

    def test_exact_requirements_are_sufficient_limits(self) -> None:
        body = self.operation_body()
        requirements = build_structured_execution_requirements_0_3(body)
        arguments = [
            {"type_sha256": self.bool_type, "value": True},
            {"type_sha256": self.i64_type, "value": 10},
            {"type_sha256": self.i64_type, "value": 42},
        ]

        def limits(
            operations: int = requirements["max_operations"],
            trace: int = requirements["max_trace_entries"],
            argument_bytes: int = requirements["argument_bytes"],
            live_bytes: int = requirements["peak_live_value_bytes"],
        ) -> dict:
            return build_structured_execution_limits_0_3(
                operations, trace, argument_bytes, live_bytes
            )

        self.assertEqual(
            84,
            execute_structured_function_body_0_3(
                body, arguments, limits()
            )["result"]["value"],
        )
        cases = [
            (limits(operations=0), "operation_budget_exceeded"),
            (limits(trace=2), "trace_budget_exceeded"),
            (limits(argument_bytes=16), "argument_bytes_exceeded"),
            (limits(live_bytes=16), "live_value_bytes_exceeded"),
        ]
        for bounded, code in cases:
            with self.subTest(code=code), self.assertRaisesRegex(
                StructuredExecutionLimitError, code
            ):
                execute_structured_function_body_0_3(
                    body, arguments, bounded
                )

    def test_python_and_rust_bounded_execution_are_equivalent(self) -> None:
        body = self.operation_body()
        requirements = build_structured_execution_requirements_0_3(body)
        arguments = [
            {"type_sha256": self.bool_type, "value": True},
            {"type_sha256": self.i64_type, "value": 10},
            {"type_sha256": self.i64_type, "value": 42},
        ]
        exact = build_structured_execution_limits_0_3(
            requirements["max_operations"],
            requirements["max_trace_entries"],
            requirements["argument_bytes"],
            requirements["peak_live_value_bytes"],
        )
        cases = [
            (exact, None),
            (
                build_structured_execution_limits_0_3(0, 3, 17, 17),
                "operation_budget_exceeded",
            ),
            (
                build_structured_execution_limits_0_3(1, 2, 17, 17),
                "trace_budget_exceeded",
            ),
            (
                build_structured_execution_limits_0_3(1, 3, 16, 17),
                "argument_bytes_exceeded",
            ),
            (
                build_structured_execution_limits_0_3(1, 3, 17, 16),
                "live_value_bytes_exceeded",
            ),
        ]
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            limits_path = Path(directory) / "limits.json"
            body_path.write_text(json.dumps(body), encoding="utf-8")
            arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
            for limits, failure in cases:
                limits_path.write_text(json.dumps(limits), encoding="utf-8")
                rust = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-bounded-0.3",
                        str(body_path),
                        str(arguments_path),
                        str(limits_path),
                    ],
                    capture_output=True,
                    text=True,
                )
                if failure is None:
                    self.assertEqual(0, rust.returncode)
                    self.assertEqual(
                        execute_structured_function_body_0_3(
                            body, arguments, limits
                        ),
                        json.loads(rust.stdout),
                    )
                else:
                    self.assertNotEqual(0, rust.returncode)
                    self.assertIn(f"resource:{failure}", rust.stderr)

    def test_outcomes_have_stable_failure_codes(self) -> None:
        body = self.operation_body()
        arguments = [
            {"type_sha256": self.bool_type, "value": True},
            {"type_sha256": self.i64_type, "value": 10},
            {"type_sha256": self.i64_type, "value": 42},
        ]
        exact = build_structured_execution_limits_0_3(1, 3, 17, 17)
        success = execute_structured_function_body_outcome_0_3(
            body, arguments, exact
        )
        self.assertEqual("succeeded", success["status"])
        self.assertEqual(
            success, validate_structured_execution_outcome_0_3(success)
        )
        invalid_arguments = deepcopy(arguments)
        invalid_arguments[0]["value"] = "true"
        overflow_arguments = deepcopy(arguments)
        overflow_arguments[2]["value"] = 2**63 - 1
        invalid_body = deepcopy(body)
        invalid_body["entry_block"] = "missing"
        cases = [
            (
                invalid_body,
                arguments,
                exact,
                ("validation", "invalid_body"),
            ),
            (
                body,
                invalid_arguments,
                exact,
                ("argument", "invalid_arguments"),
            ),
            (
                body,
                overflow_arguments,
                exact,
                ("execution", "arithmetic_overflow"),
            ),
            (
                body,
                arguments,
                build_structured_execution_limits_0_3(0, 3, 17, 17),
                ("resource", "operation_budget_exceeded"),
            ),
            (
                body,
                arguments,
                build_structured_execution_limits_0_3(1, 2, 17, 17),
                ("resource", "trace_budget_exceeded"),
            ),
            (
                body,
                arguments,
                build_structured_execution_limits_0_3(1, 3, 16, 17),
                ("resource", "argument_bytes_exceeded"),
            ),
            (
                body,
                arguments,
                build_structured_execution_limits_0_3(1, 3, 17, 16),
                ("resource", "live_value_bytes_exceeded"),
            ),
        ]
        for candidate, candidate_arguments, limits, expected in cases:
            outcome = execute_structured_function_body_outcome_0_3(
                candidate, candidate_arguments, limits
            )
            self.assertEqual("failed", outcome["status"])
            self.assertEqual(
                expected,
                (outcome["failure"]["phase"], outcome["failure"]["code"]),
            )
            self.assertEqual(
                outcome, validate_structured_execution_outcome_0_3(outcome)
            )

    def test_python_and_rust_outcomes_are_identical(self) -> None:
        body = self.operation_body()
        arguments = [
            {"type_sha256": self.bool_type, "value": True},
            {"type_sha256": self.i64_type, "value": 10},
            {"type_sha256": self.i64_type, "value": 42},
        ]
        exact = build_structured_execution_limits_0_3(1, 3, 17, 17)
        invalid_body = deepcopy(body)
        invalid_body["entry_block"] = "missing"
        invalid_arguments = deepcopy(arguments)
        invalid_arguments[0]["value"] = "true"
        overflow_arguments = deepcopy(arguments)
        overflow_arguments[2]["value"] = 2**63 - 1
        cases = [
            (body, arguments, exact),
            (invalid_body, arguments, exact),
            (body, invalid_arguments, exact),
            (body, overflow_arguments, exact),
            (body, arguments, build_structured_execution_limits_0_3(0, 3, 17, 17)),
            (body, arguments, build_structured_execution_limits_0_3(1, 2, 17, 17)),
            (body, arguments, build_structured_execution_limits_0_3(1, 3, 16, 17)),
            (body, arguments, build_structured_execution_limits_0_3(1, 3, 17, 16)),
        ]
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            limits_path = Path(directory) / "limits.json"
            for candidate, candidate_arguments, limits in cases:
                body_path.write_text(json.dumps(candidate), encoding="utf-8")
                arguments_path.write_text(
                    json.dumps(candidate_arguments), encoding="utf-8"
                )
                limits_path.write_text(json.dumps(limits), encoding="utf-8")
                rust = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "execute-structured-outcome-0.3",
                            str(body_path),
                            str(arguments_path),
                            str(limits_path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
                self.assertEqual(
                    execute_structured_function_body_outcome_0_3(
                        candidate, candidate_arguments, limits
                    ),
                    rust,
                )

    def test_all_local_opcodes_have_cross_runtime_receipts(self) -> None:
        corpus = build_structured_opcode_corpus_0_3(self.interface)
        self.assertEqual(
            [
                "const.int",
                "const.bool",
                "arith.add",
                "arith.sub",
                "arith.mul",
                "cmp.eq",
                "cmp.lt",
                "value.select",
            ],
            [case["name"] for case in corpus],
        )
        self.assertEqual(
            len(corpus),
            len({case["body"]["body_sha256"] for case in corpus}),
        )
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            for case in corpus:
                body_path.write_text(
                    json.dumps(case["body"]), encoding="utf-8"
                )
                arguments_path.write_text(
                    json.dumps(case["arguments"]), encoding="utf-8"
                )
                python = execute_structured_function_body_0_3(
                    case["body"], case["arguments"]
                )
                rust = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "execute-structured-0.3",
                            str(body_path),
                            str(arguments_path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
                self.assertEqual(case["expected"], python["result"]["value"])
                self.assertEqual(python, rust)
                requirements = (
                    build_structured_execution_requirements_0_3(case["body"])
                )
                self.assertEqual(1, requirements["max_operations"])
                self.assertEqual(
                    3 if case["name"] in {"const.bool", "cmp.eq", "cmp.lt"} else 2,
                    requirements["max_trace_entries"],
                )

    def test_acyclic_graph_corpus_has_cross_runtime_parity(self) -> None:
        corpus = build_structured_graph_corpus_0_3(self.interface)
        self.assertEqual(5, len(corpus))
        self.assertEqual(
            3, len({case["body"]["body_sha256"] for case in corpus})
        )
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            for case in corpus:
                body_path.write_text(
                    json.dumps(case["body"]), encoding="utf-8"
                )
                arguments_path.write_text(
                    json.dumps(case["arguments"]), encoding="utf-8"
                )
                python = execute_structured_function_body_0_3(
                    case["body"], case["arguments"]
                )
                rust = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "execute-structured-0.3",
                            str(body_path),
                            str(arguments_path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
                self.assertEqual(case["expected"], python["result"]["value"])
                self.assertEqual(
                    case["path"],
                    [
                        entry["block"]
                        for entry in python["trace"]
                        if "terminator" in entry
                    ],
                )
                self.assertEqual(python, rust)
                python_requirements = (
                    build_structured_execution_requirements_0_3(case["body"])
                )
                rust_requirements = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "derive-structured-requirements-0.3",
                            str(body_path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
                self.assertEqual(case["operations"], python_requirements["max_operations"])
                self.assertEqual(case["trace"], python_requirements["max_trace_entries"])
                self.assertEqual(python_requirements, rust_requirements)

    def test_seeded_dags_are_reproducible_and_cross_runtime(self) -> None:
        seeds = [1, 7, 42, 20_260_729]
        bodies = [
            build_seeded_structured_dag_0_3(self.interface, seed)
            for seed in seeds
        ]
        self.assertEqual(
            bodies,
            [
                build_seeded_structured_dag_0_3(self.interface, seed)
                for seed in seeds
            ],
        )
        self.assertEqual(
            len(seeds), len({body["body_sha256"] for body in bodies})
        )
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            for body in bodies:
                body_path.write_text(json.dumps(body), encoding="utf-8")
                for condition in (False, True):
                    arguments = [
                        {"type_sha256": self.bool_type, "value": condition},
                        {"type_sha256": self.i64_type, "value": 10},
                        {"type_sha256": self.i64_type, "value": 42},
                    ]
                    arguments_path.write_text(
                        json.dumps(arguments), encoding="utf-8"
                    )
                    python = execute_structured_function_body_0_3(
                        body, arguments
                    )
                    rust = json.loads(
                        subprocess.run(
                            [
                                str(RUST_BINARY),
                                "execute-structured-0.3",
                                str(body_path),
                                str(arguments_path),
                            ],
                            check=True,
                            capture_output=True,
                            text=True,
                        ).stdout
                    )
                    self.assertEqual(python, rust)

    def test_seeded_invalid_mutations_fail_in_both_runtimes(self) -> None:
        body = build_seeded_structured_dag_0_3(self.interface, 42)
        mutations = mutate_seeded_dag_invalid_0_3(body, self.bool_type)
        expectations = {
            "cycle": "acyclic",
            "mistyped-edge": "mistyped edge source",
            "unreachable": "reachable",
        }
        arguments = [
            {"type_sha256": self.bool_type, "value": False},
            {"type_sha256": self.i64_type, "value": 10},
            {"type_sha256": self.i64_type, "value": 42},
        ]
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
            for mutation in mutations:
                with self.assertRaisesRegex(
                    ValidationError, expectations[mutation["name"]]
                ):
                    validate_structured_function_body_0_3(mutation["body"])
                body_path.write_text(
                    json.dumps(mutation["body"]), encoding="utf-8"
                )
                rust = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-structured-0.3",
                        str(body_path),
                        str(arguments_path),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(0, rust.returncode)

    def test_seeded_property_campaign_is_pinned_and_cross_runtime(self) -> None:
        campaign = build_structured_dag_campaign_0_3(self.interface)
        self.assertEqual(
            "2ac3d074d194700de93b10331d5374292957356f555df7df660ee02dee4b20d7",
            campaign["campaign_sha256"],
        )
        self.assertEqual(24, campaign["case_count"])
        self.assertEqual(3, campaign["negative_count"])
        self.assertEqual(
            campaign, validate_structured_dag_campaign_0_3(campaign)
        )
        self.assertEqual(
            campaign,
            build_structured_dag_campaign_0_3(self.interface),
        )
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            for case in campaign["cases"]:
                body = build_seeded_structured_dag_0_3(
                    self.interface, case["seed"], case["node_count"]
                )
                body_path.write_text(json.dumps(body), encoding="utf-8")
                rust_requirements = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "derive-structured-requirements-0.3",
                            str(body_path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
                self.assertEqual(
                    case["requirements_sha256"],
                    rust_requirements["requirements_sha256"],
                )
                for condition, member in (
                    (False, "false_execution_sha256"),
                    (True, "true_execution_sha256"),
                ):
                    arguments = [
                        {"type_sha256": self.bool_type, "value": condition},
                        {"type_sha256": self.i64_type, "value": 10},
                        {"type_sha256": self.i64_type, "value": 42},
                    ]
                    arguments_path.write_text(
                        json.dumps(arguments), encoding="utf-8"
                    )
                    receipt = json.loads(
                        subprocess.run(
                            [
                                str(RUST_BINARY),
                                "execute-structured-0.3",
                                str(body_path),
                                str(arguments_path),
                            ],
                            check=True,
                            capture_output=True,
                            text=True,
                        ).stdout
                    )
                    self.assertEqual(
                        case[member], receipt["execution_sha256"]
                    )

    def test_measured_promotion_gate_remains_honestly_blocked(self) -> None:
        coverage = build_structured_coverage_0_3(self.interface)
        self.assertEqual(8, coverage["opcode_body_count"])
        self.assertEqual(3, coverage["graph_body_count"])
        self.assertEqual(24, coverage["seeded_body_count"])
        self.assertEqual(35, coverage["semantic_body_count"])
        self.assertEqual(61, coverage["execution_case_count"])
        self.assertEqual(
            coverage, validate_structured_coverage_0_3(coverage)
        )
        evaluation = build_structured_promotion_evaluation_0_3(
            coverage,
            [
                "freestanding-backend",
                "memory-model",
            ],
        )
        self.assertEqual("blocked", evaluation["decision"])
        self.assertEqual(
            [
                "coverage.seeded-bodies",
                "coverage.semantic-bodies",
                "project.open-blockers",
            ],
            evaluation["blockers"],
        )
        self.assertEqual(
            evaluation,
            validate_structured_promotion_evaluation_0_3(evaluation),
        )

    def test_structured_calls_require_closed_acyclic_module(self) -> None:
        bodies = self.call_bodies()
        linked = build_structured_linked_module_0_3(
            self.interface, bodies
        )
        self.assertEqual(
            linked, validate_structured_linked_module_0_3(linked)
        )
        with self.assertRaisesRegex(
            ValidationError, "requires a linked structured module"
        ):
            execute_structured_function_body_0_3(
                bodies["wrapper"],
                [
                    {"type_sha256": self.i32_type, "value": 20},
                    {"type_sha256": self.i32_type, "value": 22},
                ],
            )

    def test_structured_linker_rejects_indirect_cycle(self) -> None:
        bodies = self.call_bodies()
        helper = deepcopy(bodies["helper"])
        helper["blocks"][0]["operations"][0]["op"] = "call.pure"
        helper["blocks"][0]["operations"][0]["callee"] = "wrapper"
        bodies["helper"] = self.rehash(helper)
        with self.assertRaisesRegex(ValidationError, "acyclic"):
            build_structured_linked_module_0_3(self.interface, bodies)

    def test_structured_linked_executor_crosses_pure_call(self) -> None:
        linked = build_structured_linked_module_0_3(
            self.interface, self.call_bodies()
        )
        receipt = execute_structured_linked_module_0_3(
            linked,
            "wrapper",
            [
                {"type_sha256": self.i32_type, "value": 20},
                {"type_sha256": self.i32_type, "value": 22},
            ],
        )
        self.assertEqual(42, receipt["result"]["value"])
        self.assertEqual(
            [
                ("helper", "arith.add"),
                ("helper", "return"),
                ("wrapper", "call.pure"),
                ("wrapper", "return"),
            ],
            [
                (
                    item["function"],
                    item.get("op", item.get("terminator")),
                )
                for item in receipt["trace"]
            ],
        )
        self.assertIs(
            receipt,
            validate_structured_linked_execution_receipt_0_3(
                receipt, linked=linked
            ),
        )
        tampered = deepcopy(receipt)
        tampered["result"]["value"] = 41
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_structured_linked_execution_receipt_0_3(
                tampered, linked=linked
            )

    def test_structured_linked_requirements_include_suspended_frame(self) -> None:
        linked = build_structured_linked_module_0_3(
            self.interface, self.call_bodies()
        )
        requirements = build_structured_linked_execution_requirements_0_3(
            linked
        )
        self.assertIs(
            requirements,
            validate_structured_linked_execution_requirements_0_3(
                requirements
            ),
        )
        by_name = {
            requirement["name"]: requirement
            for requirement in requirements["entrypoints"]
        }
        self.assertEqual(
            {
                "name": "wrapper",
                "call_depth": 2,
                "max_operations": 2,
                "max_trace_entries": 4,
                "argument_bytes": 8,
                "peak_live_value_bytes": 20,
            },
            by_name["wrapper"],
        )
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "linked.json"
                path.write_text(json.dumps(linked), encoding="utf-8")
                rust = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "derive-structured-linked-requirements-0.3",
                            str(path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
            self.assertEqual(requirements, rust)

    def test_exact_structured_linked_limits_are_enforced(self) -> None:
        linked = build_structured_linked_module_0_3(
            self.interface, self.call_bodies()
        )
        arguments = [
            {"type_sha256": self.i32_type, "value": 20},
            {"type_sha256": self.i32_type, "value": 22},
        ]
        exact = build_structured_linked_execution_limits_0_3(
            2, 2, 4, 8, 20
        )
        python = execute_structured_linked_module_0_3(
            linked, "wrapper", arguments, exact
        )
        self.assertEqual(42, python["result"]["value"])
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                linked_path = root / "linked.json"
                arguments_path = root / "arguments.json"
                limits_path = root / "limits.json"
                linked_path.write_text(json.dumps(linked), encoding="utf-8")
                arguments_path.write_text(
                    json.dumps(arguments), encoding="utf-8"
                )
                limits_path.write_text(json.dumps(exact), encoding="utf-8")
                rust = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "execute-structured-linked-bounded-0.3",
                            str(linked_path),
                            "wrapper",
                            str(arguments_path),
                            str(limits_path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
            self.assertEqual(python, rust)
        cases = (
            ("call_depth_exceeded", (1, 2, 4, 8, 20)),
            ("operation_budget_exceeded", (2, 1, 4, 8, 20)),
            ("trace_budget_exceeded", (2, 2, 3, 8, 20)),
            ("argument_bytes_exceeded", (2, 2, 4, 7, 20)),
            ("live_value_bytes_exceeded", (2, 2, 4, 8, 19)),
        )
        for code, values in cases:
            limited = build_structured_linked_execution_limits_0_3(*values)
            with self.subTest(code=code), self.assertRaisesRegex(
                StructuredLinkedExecutionLimitError, code
            ):
                execute_structured_linked_module_0_3(
                    linked,
                    "wrapper",
                    arguments,
                    limited,
                )
            if RUST_BINARY.exists():
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    documents = {
                        "linked.json": linked,
                        "arguments.json": arguments,
                        "limits.json": limited,
                    }
                    for name, document in documents.items():
                        (root / name).write_text(
                            json.dumps(document), encoding="utf-8"
                        )
                    rust = subprocess.run(
                        [
                            str(RUST_BINARY),
                            "execute-structured-linked-bounded-0.3",
                            str(root / "linked.json"),
                            "wrapper",
                            str(root / "arguments.json"),
                            str(root / "limits.json"),
                        ],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                self.assertNotEqual(0, rust.returncode)
                self.assertIn(f"resource:{code}", rust.stderr)

    def test_python_and_rust_requirements_are_identical(self) -> None:
        body = self.operation_body()
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            body_path.write_text(json.dumps(body), encoding="utf-8")
            rust = json.loads(
                subprocess.run(
                    [
                        str(RUST_BINARY),
                        "derive-structured-requirements-0.3",
                        str(body_path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout
            )
        self.assertEqual(
            build_structured_execution_requirements_0_3(body), rust
        )

    def test_rejects_effectful_block_operation(self) -> None:
        body = deepcopy(self.body())
        body["blocks"][0]["operations"] = [
            {
                "id": "bad",
                "op": "const.bool",
                "inputs": [
                    {
                        "name": "literal",
                        "type_sha256": self.bool_type,
                        "literal": True,
                    }
                ],
                "outputs": [
                    {"name": "value", "type_sha256": self.bool_type}
                ],
                "effects": ["clock"],
            }
        ]
        with self.assertRaisesRegex(ValidationError, "effect-free"):
            validate_structured_function_body_0_3(self.rehash(body))


if __name__ == "__main__":
    unittest.main()
