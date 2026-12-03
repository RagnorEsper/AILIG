"""Durable authorization journal that persists decisions before returning tickets."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ailig.validator import canonical_bytes, canonical_hash, validate_authorization_decision, validate_authorization_record


class JournalError(ValueError):
    pass


class AuthorizationJournal:
    def __init__(self, root: str | Path):
        self.records = Path(root) / "authorization-records"
        self.records.mkdir(parents=True, exist_ok=True)

    def record(self, decision: dict[str, Any], *, now: int, ttl: int = 60) -> dict[str, Any]:
        validate_authorization_decision(decision)
        if isinstance(now, bool) or not isinstance(now, int) or now < 0:
            raise JournalError("now must be a non-negative Unix timestamp")
        if isinstance(ttl, bool) or not isinstance(ttl, int) or not 1 <= ttl <= 300:
            raise JournalError("ticket ttl must be between 1 and 300 seconds")
        ticket = None
        if decision["allowed"]:
            ticket_unsigned = {
                "schema": "ailig.authorization-ticket/0.1",
                "decision_sha256": decision["decision_sha256"],
                "principal": decision["acceptance"]["principal"],
                "namespace": decision["policy"]["namespace"],
                "capability": decision["capability"],
                "issued_at": now,
                "expires_at": now + ttl,
            }
            ticket = {**ticket_unsigned, "ticket_sha256": canonical_hash(ticket_unsigned)}
        unsigned = {
            "schema": "ailig.authorization-record/0.1",
            "decision": decision,
            "recorded_at": now,
            "ticket": ticket,
        }
        record = {**unsigned, "record_sha256": canonical_hash(unsigned)}
        validate_authorization_record(record)
        path = self.records / f"{decision['decision_sha256']}.json"
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError as error:
            raise JournalError("authorization decision was already recorded") from error
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(canonical_bytes(record))
            stream.flush()
            os.fsync(stream.fileno())
        if os.name != "nt":
            directory = os.open(self.records, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        return record
