from __future__ import annotations

import unittest
from copy import deepcopy
from pathlib import Path

from ailig.authorization import decide_authorization
from ailig.validator import load_json


CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "positive"


class AuthorizationTests(unittest.TestCase):
    def setUp(self) -> None:
        decision = load_json(CORPUS / "allowed.authorization-decision.json")
        self.acceptance = decision["acceptance"]
        self.policy = decision["policy"]

    def test_allows_exact_principal_action_and_capability(self) -> None:
        decision = decide_authorization(self.acceptance, self.policy, "namespace.read")
        self.assertTrue(decision["allowed"])
        self.assertEqual([], decision["reasons"])

    def test_denial_reasons_are_deterministic(self) -> None:
        policy = deepcopy(self.policy)
        policy["owner"] = "principal.00000000000000000000000000000000"
        # Re-hashing is deliberately omitted: malformed input must not become a decision.
        with self.assertRaisesRegex(ValueError, "policy identity mismatch"):
            decide_authorization(self.acceptance, policy, "quota.evaluate")
