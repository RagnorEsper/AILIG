from __future__ import annotations
import tempfile, unittest
from pathlib import Path
from ailig.authorization_journal import AuthorizationJournal
from ailig.ticket_consumer import TicketConsumer
from ailig.simulated_effect import simulate_namespace_read
from ailig.validator import load_json

FIXTURE=Path(__file__).resolve().parents[1]/"corpus"/"positive"/"allowed.authorization-decision.json"
class SimulatedEffectTests(unittest.TestCase):
    def test_requires_consumption_and_returns_only_simulation(self):
        with tempfile.TemporaryDirectory(prefix="ailig-sim-") as root:
            decision=load_json(FIXTURE); ticket=AuthorizationJournal(root).record(decision,now=1700000110,ttl=60)["ticket"]
            consumed=TicketConsumer(root).consume(ticket,now=1700000120,principal=ticket["principal"],namespace=ticket["namespace"],capability=ticket["capability"])
            result=simulate_namespace_read(root,consumed)
            self.assertEqual({"exists":True},result["result"]); self.assertTrue(result["simulated"])
