from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from ailig.effect_context import ContextResolutionError, RootResolver
from ailig.validator import canonical_hash, load_json

CONTEXT = (
    Path(__file__).resolve().parents[1]
    / "corpus"
    / "positive"
    / "basic.effect-context.json"
)


class EffectContextTests(unittest.TestCase):
    def test_resolves_only_allowlisted_distinct_roots(self):
        with tempfile.TemporaryDirectory(prefix="ailig-roots-") as base:
            resolver = RootResolver(
                {
                    "auth.main": Path(base) / "auth",
                    "store.main": Path(base) / "store",
                }
            )
            store, authorization = resolver.resolve(load_json(CONTEXT))
            self.assertNotEqual(store, authorization)

    def test_rejects_unknown_or_same_physical_root(self):
        context = load_json(CONTEXT)
        with tempfile.TemporaryDirectory(prefix="ailig-roots-") as base:
            with self.assertRaisesRegex(ContextResolutionError, "allowlisted"):
                RootResolver({"auth.main": Path(base) / "auth"}).resolve(context)
            with self.assertRaisesRegex(ContextResolutionError, "same physical"):
                RootResolver(
                    {"auth.main": base, "store.main": Path(base) / "."}
                ).resolve(context)

    def test_rejects_relative_operator_configuration(self):
        with self.assertRaisesRegex(ContextResolutionError, "absolute"):
            RootResolver({"auth.main": "relative/auth"})

    def test_loads_hash_bound_persistent_configuration(self):
        context = load_json(CONTEXT)
        with tempfile.TemporaryDirectory(prefix="ailig-config-") as base:
            unsigned = {
                "schema": "ailig.operator-roots/0.1",
                "context_sha256": context["context_sha256"],
                "roots": {
                    "auth.main": str(Path(base) / "auth"),
                    "store.main": str(Path(base) / "store"),
                },
            }
            config = {**unsigned, "config_sha256": canonical_hash(unsigned)}
            path = Path(base) / "operator-roots.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            store, authorization = RootResolver.load(path, context).resolve(context)
            self.assertNotEqual(store, authorization)
            self.assertEqual(config["config_sha256"], RootResolver.load(path, context).configuration_sha256)
            config["roots"]["store.main"] = str(Path(base) / "other")
            path.write_text(json.dumps(config), encoding="utf-8")
            with self.assertRaisesRegex(ContextResolutionError, "identity mismatch"):
                RootResolver.load(path, context)

    def test_memory_resolver_has_no_persistent_configuration_identity(self):
        with tempfile.TemporaryDirectory(prefix="ailig-memory-roots-") as base:
            resolver = RootResolver({"auth.main": Path(base) / "auth"})
            with self.assertRaisesRegex(ContextResolutionError, "not loaded"):
                _ = resolver.configuration_sha256

    def test_loader_rejects_symlink_when_supported(self):
        context = load_json(CONTEXT)
        with tempfile.TemporaryDirectory(prefix="ailig-config-link-") as base:
            target = Path(base) / "target.json"
            target.write_text("{}", encoding="utf-8")
            link = Path(base) / "operator-roots.json"
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest("symlinks unavailable")
            with self.assertRaisesRegex(ContextResolutionError, "regular file"):
                RootResolver.load(link, context)
