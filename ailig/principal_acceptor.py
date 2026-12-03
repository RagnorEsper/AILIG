"""Stateful, fail-closed acceptance of cryptographic AILIG principal proofs."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ailig.validator import canonical_bytes, canonical_hash, validate_principal_proof


class AcceptanceError(ValueError):
    pass


class PrincipalAcceptor:
    def __init__(self, root: str | Path):
        self.accepted = Path(root) / "accepted"
        self.accepted.mkdir(parents=True, exist_ok=True)

    def accept(
        self,
        proof: dict[str, Any],
        *,
        now: int,
        audience: str,
        action: str,
    ) -> dict[str, Any]:
        validate_principal_proof(proof)
        if isinstance(now, bool) or not isinstance(now, int) or now < 0:
            raise AcceptanceError("now must be a non-negative Unix timestamp")
        if proof["audience"] != audience or proof["action"] != action:
            raise AcceptanceError("proof audience or action mismatch")
        if not proof["issued_at"] <= now < proof["expires_at"]:
            raise AcceptanceError("proof is not active at the supplied time")
        unsigned = {
            "schema": "ailig.principal-acceptance/0.1",
            "proof_sha256": proof["proof_sha256"],
            "principal": proof["principal"],
            "audience": audience,
            "action": action,
            "nonce": proof["nonce"],
            "accepted_at": now,
        }
        receipt = {**unsigned, "acceptance_sha256": canonical_hash(unsigned)}
        path = self.accepted / f"{proof['nonce']}.json"
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError as error:
            raise AcceptanceError("nonce was already consumed") from error
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(canonical_bytes(receipt))
                stream.flush()
                os.fsync(stream.fileno())
            if os.name != "nt":
                directory = os.open(self.accepted, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
        except BaseException:
            # Reservation is intentionally retained: uncertain writes fail closed.
            raise
        return receipt
