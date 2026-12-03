from __future__ import annotations

import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.authorization_journal import AuthorizationJournal
from ailig.ticket_verifier import TicketVerificationError, TicketVerifier
from ailig.validator import canonical_hash, load_json


FIXTURE = Path(__file__).resolve().parents[1] / "corpus" / "positive" / "allowed.authorization-decision.json"


class TicketVerifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ailig-ticket-")
        self.addCleanup(self.temporary.cleanup)
        decision = load_json(FIXTURE)
        self.record = AuthorizationJournal(self.temporary.name).record(
            decision, now=1_700_000_110, ttl=60
        )
        self.ticket = self.record["ticket"]
        self.verifier = TicketVerifier(self.temporary.name)

    def test_requires_durable_record_and_exact_scope(self) -> None:
        verified = self.verifier.verify(
            self.ticket, now=1_700_000_120,
            principal=self.ticket["principal"], namespace="games.pokemon",
            capability="namespace.read",
        )
        self.assertEqual(self.ticket, verified)
        with self.assertRaisesRegex(TicketVerificationError, "scope mismatch"):
            self.verifier.verify(
                self.ticket, now=1_700_000_120, principal=self.ticket["principal"],
                namespace="games.other", capability="namespace.read",
            )

    def test_rejects_expired_or_unjournaled_ticket(self) -> None:
        with self.assertRaisesRegex(TicketVerificationError, "not active"):
            self.verifier.verify(
                self.ticket, now=1_700_000_170, principal=self.ticket["principal"],
                namespace="games.pokemon", capability="namespace.read",
            )
        altered = deepcopy(self.ticket)
        altered["decision_sha256"] = "0" * 64
        unsigned = {key: value for key, value in altered.items() if key != "ticket_sha256"}
        altered["ticket_sha256"] = canonical_hash(unsigned)
        with self.assertRaisesRegex(TicketVerificationError, "record is unavailable"):
            self.verifier.verify(
                altered, now=1_700_000_120, principal=altered["principal"],
                namespace="games.pokemon", capability="namespace.read",
            )
