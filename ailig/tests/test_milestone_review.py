"""Regressions found during the M0–M9 review."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig import g_epoch_0_4 as epoch, hosted_clock_0_4 as clock, hosted_file_0_4 as files
from ailig.bounded_executor_0_3 import validate_bounded_execution_receipt_0_3
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.g_bounded_source_map_0_3 import validate_g_bounded_source_map_0_3
from ailig.g_bounded_transaction_0_3 import (
    run_g_bounded_transaction_0_3, validate_g_bounded_transaction_0_3,
)
from ailig.profile_compatibility_matrix_0_3 import (
    build_profile_compatibility_matrix_0_3, validate_profile_compatibility_matrix_0_3,
)
from ailig.structured_project_0_3 import (
    build_structured_project_0_3, run_structured_project_tests_0_3,
)
from ailig.structured_runtime_artifact_0_3 import (
    build_structured_runtime_artifact_0_3, validate_structured_runtime_artifact_0_3,
)
from ailig.tests import test_structured_project_0_3 as projects
from ailig.tests.test_g_bounded_parser_0_3 import CONCAT
from ailig.tests.test_g_epoch_0_4 import SOURCE as EPOCH_SOURCE
from ailig.tests.test_g_structured_parser_0_3 import SOURCE

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def rehash(value, key):
    value.pop(key)
    value[key] = canonical_hash(value)


class ReviewTests(unittest.TestCase):
    def test_profile_flags_are_boolean_and_builds_do_not_share_mutable_lists(self):
        matrix = build_profile_compatibility_matrix_0_3()
        original = canonical_bytes(matrix)
        matrix["profiles"][0]["ambient_authority"] = 0
        with self.assertRaises(ValueError):
            validate_profile_compatibility_matrix_0_3(matrix)
        for key in ("primitive_types", "constructors", "operation_admission_sets"):
            matrix["shared_core"][key].append("unexpected")
        matrix["profiles"][0]["deferred_subjects"].append("unexpected")
        self.assertEqual(original, canonical_bytes(build_profile_compatibility_matrix_0_3()))

    def test_bounded_receipts_maps_and_transactions_reject_number_coercion(self):
        tx = run_g_bounded_transaction_0_3(CONCAT, "main.ailig", "main", ["a", "b"], 32)
        compilation = tx["compilation"]
        source_map = compilation["source_map"]
        source_map["read_only"] = 1
        with self.assertRaises(ValueError):
            validate_g_bounded_source_map_0_3(source_map, CONCAT)
        with self.assertRaises(ValueError):
            validate_g_bounded_transaction_0_3(tx, CONCAT)
        receipt = tx["execution"]["receipt"]
        receipt["usage"]["peak_live_capacity_bytes"] = 32.0
        with self.assertRaises(ValueError):
            validate_bounded_execution_receipt_0_3(receipt, compilation["bodies"]["main"])

    def test_epoch_map_requires_boolean_flag(self):
        source_map = epoch.source_map(EPOCH_SOURCE, "demo.ailig")
        source_map["read_only"] = 1
        with self.assertRaises(ValueError):
            epoch.validate_source_map(source_map, EPOCH_SOURCE)

    def native(self, *args):
        return subprocess.run([str(projects.AILIG_BINARY), *args], capture_output=True, timeout=30)

    def test_hosted_replay_requires_boolean_flag(self):
        for kind, api, command in (("clock", clock, "hosted-clock"), ("file", files, "hosted-files")):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                path = EXAMPLES / f"hosted_{kind}_artifact_0_4.json"
                artifact = json.loads(path.read_bytes())
                example = EXAMPLES / f"hosted_{kind}_replay_0_4.json"
                receipt = json.loads(example.read_bytes())
                api.validate_receipt(artifact, receipt)
                receipt["read_only"] = 0
                with self.assertRaises(ValueError):
                    api.validate_receipt(artifact, receipt)
                if projects.AILIG_BINARY.exists():
                    valid = self.native(command, "replay", path, example)
                    self.assertEqual(valid.returncode, 0, valid.stderr)
                    bad = Path(tmp) / "bad.json"
                    bad.write_bytes(canonical_bytes(receipt))
                    self.assertNotEqual(self.native(command, "replay", path, bad).returncode, 0)

    def test_integer_one_does_not_pass_a_boolean_expectation(self):
        manifest = projects.StructuredProject03Tests().fixture()
        test = manifest["tests"][0]
        test["arguments"][1]["value"] = 1
        test["expected"]["value"] = True
        rehash(manifest, "manifest_sha256")
        build = build_structured_project_0_3(manifest, SOURCE)
        report = run_structured_project_tests_0_3(build, manifest)
        self.assertIs(report["results"][0]["passed"], False)
        self.assertIs(report["passed"], False)
        if projects.AILIG_BINARY.exists():
            with tempfile.TemporaryDirectory() as tmp:
                bp, mp = Path(tmp) / "build.json", Path(tmp) / "manifest.json"
                bp.write_bytes(canonical_bytes(build))
                mp.write_bytes(canonical_bytes(manifest))
                result = self.native("test-structured-project-0.3", bp, mp)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(canonical_bytes(report), canonical_bytes(json.loads(result.stdout)))

    def test_rehashed_runtime_map_still_requires_valid_metadata_and_spans(self):
        manifest = projects.StructuredProject03Tests().fixture()
        original = build_structured_runtime_artifact_0_3(build_structured_project_0_3(manifest, SOURCE))
        args = json.dumps(manifest["tests"][1]["arguments"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "runtime.json"
            if projects.AILIG_BINARY.exists():
                path.write_bytes(canonical_bytes(original))
                result = self.native("exec", path, args)
                self.assertEqual(result.returncode, 0, result.stderr)
            for key, value in (("line", None), ("line", True), ("line", 2**64),
                               ("column", 0), ("end_column", 1), ("extra", 1),
                               ("function", []), ("read_only", 1), ("read_only", False),
                               ("source_name", "bad\\path"), ("source_name", "á" * 2049)):
                with self.subTest(key=key, value=str(value)[:20]):
                    artifact = deepcopy(original)
                    source_map = artifact["source_map"]
                    entry = source_map["entries"][0]
                    if key == "source_name":
                        source_map[key] = artifact[key] = value
                    elif key == "read_only":
                        source_map[key] = value
                    elif value is None:
                        del entry[key]
                    else:
                        entry[key] = value
                    rehash(source_map, "source_map_sha256")
                    rehash(artifact, "artifact_sha256")
                    with self.assertRaises(ValueError):
                        validate_structured_runtime_artifact_0_3(artifact)
                    if projects.AILIG_BINARY.exists():
                        path.write_bytes(canonical_bytes(artifact))
                        self.assertNotEqual(self.native("exec", path, args).returncode, 0)
