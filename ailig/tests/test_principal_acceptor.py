from __future__ import annotations

import tempfile
import unittest
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ailig.principal_acceptor import AcceptanceError, PrincipalAcceptor
from ailig.validator import load_json


FIXTURE = Path(__file__).resolve().parents[1] / "corpus" / "positive" / "valid.principal-proof.json"
RUST_MANIFEST = Path(__file__).resolve().parents[1] / "validator-rs" / "Cargo.toml"


class PrincipalAcceptorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ailig-principal-")
        self.addCleanup(self.temporary.cleanup)
        self.acceptor = PrincipalAcceptor(self.temporary.name)
        self.proof = load_json(FIXTURE)

    def test_accepts_once_and_persists_receipt_before_return(self) -> None:
        receipt = self.acceptor.accept(
            self.proof, now=1_700_000_100, audience="cdbos.runtime", action="namespace.read"
        )
        path = Path(self.temporary.name) / "accepted" / f"{self.proof['nonce']}.json"
        self.assertTrue(path.is_file())
        self.assertEqual("ailig.principal-acceptance/0.1", receipt["schema"])
        with self.assertRaisesRegex(AcceptanceError, "already consumed"):
            self.acceptor.accept(
                self.proof, now=1_700_000_101, audience="cdbos.runtime", action="namespace.read"
            )

    def test_rejects_expired_or_wrong_scope_without_consuming_nonce(self) -> None:
        with self.assertRaisesRegex(AcceptanceError, "not active"):
            self.acceptor.accept(
                self.proof, now=1_700_000_300, audience="cdbos.runtime", action="namespace.read"
            )
        with self.assertRaisesRegex(AcceptanceError, "mismatch"):
            self.acceptor.accept(
                self.proof, now=1_700_000_100, audience="other.runtime", action="namespace.read"
            )
        receipt = self.acceptor.accept(
            self.proof, now=1_700_000_100, audience="cdbos.runtime", action="namespace.read"
        )
        self.assertEqual(self.proof["nonce"], receipt["nonce"])

    def test_atomic_nonce_reservation_has_exactly_one_winner(self) -> None:
        def attempt(_: int) -> bool:
            try:
                self.acceptor.accept(
                    self.proof,
                    now=1_700_000_100,
                    audience="cdbos.runtime",
                    action="namespace.read",
                )
                return True
            except AcceptanceError:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual([False, True], sorted(pool.map(attempt, range(2))))

    def test_rust_receipt_is_readable_and_replay_safe_for_python(self) -> None:
        completed = subprocess.run(
            ["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST), "--",
             "principal-accept", self.temporary.name, str(FIXTURE), "1700000100",
             "cdbos.runtime", "namespace.read"],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
        receipt = json.loads(completed.stdout)
        path = Path(self.temporary.name) / "accepted" / f"{self.proof['nonce']}.json"
        self.assertEqual(receipt, json.loads(path.read_text(encoding="utf-8")))
        with self.assertRaisesRegex(AcceptanceError, "already consumed"):
            self.acceptor.accept(
                self.proof, now=1_700_000_101,
                audience="cdbos.runtime", action="namespace.read",
            )
