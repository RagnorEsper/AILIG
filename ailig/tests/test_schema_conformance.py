from __future__ import annotations

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from ailig.structured_opcode_corpus_0_3 import (
    build_structured_opcode_corpus_0_3,
)
from ailig.tests import test_memory_model_0_3 as memory_tests
from ailig.tests import test_memory_program_0_3 as memory_program_tests
from ailig.tests import test_memory_access_plan_0_3 as memory_access_tests
from ailig.tests import test_structured_memory_binding_0_3 as memory_binding_tests
from ailig.tests import test_memory_value_program_0_3 as memory_value_tests
from ailig.memory_value_program_0_3 import execute_memory_value_program_0_3
from ailig.tests import test_structured_memory_execution_0_3 as composite_tests
from ailig.tests import test_structured_memory_schedule_0_4 as schedule_tests
from ailig.structured_memory_schedule_0_4 import execute_structured_memory_schedule_0_4
from ailig.tests import test_structured_memory_unified_0_4 as unified_tests
from ailig.structured_memory_unified_0_4 import execute_structured_memory_unified_plan_0_4
from ailig.tests import test_structured_memory_ssa_0_4 as ssa_tests
from ailig.structured_memory_ssa_0_4 import execute_structured_memory_ssa_plan_0_4
from ailig.tests import test_structured_memory_join_0_4 as join_tests
from ailig.structured_memory_join_0_4 import prove_structured_memory_joins_0_4
from ailig.tests import test_structured_counted_loop_0_4 as loop_tests
from ailig.structured_counted_loop_0_4 import execute_structured_counted_loop_plan_0_4
from ailig.tests import test_structured_conditional_loop_0_4 as conditional_loop_tests
from ailig.structured_conditional_loop_0_4 import execute_structured_conditional_loop_plan_0_4
from ailig.tests import test_structured_memory_loop_invariant_0_4 as loop_invariant_tests
from ailig.structured_memory_loop_invariant_0_4 import prove_structured_memory_loop_invariant_0_4
from ailig.tests import test_structured_memory_conditional_loop_0_4 as memory_loop_tests
from ailig.structured_memory_conditional_loop_0_4 import execute_structured_memory_conditional_loop_plan_0_4
from ailig.tests import test_memory_stateful_program_0_4 as stateful_memory_tests
from ailig.memory_stateful_program_0_4 import execute_memory_stateful_program_0_4
from ailig.structured_memory_execution_0_3 import (
    execute_structured_memory_plan_0_3,
)
from ailig.tests import test_structured_control_flow_0_3 as structured_tests
from ailig.memory_program_0_3 import (
    build_memory_program_0_3,
    execute_memory_program_0_3,
)


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"


def load_schema(name: str) -> dict:
    return json.loads(
        (SCHEMAS / name).read_text(encoding="utf-8")
    )


class SchemaConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        structured_tests.StructuredControlFlow03Tests.setUpClass()
        cls.structured = structured_tests.StructuredControlFlow03Tests(
            "test_typed_branch_is_content_addressed"
        )

    def test_every_structured_opcode_body_satisfies_public_schema(self) -> None:
        validator = Draft202012Validator(
            load_schema("structured-function-body-0.3.schema.json")
        )
        corpus = build_structured_opcode_corpus_0_3(
            self.structured.interface
        )
        for case in corpus:
            with self.subTest(case=case["name"]):
                validator.validate(case["body"])

    def test_structured_linked_module_satisfies_composed_schema(self) -> None:
        body_schema = load_schema(
            "structured-function-body-0.3.schema.json"
        )
        linked_schema = load_schema(
            "structured-linked-module-0.3.schema.json"
        )
        registry = Registry().with_resource(
            body_schema["$id"],
            Resource.from_contents(body_schema),
        )
        validator = Draft202012Validator(
            linked_schema, registry=registry
        )
        from ailig.structured_linked_module_0_3 import (
            build_structured_linked_module_0_3,
        )

        linked = build_structured_linked_module_0_3(
            self.structured.interface,
            self.structured.call_bodies(),
        )
        validator.validate(linked)

    def test_memory_contract_satisfies_public_schema(self) -> None:
        validator = Draft202012Validator(
            load_schema("memory-model-0.3.schema.json")
        )
        validator.validate(memory_tests.MemoryModel03Tests().safe())

    def test_temporal_memory_artifacts_satisfy_public_schemas(self) -> None:
        memory_schema = load_schema("memory-model-0.3.schema.json")
        program_schema = load_schema("memory-program-0.3.schema.json")
        registry = Registry().with_resource(
            memory_schema["$id"],
            Resource.from_contents(memory_schema),
        )
        program = build_memory_program_0_3(
            memory_program_tests.memory(),
            memory_program_tests.operations(),
        )
        Draft202012Validator(
            program_schema, registry=registry
        ).validate(program)
        receipt = execute_memory_program_0_3(program)
        Draft202012Validator(
            load_schema("memory-execution-receipt-0.3.schema.json")
        ).validate(receipt)

    def test_typed_memory_access_plan_satisfies_composed_schema(self) -> None:
        names = [
            "memory-model-0.3.schema.json",
            "memory-program-0.3.schema.json",
            "language-type-descriptor-0.2.schema.json",
            "typed-module-interface-0.2.schema.json",
        ]
        registry = Registry()
        for name in names:
            schema = load_schema(name)
            registry = registry.with_resource(
                schema["$id"], Resource.from_contents(schema)
            )
        Draft202012Validator(
            load_schema("memory-access-plan-0.3.schema.json"),
            registry=registry,
        ).validate(memory_access_tests.plan())

    def test_structured_memory_binding_satisfies_composed_schema(self) -> None:
        names = [
            "memory-model-0.3.schema.json",
            "memory-program-0.3.schema.json",
            "language-type-descriptor-0.2.schema.json",
            "typed-module-interface-0.2.schema.json",
            "memory-access-plan-0.3.schema.json",
            "structured-function-body-0.3.schema.json",
            "structured-linked-module-0.3.schema.json",
        ]
        registry = Registry()
        for name in names:
            schema = load_schema(name)
            registry = registry.with_resource(
                schema["$id"], Resource.from_contents(schema)
            )
        Draft202012Validator(
            load_schema("structured-memory-binding-0.3.schema.json"),
            registry=registry,
        ).validate(memory_binding_tests.fixture())

    def test_memory_value_program_and_receipt_satisfy_public_schemas(self) -> None:
        names = [
            "memory-model-0.3.schema.json",
            "memory-program-0.3.schema.json",
            "language-type-descriptor-0.2.schema.json",
            "typed-module-interface-0.2.schema.json",
            "memory-access-plan-0.3.schema.json",
        ]
        registry = Registry()
        for name in names:
            schema = load_schema(name)
            registry = registry.with_resource(
                schema["$id"], Resource.from_contents(schema)
            )
        for value in [
            memory_value_tests.fixture(),
            memory_value_tests.record_fixture(),
            memory_value_tests.nested_array_fixture(),
        ]:
            Draft202012Validator(
                load_schema("memory-value-program-0.3.schema.json"),
                registry=registry,
            ).validate(value)
            Draft202012Validator(
                load_schema(
                    "memory-value-execution-receipt-0.3.schema.json"
                )
            ).validate(execute_memory_value_program_0_3(value))

    def test_composite_structured_memory_execution_satisfies_schemas(self) -> None:
        names = [
            "memory-model-0.3.schema.json",
            "memory-program-0.3.schema.json",
            "language-type-descriptor-0.2.schema.json",
            "typed-module-interface-0.2.schema.json",
            "memory-access-plan-0.3.schema.json",
            "memory-value-program-0.3.schema.json",
            "structured-function-body-0.3.schema.json",
            "structured-linked-module-0.3.schema.json",
            "structured-memory-binding-0.3.schema.json",
        ]
        registry = Registry()
        for name in names:
            schema = load_schema(name)
            registry = registry.with_resource(
                schema["$id"], Resource.from_contents(schema)
            )
        value = composite_tests.fixture()
        Draft202012Validator(
            load_schema("structured-memory-execution-plan-0.3.schema.json"),
            registry=registry,
        ).validate(value)
        Draft202012Validator(
            load_schema(
                "structured-memory-execution-receipt-0.3.schema.json"
            )
        ).validate(execute_structured_memory_plan_0_3(value))

    def test_path_sensitive_memory_schedule_satisfies_composed_schemas(self) -> None:
        registry = Registry()
        for path in SCHEMAS.glob("*.schema.json"):
            schema = json.loads(path.read_text(encoding="utf-8"))
            registry = registry.with_resource(
                schema["$id"], Resource.from_contents(schema)
            )
        schedule, arguments, limits = schedule_tests.fixture()
        Draft202012Validator(
            load_schema("structured-memory-schedule-0.4.schema.json"),
            registry=registry,
        ).validate(schedule)
        Draft202012Validator(
            load_schema("structured-memory-schedule-receipt-0.4.schema.json"),
            registry=registry,
        ).validate(
            execute_structured_memory_schedule_0_4(
                schedule, "main", arguments, limits
            )
        )

    def test_unified_path_selected_physical_memory_satisfies_schemas(self) -> None:
        registry = Registry()
        for path in SCHEMAS.glob("*.schema.json"):
            schema = json.loads(path.read_text(encoding="utf-8"))
            registry = registry.with_resource(
                schema["$id"], Resource.from_contents(schema)
            )
        value = unified_tests.fixture()
        Draft202012Validator(
            load_schema("structured-memory-unified-plan-0.4.schema.json"),
            registry=registry,
        ).validate(value)
        Draft202012Validator(
            load_schema("structured-memory-unified-receipt-0.4.schema.json"),
            registry=registry,
        ).validate(execute_structured_memory_unified_plan_0_4(value))

    def test_fixed_point_ssa_memory_execution_satisfies_schemas(self) -> None:
        registry = Registry()
        for path in SCHEMAS.glob("*.schema.json"):
            schema = json.loads(path.read_text(encoding="utf-8"))
            registry = registry.with_resource(
                schema["$id"], Resource.from_contents(schema)
            )
        value = ssa_tests.fixture()
        Draft202012Validator(
            load_schema("structured-memory-ssa-plan-0.4.schema.json"),
            registry=registry,
        ).validate(value)
        Draft202012Validator(
            load_schema("structured-memory-ssa-receipt-0.4.schema.json"),
            registry=registry,
        ).validate(execute_structured_memory_ssa_plan_0_4(value))

    def test_static_temporal_join_proof_satisfies_schema(self) -> None:
        value = prove_structured_memory_joins_0_4(join_tests.fixture())
        Draft202012Validator(
            load_schema("structured-memory-join-proof-0.4.schema.json")
        ).validate(value)

    def test_counted_loop_plan_and_receipt_satisfy_schemas(self) -> None:
        registry = Registry()
        for path in SCHEMAS.glob("*.schema.json"):
            schema = json.loads(path.read_text(encoding="utf-8"))
            registry = registry.with_resource(schema["$id"], Resource.from_contents(schema))
        value = loop_tests.fixture()
        Draft202012Validator(load_schema("structured-counted-loop-plan-0.4.schema.json"), registry=registry).validate(value)
        Draft202012Validator(load_schema("structured-counted-loop-receipt-0.4.schema.json"), registry=registry).validate(execute_structured_counted_loop_plan_0_4(value))

    def test_conditional_loop_plan_and_outcome_satisfy_schemas(self) -> None:
        registry = Registry()
        for path in SCHEMAS.glob("*.schema.json"):
            schema = json.loads(path.read_text(encoding="utf-8")); registry = registry.with_resource(schema["$id"], Resource.from_contents(schema))
        value = conditional_loop_tests.fixture()
        Draft202012Validator(load_schema("structured-conditional-loop-plan-0.4.schema.json"), registry=registry).validate(value)
        Draft202012Validator(load_schema("structured-conditional-loop-outcome-0.4.schema.json"), registry=registry).validate(execute_structured_conditional_loop_plan_0_4(value))

    def test_memory_loop_invariant_plan_and_proof_satisfy_schemas(self) -> None:
        registry = Registry()
        for path in SCHEMAS.glob("*.schema.json"):
            schema=json.loads(path.read_text(encoding="utf-8"));registry=registry.with_resource(schema["$id"],Resource.from_contents(schema))
        value=loop_invariant_tests.fixture();Draft202012Validator(load_schema("structured-memory-loop-invariant-plan-0.4.schema.json"),registry=registry).validate(value);Draft202012Validator(load_schema("structured-memory-loop-invariant-proof-0.4.schema.json"),registry=registry).validate(prove_structured_memory_loop_invariant_0_4(value))

    def test_memory_conditional_loop_plan_and_outcome_satisfy_schemas(self) -> None:
        registry = Registry()
        for path in SCHEMAS.glob("*.schema.json"):
            schema=json.loads(path.read_text(encoding="utf-8"));registry=registry.with_resource(schema["$id"],Resource.from_contents(schema))
        value=memory_loop_tests.fixture();Draft202012Validator(load_schema("structured-memory-conditional-loop-plan-0.4.schema.json"),registry=registry).validate(value);Draft202012Validator(load_schema("structured-memory-conditional-loop-outcome-0.4.schema.json"),registry=registry).validate(execute_structured_memory_conditional_loop_plan_0_4(value))

    def test_stateful_memory_program_and_receipt_satisfy_schemas(self) -> None:
        registry=Registry()
        for path in SCHEMAS.glob("*.schema.json"):
            schema=json.loads(path.read_text(encoding="utf-8"));registry=registry.with_resource(schema["$id"],Resource.from_contents(schema))
        value=stateful_memory_tests.fixture();Draft202012Validator(load_schema("memory-stateful-program-0.4.schema.json"),registry=registry).validate(value);Draft202012Validator(load_schema("memory-stateful-execution-receipt-0.4.schema.json"),registry=registry).validate(execute_memory_stateful_program_0_4(value))


if __name__ == "__main__":
    unittest.main()
