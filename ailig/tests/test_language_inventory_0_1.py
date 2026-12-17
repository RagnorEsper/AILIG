from __future__ import annotations

from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ailig import language_inventory_0_1 as inventory
from ailig.validator import ValidationError


class LanguageInventoryTests(unittest.TestCase):
    def catalog(self):
        return json.loads(inventory.CATALOG.read_text(encoding="utf-8"))

    def test_live_inventory_and_human_reference_are_reproducible(self):
        first = inventory.build_language_inventory()
        observed = json.loads(inventory.EVIDENCE.read_text(encoding="utf-8"))
        self.assertEqual(first, observed)
        self.assertEqual(first, inventory.validate_language_inventory(observed))
        self.assertEqual(inventory.render_reference(first), inventory.REFERENCE.read_text(encoding="utf-8"))
        self.assertFalse(first["policy"]["promotes_semantics"])
        self.assertTrue(first["policy"]["native_codegen_available"])
        self.assertIn("backend nativo experimental emite ELF64", inventory.render_reference(first))
        first["policy"]["native_codegen_available"] = False
        self.assertIn("não registra um backend nativo", inventory.render_reference(first))

    def test_every_declared_operation_and_type_has_an_explicit_owner(self):
        live = inventory.build_language_inventory()
        registry = json.loads((inventory.REPO / "ailig/spec/OPERATION_REGISTRY_0_3.json").read_text(encoding="utf-8"))
        types = json.loads((inventory.REPO / "ailig/spec/LANGUAGE_TYPE_REGISTRY_0_3.json").read_text(encoding="utf-8"))
        ids = {f["id"] for f in live["features"]}
        self.assertEqual(set(registry["operations"]), {o["id"] for o in live["operations"]})
        self.assertEqual({t["id"] for k in ("primitive_types", "constructors") for t in types[k]}, {t["id"] for t in live["types"]})
        self.assertTrue(all(row["feature"] in ids for row in live["operations"] + live["types"]))
        self.assertEqual(141, sum(o["frozen"] for o in live["operations"]))

    def test_absence_and_bootstrap_are_not_misreported_as_native_execution(self):
        live = inventory.build_language_inventory()
        features = {f["id"]: f for f in live["features"]}
        for name in ("native-codegen", "systems-hardware", "freestanding"):
            self.assertEqual("partial", features[name]["status"])
            self.assertEqual("experimental", features[name]["native_backend"])
            self.assertTrue(features[name]["evidence"]["tests"])
        for name in ("network-abi", "flow-process"):
            self.assertEqual("partial", features[name]["status"])
            self.assertEqual("absent", features[name]["native_backend"])
            self.assertEqual("experimental", features[name]["promotion"])
        self.assertEqual("partial", features["process-bootstrap"]["status"])
        self.assertFalse(live["policy"]["registry_admission_proves_execution"])
        self.assertFalse(live["policy"]["test_files_are_run_evidence"])

    def test_changed_or_unknown_state_is_rejected(self):
        for field, value in (("status", "ready"), ("native_backend", "implemented"), ("extra", True)):
            with self.subTest(field=field):
                catalog = self.catalog()
                catalog["features"][0][field] = value
                with self.assertRaises(ValidationError):
                    inventory.validate_catalog(catalog)

    def test_missing_execution_witness_and_duplicate_identity_are_rejected(self):
        catalog = self.catalog()
        executable = next(f for f in catalog["features"] if f["status"] == "executable-subset")
        executable["tests"] = []
        with self.assertRaisesRegex(ValidationError, "execution claim"):
            inventory.validate_catalog(catalog)
        catalog = self.catalog()
        native = next(f for f in catalog["features"] if f["native_backend"] == "experimental")
        native["tests"] = []
        with self.assertRaisesRegex(ValidationError, "native backend requires"):
            inventory.validate_catalog(catalog)
        catalog = self.catalog()
        catalog["features"].append(deepcopy(catalog["features"][0]))
        with self.assertRaisesRegex(ValidationError, "duplicate"):
            inventory.validate_catalog(catalog)

    def test_missing_owner_cannot_silently_drop_registry_coverage(self):
        catalog = self.catalog()
        catalog["features"] = [f for f in catalog["features"] if f["id"] != "unsafe-descriptors"]
        with self.assertRaisesRegex(ValidationError, "owner"):
            inventory.build_language_inventory(catalog)

    def test_unknown_operations_and_types_require_review(self):
        with self.assertRaisesRegex(ValidationError, "unreviewed operation"):
            inventory._operation_owner("new.privileged", {k: [] for k in ("recursive_graph_0_4", "indirect_call_0_4", "systems_integer_0_4", "char_semantics_0_3", "soft_float_structured_0_4", "memory_temporal_0_3", "memory_unsafe_0_3")}, set())
        with self.assertRaisesRegex(ValidationError, "unreviewed type"):
            inventory._type_owner("new-type", set())

    def test_escaping_and_missing_witnesses_are_rejected(self):
        for path in ("../SECURITY.md", "C:/Windows/win.ini", "ailig/../SECURITY.md", "ailig/no-such-witness.py"):
            with self.subTest(path=path), self.assertRaises(ValidationError):
                inventory._file(path)

    def test_hash_tampering_and_false_promotion_do_not_validate(self):
        live = inventory.build_language_inventory()
        live["policy"]["native_codegen_available"] = False
        with self.assertRaisesRegex(ValidationError, "stale or tampered"):
            inventory.validate_language_inventory(live)
        catalog = self.catalog()
        missing = next(f for f in catalog["features"] if f["id"] == "network-abi")
        missing["status"] = "missing"
        missing["promotion"] = "shared-core"
        with self.assertRaises(ValidationError):
            inventory.validate_catalog(catalog)


    def test_source_hashes_are_portable_across_working_tree_newlines(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "source.rs"
            with patch.object(inventory, "REPO", root):
                path.write_bytes(b"fn example() {}\n")
                lf = inventory._file("source.rs")
                path.write_bytes(b"fn example() {}\r\n")
                self.assertEqual(lf, inventory._file("source.rs"))
                self.assertEqual("utf8-lf", lf["hash_mode"])

    def test_malformed_catalog_shapes_fail_with_structured_validation(self):
        for field, value in (("status", []), ("source_profiles", [[]]), ("milestone", None)):
            catalog = self.catalog()
            catalog["features"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValidationError):
                inventory.validate_catalog(catalog)
        catalog = self.catalog()
        catalog["review_baseline"] = []
        with self.assertRaises(ValidationError):
            inventory.validate_catalog(catalog)

    def test_check_refuses_stale_reference_without_repairing_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence = root / "inventory.json"
            reference = root / "reference.md"
            evidence.write_bytes(inventory.EVIDENCE.read_bytes())
            reference.write_bytes(b"unreviewed status change\n")
            with patch.object(inventory, "EVIDENCE", evidence), patch.object(inventory, "REFERENCE", reference):
                diagnostic = StringIO()
                with redirect_stdout(diagnostic):
                    self.assertEqual(1, inventory.main(["--check"]))
                self.assertIn("stale", diagnostic.getvalue())
            self.assertEqual(b"unreviewed status change\n", reference.read_bytes())


if __name__ == "__main__":
    unittest.main()
