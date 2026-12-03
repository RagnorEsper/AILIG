from __future__ import annotations

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

from ailig.pure_freeze_conformance_0_3 import (
    EVIDENCE_PATH,
    VECTORS_PATH,
    evaluate_pure_freeze_conformance_0_3,
    load_and_validate_pure_freeze_vectors_0_3,
)
from ailig.validator import ValidationError, canonical_hash


def _write(value: dict) -> Path:
    handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False)
    with handle:
        json.dump(value, handle, ensure_ascii=False)
    return Path(handle.name)


def _rehash(value: dict) -> None:
    payload = deepcopy(value)
    payload.pop("vectors_sha256", None)
    value["vectors_sha256"] = canonical_hash(payload)


class PureFreezeConformance03Tests(unittest.TestCase):
    def test_public_schemas_are_well_formed(self) -> None:
        root = VECTORS_PATH.parents[1] / "schemas"
        for name in (
            "pure-freeze-conformance-vectors-0.3.schema.json",
            "pure-freeze-conformance-evaluation-0.3.schema.json",
        ):
            Draft202012Validator.check_schema(
                json.loads((root / name).read_text(encoding="utf-8"))
            )

    def test_vectors_are_closed_and_evaluate_ready(self) -> None:
        vectors = load_and_validate_pure_freeze_vectors_0_3()
        self.assertEqual(5, len(vectors["cases"]))
        evidence = evaluate_pure_freeze_conformance_0_3()
        self.assertEqual("ready", evidence["decision"])
        self.assertEqual([], evidence["blockers"])
        self.assertTrue(all(item["passed"] for item in evidence["results"]))

    def test_checked_in_evidence_is_reproducible(self) -> None:
        self.assertEqual(
            evaluate_pure_freeze_conformance_0_3(),
            json.loads(EVIDENCE_PATH.read_text(encoding="utf-8")),
        )

    def test_not_frozen_type_cannot_enter_coverage(self) -> None:
        vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        vectors["cases"][0]["covers"].append("primitive:i32")
        _rehash(vectors)
        path = _write(vectors)
        self.addCleanup(path.unlink, missing_ok=True)
        with self.assertRaisesRegex(ValidationError, "coverage must equal"):
            load_and_validate_pure_freeze_vectors_0_3(path)

    def test_exclusions_must_exactly_match_registry(self) -> None:
        vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        vectors["exclusions"]["primitive_types"].remove("unit")
        _rehash(vectors)
        path = _write(vectors)
        self.addCleanup(path.unlink, missing_ok=True)
        with self.assertRaisesRegex(ValidationError, "exactly mirror"):
            load_and_validate_pure_freeze_vectors_0_3(path)

    def test_tampered_vector_hash_fails_closed(self) -> None:
        vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        vectors["cases"][0]["arguments"] = [False]
        path = _write(vectors)
        self.addCleanup(path.unlink, missing_ok=True)
        with self.assertRaisesRegex(ValidationError, "canonical hash mismatch"):
            load_and_validate_pure_freeze_vectors_0_3(path)


if __name__ == "__main__":
    unittest.main()
