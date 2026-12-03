from __future__ import annotations

import tempfile
import unittest
import json
import subprocess
from copy import deepcopy
from pathlib import Path

from ailig.authorization import decide_authorization
from ailig.authorization_journal import AuthorizationJournal, JournalError
from ailig.validator import canonical_hash, load_json, validate_authorization_record


FIXTURE = Path(__file__).resolve().parents[1] / "corpus" / "positive" / "allowed.authorization-decision.json"
RUST_MANIFEST = Path(__file__).resolve().parents[1] / "validator-rs" / "Cargo.toml"


class AuthorizationJournalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ailig-authz-")
        self.addCleanup(self.temporary.cleanup)
        self.journal = AuthorizationJournal(self.temporary.name)
        self.allowed = load_json(FIXTURE)

    def test_allowed_ticket_exists_on_disk_before_return(self) -> None:
        record = self.journal.record(self.allowed, now=1_700_000_110, ttl=60)
        path = Path(self.temporary.name) / "authorization-records" / f"{self.allowed['decision_sha256']}.json"
        self.assertTrue(path.is_file())
        self.assertEqual("ailig.authorization-ticket/0.1", record["ticket"]["schema"])
        self.assertEqual(1_700_000_170, record["ticket"]["expires_at"])
        with self.assertRaisesRegex(JournalError, "already recorded"):
            self.journal.record(self.allowed, now=1_700_000_111)

    def test_denial_is_recorded_without_ticket(self) -> None:
        policy = deepcopy(self.allowed["policy"])
        unsigned = {key: value for key, value in policy.items() if key != "policy_sha256"}
        unsigned["owner"] = "principal.00000000000000000000000000000000"
        policy = {**unsigned, "policy_sha256": canonical_hash(unsigned)}
        denied = decide_authorization(self.allowed["acceptance"], policy, "quota.evaluate")
        record = self.journal.record(denied, now=1_700_000_110)
        self.assertFalse(denied["allowed"])
        self.assertIsNone(record["ticket"])

    def test_rust_journal_is_byte_compatible_and_replay_safe_for_python(self) -> None:
        completed = subprocess.run(
            ["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST), "--",
             "authorization-record", self.temporary.name, str(FIXTURE), "1700000110", "60"],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
        record = json.loads(completed.stdout)
        validate_authorization_record(record)
        path = Path(self.temporary.name) / "authorization-records" / f"{self.allowed['decision_sha256']}.json"
        self.assertEqual(record, json.loads(path.read_text(encoding="utf-8")))
        with self.assertRaisesRegex(JournalError, "already recorded"):
            self.journal.record(self.allowed, now=1_700_000_111, ttl=60)
