from __future__ import annotations

import unittest

from ailig.normative_matrix_0_1 import ROOT, build_normative_matrix


CANDIDATE_SHA = "df6b9d26e73dabc78ceaba89ef6950ff8fbaeacc"
REQUIRED_RUN_IDS = (
    "33260480893",  # conformance
    "33260480891",  # reproducible Rust build
    "33260480897",  # structural canonical round-trip
    "33260480905",  # structural differential fuzz
    "33260480913",  # CIR 10k differential fuzz
)


class FixedWidthPromotion03Tests(unittest.TestCase):
    def test_exact_head_evidence_promotes_fixed_width_integer_semantics(self) -> None:
        matrix = build_normative_matrix()
        gaps = {(item["area"], item["subject"]) for item in matrix["semantic_gaps"]}
        self.assertNotIn(("types", "narrow-and-wide-integers"), gaps)

        specifications = {item["path"]: item for item in matrix["specifications"]}
        fixed_width = specifications["spec/FIXED_WIDTH_INTEGER_SEMANTICS_0_3.md"]
        self.assertEqual("normative", fixed_width["classification"])

        semantics = (ROOT / "spec" / "FIXED_WIDTH_INTEGER_SEMANTICS_0_3.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(CANDIDATE_SHA, semantics)
        for run_id in REQUIRED_RUN_IDS:
            self.assertIn(run_id, semantics)


if __name__ == "__main__":
    unittest.main()
