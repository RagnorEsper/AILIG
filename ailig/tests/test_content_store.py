from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from ailig.content_store import ContentStore, StoreError
from ailig.g_parser import compile_g_bundle
from ailig.validator import canonical_bytes, canonical_hash


SOURCE = "ailig 0.1\nmodule tests.store\nprofile pure\nlet value:i32 = 42\nreturn value\n"
RUST_MANIFEST = Path(__file__).parents[1] / "validator-rs" / "Cargo.toml"


class ContentStoreTests(unittest.TestCase):
    def test_publish_generations_and_rollback_are_verified(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-") as directory:
            store = ContentStore(directory)
            first = compile_g_bundle(SOURCE, source_name="first.ailig")
            second = compile_g_bundle(SOURCE, source_name="second.ailig")
            first_id = store.publish(first)
            second_id = store.publish(second)

            self.assertNotEqual(first_id, second_id)
            self.assertEqual(second_id, store.current())
            self.assertEqual(first["module"], store.load(first_id)["module"])
            self.assertEqual(first_id, store.rollback(first_id))
            self.assertEqual(first_id, store.current())
            self.assertEqual(6, len(list((Path(directory) / "objects").glob("*.json"))))

    def test_invalid_publish_never_changes_current_generation(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-") as directory:
            store = ContentStore(directory)
            valid = compile_g_bundle(SOURCE, source_name="valid.ailig")
            identity = store.publish(valid)
            invalid = dict(valid, bundle_sha256="0" * 64)
            with self.assertRaises(StoreError):
                store.publish(invalid)
            self.assertEqual(identity, store.current())

    def test_object_corruption_is_detected_before_rollback(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-") as directory:
            store = ContentStore(directory)
            bundle = compile_g_bundle(SOURCE, source_name="corrupt.ailig")
            identity = store.publish(bundle)
            module_path = Path(directory) / "objects" / f"{bundle['manifest']['module_sha256']}.json"
            module_path.write_text(json.dumps({"corrupted": True}), encoding="utf-8")
            with self.assertRaisesRegex(StoreError, "identity mismatch"):
                store.rollback(identity)

    def test_generation_identity_cannot_escape_store(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-") as directory:
            store = ContentStore(directory)
            with self.assertRaisesRegex(StoreError, "invalid content identity"):
                store.rollback("../outside")

    def test_malformed_generation_is_a_controlled_store_error(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-") as directory:
            store = ContentStore(directory)
            bundle = compile_g_bundle(SOURCE, source_name="generation.ailig")
            identity = store.publish(bundle)
            generation_path = Path(directory) / "generations" / f"{identity}.json"
            generation_path.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(StoreError, "invalid generation record"):
                store.load(identity)

    @unittest.skipUnless(shutil.which("cargo"), "cargo is required for cross-language store test")
    def test_python_and_rust_share_the_same_store_bidirectionally(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-cross-") as directory:
            store = ContentStore(directory)
            python_bundle = compile_g_bundle(SOURCE, source_name="python.ailig")
            python_id = store.publish(python_bundle)

            rust_load = self._run_rust_store("store-load", directory, python_id)
            self.assertEqual(python_bundle, json.loads(rust_load.stdout))

            source_path = Path(directory) / "rust.ailig"
            source_path.write_text(SOURCE, encoding="utf-8")
            rust_publish = self._run_rust_store(
                "store-compile-publish", directory, str(source_path)
            )
            rust_id = json.loads(rust_publish.stdout)["bundle_sha256"]
            rust_bundle = store.load(rust_id)
            self.assertEqual(rust_id, store.current())
            self.assertEqual(str(source_path), rust_bundle["source_map"]["source"])

            rust_reload = self._run_rust_store("store-load", directory, rust_id)
            self.assertEqual(rust_bundle, json.loads(rust_reload.stdout))

    @unittest.skipUnless(shutil.which("cargo"), "cargo is required for cross-language lock test")
    def test_python_lock_serializes_rust_publication(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-lock-") as directory:
            store = ContentStore(directory)
            source_path = Path(directory) / "locked.ailig"
            source_path.write_text(SOURCE, encoding="utf-8")
            command = self._rust_store_command(
                "store-compile-publish", directory, str(source_path)
            )
            with store._publication_lock():
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(
                    "AILIG_STORE_PUBLISH_READY",
                    process.stderr.readline().strip(),
                )
                time.sleep(0.3)
                self.assertIsNone(process.poll(), "Rust publication bypassed Python lock")
            stdout, stderr = process.communicate(timeout=15)
            self.assertEqual(0, process.returncode, stderr)
            identity = json.loads(stdout)["bundle_sha256"]
            self.assertEqual(identity, store.current())

    def test_recovery_preserves_history_and_removes_only_audited_orphans(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-recover-") as directory:
            store = ContentStore(directory)
            first = compile_g_bundle(SOURCE, source_name="history-one.ailig")
            second = compile_g_bundle(SOURCE, source_name="history-two.ailig")
            first_id = store.publish(first)
            second_id = store.publish(second)
            orphan = {"schema": "test.orphan/0.1", "value": 7}
            orphan_id = canonical_hash(orphan)
            (store.objects / f"{orphan_id}.json").write_bytes(canonical_bytes(orphan))
            (store.objects / ".object.interrupted").write_text("partial", encoding="utf-8")
            (store.generations / ".generation.interrupted").write_text("partial", encoding="utf-8")

            plan = store.audit()
            self.assertEqual("ailig.store-recovery-plan/0.1", plan["schema"])
            unsigned_plan = {key: value for key, value in plan.items() if key != "plan_sha256"}
            self.assertEqual(canonical_hash(unsigned_plan), plan["plan_sha256"])
            self.assertEqual(sorted([first_id, second_id]), plan["generations_preserved"])
            self.assertEqual([orphan_id], plan["orphan_objects"])
            rust_plan = json.loads(self._run_rust_store("store-audit", directory).stdout)
            self.assertEqual(plan, rust_plan)
            report = store.recover()

            self.assertEqual(
                {
                    "generations_preserved": 2,
                    "temporary_files_removed": 2,
                    "orphan_objects_removed": 1,
                },
                report,
            )
            self.assertEqual(second_id, store.current())
            self.assertEqual(first_id, store.load(first_id)["bundle_sha256"])
            self.assertFalse((store.objects / f"{orphan_id}.json").exists())

    def test_publication_limits_fail_before_writing_objects(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-limits-") as directory:
            store = ContentStore(directory, max_object_bytes=1, max_transaction_bytes=3)
            bundle = compile_g_bundle(SOURCE, source_name="limited.ailig")
            with self.assertRaisesRegex(StoreError, "object exceeds"):
                store.publish(bundle)
            self.assertIsNone(store.current())
            self.assertEqual([], list(store.objects.glob("*.json")))

    def test_usage_receipt_is_persisted_hash_bound_and_measured(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-usage-") as directory:
            store = ContentStore(directory)
            store.publish(compile_g_bundle(SOURCE, source_name="usage-one.ailig"))
            current = store.publish(compile_g_bundle(SOURCE, source_name="usage-two.ailig"))

            receipt = store.account()

            self.assertEqual(2, receipt["generations"])
            self.assertEqual(6, receipt["objects"])
            self.assertGreater(receipt["object_bytes"], 0)
            self.assertGreater(receipt["generation_bytes"], 0)
            self.assertEqual(current, receipt["current_bundle"])
            self.assertEqual(receipt, store.usage())
            self.assertTrue(store.usage_is_fresh())
            unsigned = {key: value for key, value in receipt.items() if key != "usage_sha256"}
            self.assertEqual(canonical_hash(unsigned), receipt["usage_sha256"])
            rust_receipt = json.loads(self._run_rust_store("store-account", directory).stdout)
            self.assertEqual(receipt, rust_receipt)
            self.assertEqual(receipt, store.usage())
            store.publish(compile_g_bundle(SOURCE, source_name="usage-three.ailig"))
            self.assertFalse(store.usage_is_fresh())

            stored = store.refs / "usage.json"
            altered = dict(receipt, objects=7)
            stored.write_bytes(canonical_bytes(altered))
            with self.assertRaisesRegex(StoreError, "invalid usage receipt"):
                store.usage()

    def test_manual_usage_policy_requires_explicit_fresh_snapshot(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-policy-") as directory:
            store = ContentStore(directory)
            with self.assertRaisesRegex(StoreError, "snapshot is missing"):
                store.require_fresh_usage()
            store.publish(compile_g_bundle(SOURCE, source_name="policy-one.ailig"))
            receipt = store.account()
            self.assertEqual(receipt, store.require_fresh_usage())
            store.publish(compile_g_bundle(SOURCE, source_name="policy-two.ailig"))
            with self.assertRaisesRegex(StoreError, "snapshot is stale"):
                store.require_fresh_usage()
            refreshed = store.account()
            self.assertEqual(refreshed, store.require_fresh_usage())

    def test_quota_evaluation_is_hash_bound_and_non_destructive(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-quota-") as directory:
            store = ContentStore(directory)
            current = store.publish(compile_g_bundle(SOURCE, source_name="quota.ailig"))
            usage = store.account()
            allowed = store.evaluate_quota(max_generations=1, max_objects=3, max_bytes=10**9)
            denied = store.evaluate_quota(max_generations=0, max_objects=2, max_bytes=0)
            self.assertTrue(allowed["allowed"])
            self.assertEqual([], allowed["violations"])
            self.assertFalse(denied["allowed"])
            self.assertEqual(["generations", "objects", "bytes"], denied["violations"])
            unsigned = {key: value for key, value in denied.items() if key != "evaluation_sha256"}
            self.assertEqual(canonical_hash(unsigned), denied["evaluation_sha256"])
            rust_denied = json.loads(
                self._run_rust_store("store-evaluate-quota", directory, "0", "2", "0").stdout
            )
            self.assertEqual(denied, rust_denied)
            current_scope = store.evaluate_quota(
                max_generations=1, max_objects=3, max_bytes=10**9, scope="current"
            )
            rust_current = json.loads(
                self._run_rust_store(
                    "store-evaluate-quota", directory, "current", "1", "3", str(10**9)
                ).stdout
            )
            self.assertEqual(current_scope, rust_current)
            self.assertEqual(1, current_scope["observed"]["generations"])
            self.assertEqual(3, current_scope["observed"]["objects"])
            self.assertEqual(usage, store.usage())
            self.assertEqual(current, store.current())

    def test_namespaces_are_persistent_verified_and_make_usage_stale(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-namespace-") as directory:
            store = ContentStore(directory)
            identity = store.publish(compile_g_bundle(SOURCE, source_name="namespace.ailig"))
            store.account()
            self.assertTrue(store.usage_is_fresh())
            store.bind_namespace("games.pokemon", identity)
            self.assertEqual({"games.pokemon": identity}, store.namespaces())
            self.assertFalse(store.usage_is_fresh())
            rust_namespaces = json.loads(
                self._run_rust_store(
                    "store-bind-namespace", directory, "apps.default", identity
                ).stdout
            )
            self.assertEqual(
                {"apps.default": identity, "games.pokemon": identity}, rust_namespaces
            )
            self.assertEqual(rust_namespaces, store.namespaces())
            unsigned_policy = {
                "schema": "ailig.namespace-policy/0.1",
                "namespace": "games.pokemon",
                "owner": "user.local",
                "capabilities": ["namespace.read", "quota.evaluate"],
            }
            policy = {**unsigned_policy, "policy_sha256": canonical_hash(unsigned_policy)}
            self.assertEqual(policy["policy_sha256"], store.set_namespace_policy(policy))
            self.assertEqual({"games.pokemon": policy}, store.namespace_policies())
            policy_path = Path(directory) / "policy.json"
            policy_path.write_bytes(canonical_bytes(policy))
            rust_policies = json.loads(
                self._run_rust_store(
                    "store-set-namespace-policy", directory, str(policy_path)
                ).stdout
            )
            self.assertEqual(store.namespace_policies(), rust_policies)
            with self.assertRaisesRegex(StoreError, "invalid namespace"):
                store.bind_namespace("../windows", identity)

    def test_recovery_aborts_without_deletion_on_invalid_generation(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-recover-") as directory:
            store = ContentStore(directory)
            bundle = compile_g_bundle(SOURCE, source_name="valid-history.ailig")
            store.publish(bundle)
            temporary = store.objects / ".must-survive-abort"
            temporary.write_text("partial", encoding="utf-8")
            invalid_identity = "f" * 64
            (store.generations / f"{invalid_identity}.json").write_text("{}", encoding="utf-8")

            with self.assertRaises(StoreError):
                store.recover()

            self.assertTrue(temporary.exists())
            self.assertIsNotNone(store.current())

    @unittest.skipUnless(shutil.which("cargo"), "cargo is required for cross-language recovery test")
    def test_rust_recovery_preserves_python_history(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ailig-store-cross-recover-") as directory:
            store = ContentStore(directory)
            first = compile_g_bundle(SOURCE, source_name="python-history-one.ailig")
            second = compile_g_bundle(SOURCE, source_name="python-history-two.ailig")
            first_id = store.publish(first)
            second_id = store.publish(second)
            orphan = {"schema": "test.cross-orphan/0.1", "value": 9}
            orphan_id = canonical_hash(orphan)
            (store.objects / f"{orphan_id}.json").write_bytes(canonical_bytes(orphan))

            completed = self._run_rust_store("store-recover", directory)

            self.assertEqual(
                {
                    "generations_preserved": 2,
                    "temporary_files_removed": 0,
                    "orphan_objects_removed": 1,
                },
                json.loads(completed.stdout),
            )
            self.assertEqual(second_id, store.current())
            self.assertEqual(first_id, store.load(first_id)["bundle_sha256"])
            self.assertFalse((store.objects / f"{orphan_id}.json").exists())

    def _run_rust_store(self, command: str, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            self._rust_store_command(command, *arguments),
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    @staticmethod
    def _rust_store_command(command: str, *arguments: str) -> list[str]:
        return [
            "cargo",
            "run",
            "--quiet",
            "--manifest-path",
            str(RUST_MANIFEST),
            "--",
            command,
            *arguments,
        ]
