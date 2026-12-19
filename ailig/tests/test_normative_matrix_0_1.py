from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from ailig.conformance_shard import (
    EVIDENCE_SCHEMA,
    build_inventory,
    FIXED_WIDTH_LIVE_RUST_TEST_SHARDS,
    discover_test_ids,
    discover_test_modules,
    inventory_sha256,
    selected_test_ids,
    shard_for_test_id,
    verify_evidence,
)

from ailig.normative_matrix_0_1 import (
    ALLOWED_CLASSIFICATIONS,
    DEFAULT_CLASSIFICATION,
    EVIDENCE_PATH,
    ROOT,
    _classification_for_spec,
    _file_hash,
    build_normative_matrix,
    validate_normative_matrix,
)
from ailig.validator import ValidationError


SCHEMA_PATH = ROOT / "schemas" / "normative-matrix-0.1.schema.json"


class NormativeMatrixTests(unittest.TestCase):
    def test_crlf_authority_cannot_publish_a_nonportable_byte_hash(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authority.md"
            path.write_bytes(b"# Authority\n\nStatus: experimental.\n")
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), _file_hash(path))
            path.write_bytes(b"# Authority\r\n\r\nStatus: experimental.\r\n")
            with self.assertRaisesRegex(ValidationError, "require LF bytes"):
                _file_hash(path)

    def matrix(self) -> dict:
        return build_normative_matrix()

    def test_build_is_deterministic_and_checked_evidence_matches(self) -> None:
        first = self.matrix()
        second = self.matrix()
        observed = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(first, second)
        self.assertEqual(first, observed)
        self.assertEqual(first, validate_normative_matrix(observed))

    def test_operation_count_matches_the_current_registry(self) -> None:
        registry_path = ROOT / "spec" / "OPERATION_REGISTRY_0_3.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        summary = self.matrix()["operation_registry"]
        self.assertEqual(len(registry["operations"]), summary["operation_count"])

    def test_public_schema_accepts_the_live_matrix(self) -> None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(self.matrix())

    def test_inventory_covers_every_spec_registry_and_schema(self) -> None:
        matrix = self.matrix()
        expected_specs = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "spec").glob("*.md")
        }
        expected_registries = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "spec").glob("*.json")
        }
        expected_schemas = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "schemas").glob("*.json")
        }
        self.assertEqual(
            expected_specs,
            {item["path"] for item in matrix["specifications"]},
        )
        self.assertEqual(
            expected_registries,
            {item["path"] for item in matrix["registries"]},
        )
        self.assertEqual(
            expected_schemas,
            {item["path"] for item in matrix["schemas"]},
        )

    def test_authority_hashes_match_the_exact_live_bytes(self) -> None:
        matrix = self.matrix()
        for section in ("specifications", "registries", "schemas"):
            for item in matrix[section]:
                path = ROOT / item["path"]
                observed = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(observed, item["sha256"], item["path"])

    def test_classification_is_total_and_fail_closed(self) -> None:
        matrix = self.matrix()
        artifacts = [*matrix["specifications"], *matrix["registries"]]
        classifications = [item["classification"] for item in artifacts]
        self.assertTrue(set(classifications) <= set(ALLOWED_CLASSIFICATIONS))
        self.assertEqual(len(artifacts), sum(matrix["summary"]["classification_counts"].values()))
        classification, rationale, replacement = _classification_for_spec(
            Path("UNREVIEWED_PROPOSAL_0_9.md"),
            "",
        )
        self.assertEqual(DEFAULT_CLASSIFICATION, classification)
        self.assertIn("fail-closed", rationale)
        self.assertIsNone(replacement)

    def test_operation_registry_supersession_is_explicit(self) -> None:
        registries = {item["path"]: item for item in self.matrix()["registries"]}
        old = registries["spec/OPERATION_REGISTRY_0_1.json"]
        current = registries["spec/OPERATION_REGISTRY_0_3.json"]
        self.assertEqual("superseded", old["classification"])
        self.assertEqual("spec/OPERATION_REGISTRY_0_3.json", old["replacement"])
        self.assertEqual("normative", current["classification"])
        self.assertIsNone(current["replacement"])

    def test_four_profile_freeze_is_promoted_by_machine_readable_evidence(self) -> None:
        matrix = self.matrix()
        gaps = {(item["area"], item["subject"]) for item in matrix["semantic_gaps"]}
        self.assertNotIn(("profiles", "four-profile-freeze"), gaps)

        specifications = {item["path"]: item for item in matrix["specifications"]}
        registries = {item["path"]: item for item in matrix["registries"]}
        schemas = {item["path"]: item for item in matrix["schemas"]}

        self.assertEqual(
            "normative",
            specifications["spec/PROFILE_COMPATIBILITY_FREEZE_0_3.md"]["classification"],
        )
        self.assertEqual(
            "ailig.profile-compatibility-matrix/0.3",
            registries["spec/PROFILE_COMPATIBILITY_MATRIX_0_3.json"]["identity"],
        )
        self.assertIn(
            "schemas/profile-compatibility-matrix-0.3.schema.json",
            schemas,
        )

        freeze = json.loads(
            (ROOT / "spec" / "PROFILE_COMPATIBILITY_MATRIX_0_3.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual("frozen", freeze["status"])
        self.assertEqual(141, len(freeze["shared_core"]["operations"]))
        self.assertEqual([], freeze["shared_core"]["effects"])
        self.assertEqual(
            ["pure", "hosted", "systems", "freestanding"],
            [item["id"] for item in freeze["profiles"]],
        )

    def test_bounded_bytes_string_authority_is_reconciled_in_registry_0_3(self) -> None:
        matrix = self.matrix()
        gaps = {
            (item["area"], item["subject"]): item
            for item in matrix["semantic_gaps"]
        }
        self.assertNotIn(("types", "bounded-bytes-and-string-registry"), gaps)
        self.assertEqual(
            "ailig.language-type-registry/0.3",
            matrix["type_registry"]["identity"],
        )
        constructors = set(matrix["type_registry"]["constructors"])
        primitives = set(matrix["type_registry"]["primitive_types"])
        self.assertTrue({"bytes", "string"} <= constructors)
        self.assertFalse({"bytes", "string"} & primitives)
        registries = {item["path"]: item for item in matrix["registries"]}
        legacy = registries["spec/LANGUAGE_TYPE_REGISTRY_0_2.json"]
        self.assertEqual("superseded", legacy["classification"])
        self.assertEqual("spec/LANGUAGE_TYPE_REGISTRY_0_3.json", legacy["replacement"])

    def test_result_source_semantics_are_no_longer_open_gaps(self) -> None:
        matrix = self.matrix()
        gaps = {(item["area"], item["subject"]) for item in matrix["semantic_gaps"]}
        self.assertNotIn(("errors", "language-result-propagation"), gaps)
        self.assertNotIn(("types", "result"), gaps)
        checklist = (ROOT / "spec" / "AILIG_DEVELOPER_PREVIEW_GATES.md").read_text(encoding="utf-8")
        self.assertIn("- [x] Explicit `Result` propagation without mandatory unwinding.", checklist)
        result_spec = (ROOT / "spec" / "RESULT_SEMANTICS_0_3.md").read_text(encoding="utf-8")
        self.assertIn("lossless AILIG-G projection", result_spec)
        self.assertIn("result_language_0_3.json", result_spec)

    def test_algebraic_values_are_no_longer_an_open_gap(self) -> None:
        matrix = self.matrix()
        gaps = {(item["area"], item["subject"]) for item in matrix["semantic_gaps"]}
        self.assertNotIn(("types", "tuple-variant-option"), gaps)
        semantics = (ROOT / "spec" / "ALGEBRAIC_VALUE_SEMANTICS_0_3.md").read_text(encoding="utf-8")
        self.assertIn("tuple", semantics)
        self.assertIn("variant", semantics)
        self.assertIn("option", semantics)

    def test_hosted_abi_requires_scoped_contract_and_platform_evidence(self):
        matrix = self.matrix()
        specs = {item["path"]: item for item in matrix["specifications"]}
        self.assertEqual("normative", specs["spec/HOSTED_CAPABILITY_ABI_0_5.md"]["classification"])
        self.assertNotIn("hosted-capability-abi", {g["subject"] for g in matrix["semantic_gaps"]})
        record = json.loads((ROOT.parent / "docs/AILIG_M7_ACCEPTANCE.json").read_text(encoding="utf-8"))
        self.assertEqual(set(record["imports"]), {"clock", "read", "create", "network", "process"})
        self.assertRegex(record["implementation_sha"], r"^[0-9a-f]{40}$")
        self.assertEqual(set(record["rust_jobs"]), {"ubuntu-24.04", "windows-2022"})
        for run in record["workflows"] + list(record["rust_jobs"].values()):
            self.assertEqual(run["conclusion"], "success")
            self.assertIn(str(run["id"]), run["url"])
        for file, names in record["witnesses"].items():
            source = (ROOT.parent / file).read_text(encoding="utf-8")
            for name in names:
                self.assertIn(name + "(", source)

    def test_reproducible_float_gap_has_normative_contract_and_full_profile_corpus(self) -> None:
        matrix = self.matrix()
        self.assertNotIn("floating-point", {gap["subject"] for gap in matrix["semantic_gaps"]})
        specs = {item["path"]: item for item in matrix["specifications"]}
        for name in ("FLOATING_POINT_REPRODUCIBLE_0_4.md", "FLOATING_POINT_CONVERSIONS_0_4.md"):
            self.assertEqual("normative", specs["spec/" + name]["classification"])
        from ailig.float_bounded_0_4 import OPERATIONS
        registry = json.loads((ROOT / "spec/OPERATION_REGISTRY_0_3.json").read_text(encoding="utf-8"))
        self.assertEqual(82, len(OPERATIONS))
        self.assertEqual(OPERATIONS | {"const.f32", "const.f64"}, set(registry["admission_sets"]["soft_float_structured_0_4"]))
        self.assertIn("tests/test_float_profile_conformance_0_4.py", matrix["coverage"]["python_tests"])

    def test_char_is_promoted_after_cross_runtime_scalar_evidence(self) -> None:
        matrix = self.matrix()
        gaps = {(item["area"], item["subject"]) for item in matrix["semantic_gaps"]}
        self.assertNotIn(("types", "char"), gaps)
        specifications = {item["path"]: item for item in matrix["specifications"]}
        self.assertEqual(
            "normative",
            specifications["spec/CHAR_SEMANTICS_0_3.md"]["classification"],
        )
        self.assertIn("char", matrix["type_registry"]["primitive_types"])

    def test_fixed_width_integers_are_promoted_after_exact_head_evidence(self) -> None:
        matrix = self.matrix()
        gaps = {(item["area"], item["subject"]) for item in matrix["semantic_gaps"]}
        self.assertNotIn(("types", "narrow-and-wide-integers"), gaps)
        specifications = {item["path"]: item for item in matrix["specifications"]}
        self.assertEqual(
            "normative",
            specifications["spec/FIXED_WIDTH_INTEGER_SEMANTICS_0_3.md"]["classification"],
        )

    def test_array_and_record_values_are_no_longer_an_open_gap(self) -> None:
        matrix = self.matrix()
        gaps = {(item["area"], item["subject"]) for item in matrix["semantic_gaps"]}
        self.assertNotIn(("types", "array-and-record"), gaps)
        semantics = (ROOT / "spec" / "ALGEBRAIC_VALUE_SEMANTICS_0_3.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Canonical array values", semantics)
        self.assertIn("Canonical record values", semantics)

    def test_heavy_fixed_width_live_rust_tests_use_distinct_shards(self) -> None:
        shard_count = 16
        self.assertEqual(10, len(FIXED_WIDTH_LIVE_RUST_TEST_SHARDS))
        observed = {
            shard_for_test_id(test_id, shard_count)
            for test_id in FIXED_WIDTH_LIVE_RUST_TEST_SHARDS
        }
        self.assertEqual(10, len(observed))
        self.assertEqual(set(range(10)), observed)

    def test_conformance_sharding_is_total_disjoint_and_deterministic(self) -> None:
        shard_count = 16
        test_ids = discover_test_ids()
        self.assertTrue(test_ids)
        self.assertEqual(test_ids, discover_test_ids())
        self.assertEqual(
            inventory_sha256(test_ids),
            inventory_sha256(discover_test_ids()),
        )

        observed: list[str] = []
        for index in range(shard_count):
            selected = selected_test_ids(index, shard_count)
            self.assertTrue(selected)
            for test_id in selected:
                self.assertEqual(index, shard_for_test_id(test_id, shard_count))
            observed.extend(selected)

        self.assertEqual(len(observed), len(set(observed)))
        self.assertEqual(test_ids, tuple(sorted(observed)))

    def test_conformance_shard_gate_requires_complete_successful_evidence(self) -> None:
        shard_count = 16
        platform = "test-platform"
        test_ids = discover_test_ids()
        inventory_hash = inventory_sha256(test_ids)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory_path = root / "inventory.json"
            inventory_path.write_text(
                json.dumps(build_inventory(platform)),
                encoding="utf-8",
            )
            for index in range(shard_count):
                selected = selected_test_ids(index, shard_count)
                modules = sorted({test_id.rsplit(".", 2)[0] for test_id in selected})
                evidence = {
                    "schema": EVIDENCE_SCHEMA,
                    "platform": platform,
                    "shard_index": index,
                    "shard_count": shard_count,
                    "inventory_sha256": inventory_hash,
                    "module_count": len(modules),
                    "test_count": len(selected),
                    "modules": modules,
                    "test_ids": list(selected),
                    "tests_run": len(selected),
                    "failures": 0,
                    "errors": 0,
                    "skipped": 0,
                    "skipped_tests": [],
                    "successful": True,
                    "completed": True,
                }
                (root / f"shard-{index}.json").write_text(
                    json.dumps(evidence),
                    encoding="utf-8",
                )

            gate_path = root / "gate.json"
            self.assertEqual(
                0,
                verify_evidence(root, shard_count, platform, inventory_path, gate_path),
            )
            gate = json.loads(gate_path.read_text(encoding="utf-8"))
            self.assertTrue(gate["successful"])
            self.assertEqual(len(discover_test_modules()), gate["module_count"])
            self.assertEqual(len(test_ids), gate["test_count"])
            self.assertEqual(inventory_hash, gate["inventory_sha256"])

            (root / "shard-0.json").unlink()
            gate_path.unlink()
            with self.assertRaises(RuntimeError):
                verify_evidence(root, shard_count, platform, inventory_path, gate_path)

            selected = selected_test_ids(0, shard_count)
            modules = sorted({test_id.rsplit(".", 2)[0] for test_id in selected})
            bad_evidence = {
                "schema": EVIDENCE_SCHEMA,
                "platform": platform,
                "shard_index": 0,
                "shard_count": shard_count,
                "inventory_sha256": inventory_hash,
                "module_count": len(modules),
                "test_count": len(selected),
                "modules": modules,
                "test_ids": list(selected),
                "tests_run": len(selected),
                "failures": 0,
                "errors": 0,
                "skipped": 1,
                "skipped_tests": [
                    {
                        "test": "required parity test",
                        "reason": "AILIG binary is not built",
                    }
                ],
                "successful": True,
                "completed": True,
            }
            (root / "shard-0.json").write_text(
                json.dumps(bad_evidence),
                encoding="utf-8",
            )
            gate_path.unlink(missing_ok=True)
            with self.assertRaises(RuntimeError):
                verify_evidence(root, shard_count, platform, inventory_path, gate_path)

    def test_tampered_or_stale_matrix_is_rejected(self) -> None:
        tampered = copy.deepcopy(self.matrix())
        tampered["summary"]["promotion_state"] = "ready"
        with self.assertRaises(ValidationError):
            validate_normative_matrix(tampered)


if __name__ == "__main__":
    unittest.main()
