"""Immutable bootstrap session for host effects."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from ailig.effect_context import ContextResolutionError, RootResolver
from ailig.read_effect import read_namespace_with_context
from ailig.validator import canonical_hash, validate_effect_context


class EffectSession:
    """Context and operator roots fixed for the lifetime of one runtime session."""

    __slots__ = ("_context", "_resolver")

    def __init__(self, context: dict[str, Any], resolver: RootResolver):
        self._context = copy.deepcopy(validate_effect_context(context))
        resolver.resolve(self._context)
        self._resolver = resolver

    @classmethod
    def bootstrap(
        cls, context_path: str | Path, operator_config_path: str | Path
    ) -> "EffectSession":
        path = Path(context_path)
        try:
            metadata = path.lstat()
            if path.is_symlink() or not path.is_file():
                raise ContextResolutionError("effect context must be a regular file")
            if metadata.st_size > 64 * 1024:
                raise ContextResolutionError("effect context is too large")
            context = json.loads(path.read_text(encoding="utf-8"))
        except ContextResolutionError:
            raise
        except (OSError, json.JSONDecodeError) as error:
            raise ContextResolutionError("effect context is unavailable") from error
        validate_effect_context(context)
        return cls(context, RootResolver.load(operator_config_path, context))

    @property
    def context(self) -> dict[str, Any]:
        return copy.deepcopy(self._context)

    @property
    def root_paths(self) -> tuple[Path, Path]:
        return self._resolver.resolve(self._context)

    @property
    def opening_receipt(self) -> dict[str, Any]:
        unsigned = {
            "schema": "ailig.effect-session-receipt/0.1",
            "context_sha256": self._context["context_sha256"],
            "operator_config_sha256": self._resolver.configuration_sha256,
            "authorization_root": self._context["authorization_root"],
            "store_root": self._context["store_root"],
        }
        return {**unsigned, "receipt_sha256": canonical_hash(unsigned)}

    def read_namespace(self, consumption: dict[str, Any]) -> dict[str, Any]:
        return read_namespace_with_context(self._context, self._resolver, consumption)
