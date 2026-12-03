"""Single-use ticket consumption boundary; no effects are executed here."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ailig.ticket_verifier import TicketVerifier
from ailig.validator import canonical_bytes, canonical_hash, validate_ticket_consumption


class TicketConsumptionError(ValueError):
    pass


class TicketConsumer:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.consumed = self.root / "consumed-tickets"
        self.consumed.mkdir(parents=True, exist_ok=True)
        self.verifier = TicketVerifier(root)

    def consume(self, ticket: dict[str, Any], *, now: int, principal: str, namespace: str, capability: str) -> dict[str, Any]:
        self.verifier.verify(ticket, now=now, principal=principal, namespace=namespace, capability=capability)
        unsigned = {
            "schema": "ailig.ticket-consumption/0.1",
            "ticket_sha256": ticket["ticket_sha256"],
            "decision_sha256": ticket["decision_sha256"],
            "principal": principal,
            "namespace": namespace,
            "capability": capability,
            "consumed_at": now,
        }
        receipt = {**unsigned, "consumption_sha256": canonical_hash(unsigned)}
        validate_ticket_consumption(receipt)
        path = self.consumed / f"{ticket['ticket_sha256']}.json"
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError as error:
            raise TicketConsumptionError("ticket was already consumed") from error
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(canonical_bytes(receipt)); stream.flush(); os.fsync(stream.fileno())
        if os.name != "nt":
            directory = os.open(self.consumed, os.O_RDONLY)
            try: os.fsync(directory)
            finally: os.close(directory)
        return receipt
