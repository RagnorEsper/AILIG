from __future__ import annotations

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ailig.authorization_journal import AuthorizationJournal
from ailig.ticket_consumer import TicketConsumer, TicketConsumptionError
from ailig.validator import load_json


FIXTURE = Path(__file__).resolve().parents[1] / "corpus" / "positive" / "allowed.authorization-decision.json"


class TicketConsumerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ailig-consume-")
        self.addCleanup(self.temporary.cleanup)
        decision = load_json(FIXTURE)
        self.ticket = AuthorizationJournal(self.temporary.name).record(decision, now=1_700_000_110, ttl=60)["ticket"]
        self.consumer = TicketConsumer(self.temporary.name)

    def _consume(self) -> dict:
        return self.consumer.consume(self.ticket, now=1_700_000_120, principal=self.ticket["principal"], namespace="games.pokemon", capability="namespace.read")

    def test_persists_consumption_then_rejects_reuse(self) -> None:
        receipt = self._consume()
        self.assertEqual("ailig.ticket-consumption/0.1", receipt["schema"])
        path = Path(self.temporary.name) / "consumed-tickets" / f"{self.ticket['ticket_sha256']}.json"
        self.assertTrue(path.is_file())
        with self.assertRaisesRegex(TicketConsumptionError, "already consumed"):
            self._consume()

    def test_concurrent_consumption_has_one_winner(self) -> None:
        def attempt(_: int) -> bool:
            try: self._consume(); return True
            except TicketConsumptionError: return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual([False, True], sorted(pool.map(attempt, range(2))))
