"""Operator-configured resolution of logical effect roots to host paths."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Mapping

from ailig.validator import canonical_hash, validate_effect_context


class ContextResolutionError(ValueError):
    """Raised when an effect context cannot be resolved safely."""


class RootResolver:
    def __init__(self, roots: Mapping[str, str | Path]):
        configured = {name: Path(path) for name, path in roots.items()}
        if any(not path.is_absolute() for path in configured.values()):
            raise ContextResolutionError("all configured roots must be absolute")
        self._roots = {name: path.resolve() for name, path in configured.items()}
        self._configuration_sha256: str | None = None

    @property
    def configuration_sha256(self) -> str:
        if self._configuration_sha256 is None:
            raise ContextResolutionError(
                "resolver was not loaded from persistent configuration"
            )
        return self._configuration_sha256

    def resolve(self, context: dict) -> tuple[Path, Path]:
        validate_effect_context(context)
        try:
            authorization = self._roots[context["authorization_root"]]
            store = self._roots[context["store_root"]]
        except KeyError as error:
            raise ContextResolutionError("effect root identity is not allowlisted") from error
        if authorization == store:
            raise ContextResolutionError(
                "logical roots resolve to the same physical path"
            )
        return store, authorization

    @classmethod
    def load(cls, path: str | Path, context: dict) -> "RootResolver":
        """Load a bounded, non-symlinked operator configuration bound to context."""
        validate_effect_context(context)
        config_path = Path(path)
        try:
            metadata = config_path.lstat()
            if config_path.is_symlink() or not config_path.is_file():
                raise ContextResolutionError("operator configuration must be a regular file")
            if metadata.st_size > 64 * 1024:
                raise ContextResolutionError("operator configuration is too large")
            if os.name != "nt" and metadata.st_mode & 0o022:
                raise ContextResolutionError("operator configuration is writable by others")
            value = json.loads(config_path.read_text(encoding="utf-8"))
        except ContextResolutionError:
            raise
        except (OSError, json.JSONDecodeError) as error:
            raise ContextResolutionError("operator configuration is unavailable") from error
        if not isinstance(value, dict) or set(value) != {
            "schema", "context_sha256", "roots", "config_sha256"
        }:
            raise ContextResolutionError("invalid operator configuration shape")
        if value["schema"] != "ailig.operator-roots/0.1":
            raise ContextResolutionError("unsupported operator configuration schema")
        if value["context_sha256"] != context["context_sha256"]:
            raise ContextResolutionError("operator configuration context mismatch")
        roots = value["roots"]
        if not isinstance(roots, dict) or not roots or any(
            not isinstance(name, str) or not isinstance(root, str)
            for name, root in roots.items()
        ):
            raise ContextResolutionError("invalid operator root mapping")
        unsigned = {key: item for key, item in value.items() if key != "config_sha256"}
        if value["config_sha256"] != canonical_hash(unsigned):
            raise ContextResolutionError("operator configuration identity mismatch")
        resolver = cls(roots)
        resolver.resolve(context)
        resolver._configuration_sha256 = value["config_sha256"]
        return resolver
