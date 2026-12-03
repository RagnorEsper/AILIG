"""Read-only ticket verification boundary for a future effect broker."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ailig.validator import validate_authorization_record, validate_authorization_ticket


class TicketVerificationError(ValueError):
    pass


class TicketVerifier:
    def __init__(self, root: str | Path):
        self.records = Path(root) / "authorization-records"

    def verify(
        self,
        ticket: dict[str, Any],
        *,
        now: int,
        principal: str,
        namespace: str,
        capability: str,
    ) -> dict[str, Any]:
        validate_authorization_ticket(ticket)
        if isinstance(now, bool) or not isinstance(now, int) or now < 0:
            raise TicketVerificationError("now must be a non-negative Unix timestamp")
        if (ticket["principal"], ticket["namespace"], ticket["capability"]) != (
            principal, namespace, capability
        ):
            raise TicketVerificationError("ticket scope mismatch")
        if not ticket["issued_at"] <= now < ticket["expires_at"]:
            raise TicketVerificationError("ticket is not active")
        path = self.records / f"{ticket['decision_sha256']}.json"
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise TicketVerificationError("authorization record is unavailable") from error
        validate_authorization_record(record)
        if record["ticket"] != ticket:
            raise TicketVerificationError("ticket does not match durable authorization record")
        return ticket
