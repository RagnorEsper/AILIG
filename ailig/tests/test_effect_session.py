from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ailig.effect_session import EffectSession
from ailig.validator import canonical_hash, load_json

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "corpus"
    / "positive"
    / "basic.effect-context.json"
)


class EffectSessionTests(unittest.TestCase):
    def test_bootstrap_fixes_context_and_roots_for_session(self):
        with tempfile.TemporaryDirectory(prefix="ailig-session-") as base:
            context = load_json(FIXTURE)
            context_path = Path(base) / "context.json"
            context_path.write_text(json.dumps(context), encoding="utf-8")
            unsigned = {
                "schema": "ailig.operator-roots/0.1",
                "context_sha256": context["context_sha256"],
                "roots": {
                    "auth.main": str(Path(base) / "auth"),
                    "store.main": str(Path(base) / "store"),
                },
            }
            config_path = Path(base) / "operator.json"
            config_path.write_text(
                json.dumps({**unsigned, "config_sha256": canonical_hash(unsigned)}),
                encoding="utf-8",
            )
            session = EffectSession.bootstrap(context_path, config_path)
            expected_context = session.context
            expected_roots = session.root_paths
            receipt = session.opening_receipt
            self.assertEqual(context["context_sha256"], receipt["context_sha256"])
            self.assertNotIn(str(Path(base) / "auth"), json.dumps(receipt))
            self.assertEqual(
                receipt["receipt_sha256"],
                canonical_hash({key: value for key, value in receipt.items() if key != "receipt_sha256"}),
            )

            context_path.write_text("{}", encoding="utf-8")
            config_path.write_text("{}", encoding="utf-8")
            exposed = session.context
            exposed["authorization_root"] = "mutated"
            self.assertEqual(expected_context, session.context)
            self.assertEqual(expected_roots, session.root_paths)

    def test_bootstrap_rejects_invalid_context_before_configuration(self):
        with tempfile.TemporaryDirectory(prefix="ailig-session-bad-") as base:
            context_path = Path(base) / "context.json"
            context_path.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                EffectSession.bootstrap(context_path, Path(base) / "missing.json")
