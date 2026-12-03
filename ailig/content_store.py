"""Transactional content-addressed prototype for verified AILIG compilation bundles."""

from __future__ import annotations

import json
import os
import tempfile
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from ailig.validator import (
    ValidationError,
    canonical_bytes,
    canonical_hash,
    validate_compilation_bundle,
    validate_store_recovery_plan,
    validate_store_usage,
    validate_store_quota_evaluation,
    validate_namespace_policy,
)


class StoreError(ValueError):
    pass


class ContentStore:
    NAMESPACE_RE = re.compile(r"^[a-z][a-z0-9._-]{0,95}$")
    def __init__(
        self,
        root: str | Path,
        *,
        max_object_bytes: int = 16 * 1024 * 1024,
        max_transaction_bytes: int = 32 * 1024 * 1024,
    ):
        if max_object_bytes <= 0 or max_transaction_bytes <= 0:
            raise StoreError("store limits must be positive")
        self.root = Path(root)
        self.max_object_bytes = max_object_bytes
        self.max_transaction_bytes = max_transaction_bytes
        self.objects = self.root / "objects"
        self.generations = self.root / "generations"
        self.refs = self.root / "refs"
        for directory in (self.objects, self.generations, self.refs):
            directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_identity(identity: str) -> str:
        if len(identity) != 64 or any(character not in "0123456789abcdef" for character in identity):
            raise StoreError("invalid content identity")
        return identity

    @staticmethod
    def _atomic_write(path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        temporary_path = Path(temporary)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, path)
            if os.name != "nt":
                directory = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
        finally:
            temporary_path.unlink(missing_ok=True)

    def _store_object(self, value: Any) -> str:
        identity = canonical_hash(value)
        path = self.objects / f"{identity}.json"
        data = canonical_bytes(value)
        if path.exists():
            if path.read_bytes() != data:
                raise StoreError(f"object collision or corruption: {identity}")
        else:
            self._atomic_write(path, data)
        return identity

    def _read_object(self, identity: str) -> Any:
        self._validate_identity(identity)
        path = self.objects / f"{identity}.json"
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise StoreError(f"cannot read object {identity}: {error}") from error
        if canonical_hash(value) != identity:
            raise StoreError(f"object identity mismatch: {identity}")
        return value

    def publish(self, bundle: dict[str, Any]) -> str:
        with self._publication_lock():
            return self._publish_locked(bundle)

    def _publish_locked(self, bundle: dict[str, Any]) -> str:
        try:
            validate_compilation_bundle(bundle)
        except ValidationError as error:
            raise StoreError(f"invalid bundle: {error}") from error
        object_sizes = [
            len(canonical_bytes(bundle[field]))
            for field in ("module", "source_map", "manifest")
        ]
        if any(size > self.max_object_bytes for size in object_sizes):
            raise StoreError("object exceeds store byte limit")
        if sum(object_sizes) > self.max_transaction_bytes:
            raise StoreError("publication exceeds transaction byte limit")
        module_hash = self._store_object(bundle["module"])
        source_map_hash = self._store_object(bundle["source_map"])
        manifest_hash = self._store_object(bundle["manifest"])
        bundle_hash = bundle["bundle_sha256"]
        if manifest_hash != bundle_hash:
            raise StoreError("bundle hash differs from manifest identity")
        generation = {
            "schema": "ailig.generation/0.1",
            "bundle_sha256": bundle_hash,
            "module_sha256": module_hash,
            "source_map_sha256": source_map_hash,
        }
        self._atomic_write(
            self.generations / f"{bundle_hash}.json", canonical_bytes(generation)
        )
        self._atomic_write(self.refs / "current", f"{bundle_hash}\n".encode("ascii"))
        return bundle_hash

    def load(self, bundle_hash: str) -> dict[str, Any]:
        self._validate_identity(bundle_hash)
        generation_path = self.generations / f"{bundle_hash}.json"
        try:
            generation = json.loads(generation_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise StoreError(f"cannot read generation {bundle_hash}: {error}") from error
        if not isinstance(generation, dict):
            raise StoreError("invalid generation record")
        if generation != {
            "schema": "ailig.generation/0.1",
            "bundle_sha256": bundle_hash,
            "module_sha256": generation.get("module_sha256"),
            "source_map_sha256": generation.get("source_map_sha256"),
        }:
            raise StoreError("invalid generation record")
        module = self._read_object(generation["module_sha256"])
        source_map = self._read_object(generation["source_map_sha256"])
        manifest = self._read_object(bundle_hash)
        bundle = {
            "schema": "ailig.compilation-bundle/0.1",
            "module": module,
            "source_map": source_map,
            "manifest": manifest,
            "bundle_sha256": bundle_hash,
        }
        try:
            validate_compilation_bundle(bundle)
        except ValidationError as error:
            raise StoreError(f"generation verification failed: {error}") from error
        return bundle

    def current(self) -> str | None:
        path = self.refs / "current"
        if not path.exists():
            return None
        identity = path.read_text(encoding="ascii").strip()
        self._validate_identity(identity)
        self.load(identity)
        return identity

    def rollback(self, bundle_hash: str) -> str:
        with self._publication_lock():
            self.load(bundle_hash)
            self._atomic_write(self.refs / "current", f"{bundle_hash}\n".encode("ascii"))
        return bundle_hash

    def bind_namespace(self, name: str, bundle_hash: str) -> str:
        if not self.NAMESPACE_RE.fullmatch(name):
            raise StoreError("invalid namespace")
        with self._publication_lock():
            self.load(bundle_hash)
            namespaces = self._read_namespaces()
            namespaces[name] = bundle_hash
            namespaces = dict(sorted(namespaces.items()))
            self._atomic_write(self.refs / "namespaces.json", canonical_bytes(namespaces))
            return bundle_hash

    def namespaces(self) -> dict[str, str]:
        return self._read_namespaces()

    def _read_namespaces(self) -> dict[str, str]:
        path = self.refs / "namespaces.json"
        if not path.exists():
            return {}
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise StoreError(f"cannot read namespaces: {error}") from error
        if not isinstance(value, dict) or list(value) != sorted(value):
            raise StoreError("invalid namespace registry")
        for name, identity in value.items():
            if not self.NAMESPACE_RE.fullmatch(name):
                raise StoreError("invalid namespace registry")
            self.load(self._validate_identity(identity))
        return value

    def set_namespace_policy(self, policy: dict[str, Any]) -> str:
        try:
            validated = validate_namespace_policy(policy)
        except ValidationError as error:
            raise StoreError(f"invalid namespace policy: {error}") from error
        namespace = validated["namespace"]
        with self._publication_lock():
            if namespace not in self._read_namespaces():
                raise StoreError("namespace policy target does not exist")
            policies = self._read_namespace_policies()
            policies[namespace] = validated
            policies = dict(sorted(policies.items()))
            self._atomic_write(self.refs / "namespace-policies.json", canonical_bytes(policies))
            return validated["policy_sha256"]

    def namespace_policies(self) -> dict[str, Any]:
        return self._read_namespace_policies()

    def _read_namespace_policies(self) -> dict[str, Any]:
        path = self.refs / "namespace-policies.json"
        if not path.exists():
            return {}
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise StoreError(f"cannot read namespace policies: {error}") from error
        if not isinstance(value, dict) or list(value) != sorted(value):
            raise StoreError("invalid namespace policy registry")
        namespaces = self._read_namespaces()
        for namespace, policy in value.items():
            if namespace not in namespaces or validate_namespace_policy(policy)["namespace"] != namespace:
                raise StoreError("invalid namespace policy registry")
        return value

    def audit(self) -> dict[str, Any]:
        with self._publication_lock():
            return self._audit_locked()

    def _audit_locked(self) -> dict[str, Any]:
        referenced: set[str] = set()
        generations = []
        for path in sorted(self.generations.iterdir()):
            if not path.is_file() or path.name.startswith(".") or path.suffix != ".json":
                continue
            identity = path.stem
            self._validate_identity(identity)
            bundle = self.load(identity)
            generations.append(identity)
            referenced.update(
                {
                    identity,
                    bundle["manifest"]["module_sha256"],
                    bundle["manifest"]["source_map_sha256"],
                }
            )

        temporary_files = sorted(
            path.relative_to(self.root).as_posix()
            for directory in (self.objects, self.generations, self.refs)
            for path in directory.iterdir()
            if path.is_file() and path.name.startswith(".")
        )
        orphan_objects = []
        for path in sorted(self.objects.iterdir()):
            if not path.is_file() or path.name.startswith(".") or path.suffix != ".json":
                continue
            identity = path.stem
            self._validate_identity(identity)
            if identity not in referenced:
                self._read_object(identity)
                orphan_objects.append(identity)
        plan = {
            "schema": "ailig.store-recovery-plan/0.1",
            "generations_preserved": generations,
            "temporary_files": temporary_files,
            "orphan_objects": orphan_objects,
        }
        receipt = {**plan, "plan_sha256": canonical_hash(plan)}
        validate_store_recovery_plan(receipt)
        return receipt

    def recover(self) -> dict[str, int]:
        """Execute exactly one fully audited recovery plan under the writer lock."""
        with self._publication_lock():
            plan = self._audit_locked()
            for relative in plan["temporary_files"]:
                (self.root / relative).unlink()
            for identity in plan["orphan_objects"]:
                (self.objects / f"{identity}.json").unlink()
            return {
                "generations_preserved": len(plan["generations_preserved"]),
                "temporary_files_removed": len(plan["temporary_files"]),
                "orphan_objects_removed": len(plan["orphan_objects"]),
            }

    def account(self) -> dict[str, Any]:
        """Audit and persist a canonical usage receipt without enforcing quota."""
        with self._publication_lock():
            unsigned = self._measure_usage_locked()
            receipt = {**unsigned, "usage_sha256": canonical_hash(unsigned)}
            validate_store_usage(receipt)
            self._atomic_write(self.refs / "usage.json", canonical_bytes(receipt))
            return receipt

    def _measure_usage_locked(self) -> dict[str, Any]:
        self._audit_locked()
        object_files = sorted(self.objects.glob("*.json"))
        generation_files = sorted(self.generations.glob("*.json"))
        current_bundle = self.current()
        inventory = {
            "schema": "ailig.store-inventory/0.1",
            "objects": [{"sha256": path.stem, "bytes": path.stat().st_size} for path in object_files],
            "generations": [
                {"sha256": path.stem, "bytes": path.stat().st_size} for path in generation_files
            ],
            "current_bundle": current_bundle,
            "namespaces": self._read_namespaces(),
            "namespace_policies": self._read_namespace_policies(),
        }
        return {
            "schema": "ailig.store-usage/0.1",
            "generations": len(generation_files),
            "objects": len(object_files),
            "object_bytes": sum(item["bytes"] for item in inventory["objects"]),
            "generation_bytes": sum(item["bytes"] for item in inventory["generations"]),
            "current_bundle": current_bundle,
            "state_sha256": canonical_hash(inventory),
        }

    def usage(self) -> dict[str, Any] | None:
        path = self.refs / "usage.json"
        if not path.exists():
            return None
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise StoreError(f"cannot read usage receipt: {error}") from error
        try:
            return validate_store_usage(receipt)
        except ValidationError as error:
            raise StoreError(f"invalid usage receipt: {error}") from error

    def usage_is_fresh(self) -> bool:
        with self._publication_lock():
            persisted = self.usage()
            if persisted is None:
                return False
            current = self._measure_usage_locked()
            expected = {**current, "usage_sha256": canonical_hash(current)}
            return persisted == expected

    def require_fresh_usage(self) -> dict[str, Any]:
        """Return the persisted receipt only when it exactly matches current state."""
        with self._publication_lock():
            persisted = self.usage()
            if persisted is None:
                raise StoreError("usage snapshot is missing; run account()")
            current = self._measure_usage_locked()
            expected = {**current, "usage_sha256": canonical_hash(current)}
            if persisted != expected:
                raise StoreError("usage snapshot is stale; run account()")
            return persisted

    def evaluate_quota(
        self, *, max_generations: int, max_objects: int, max_bytes: int, scope: str = "store"
    ) -> dict[str, Any]:
        limits = {
            "max_generations": max_generations,
            "max_objects": max_objects,
            "max_bytes": max_bytes,
        }
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in limits.values()):
            raise StoreError("quota limits must be non-negative integers")
        if scope not in {"store", "current"}:
            raise StoreError("unsupported quota scope")
        usage = self.require_fresh_usage()
        if scope == "store":
            observed = {
                "generations": usage["generations"],
                "objects": usage["objects"],
                "bytes": usage["object_bytes"] + usage["generation_bytes"],
            }
        else:
            current = usage["current_bundle"]
            if current is None:
                observed = {"generations": 0, "objects": 0, "bytes": 0}
            else:
                bundle = self.load(current)
                identities = [
                    current,
                    bundle["manifest"]["module_sha256"],
                    bundle["manifest"]["source_map_sha256"],
                ]
                observed = {
                    "generations": 1,
                    "objects": len(set(identities)),
                    "bytes": (self.generations / f"{current}.json").stat().st_size
                    + sum((self.objects / f"{identity}.json").stat().st_size for identity in set(identities)),
                }
        violations = []
        if observed["generations"] > max_generations:
            violations.append("generations")
        if observed["objects"] > max_objects:
            violations.append("objects")
        if observed["bytes"] > max_bytes:
            violations.append("bytes")
        unsigned = {
            "schema": "ailig.store-quota-evaluation/0.1",
            "scope": scope,
            "limits": limits,
            "observed": observed,
            "usage_sha256": usage["usage_sha256"],
            "allowed": not violations,
            "violations": violations,
        }
        receipt = {**unsigned, "evaluation_sha256": canonical_hash(unsigned)}
        validate_store_quota_evaluation(receipt)
        return receipt

    @contextmanager
    def _publication_lock(self) -> Iterator[None]:
        path = self.root / ".publish.lock"
        with path.open("a+b") as stream:
            if os.name == "nt":
                import msvcrt

                stream.seek(0, os.SEEK_END)
                if stream.tell() == 0:
                    stream.write(b"\0")
                    stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    yield
                finally:
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
