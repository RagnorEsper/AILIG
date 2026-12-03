"""Pure authorization policy evaluation; this module never executes effects."""

from __future__ import annotations

from typing import Any

from ailig.validator import canonical_hash, validate_authorization_decision


def decide_authorization(
    acceptance: dict[str, Any], policy: dict[str, Any], capability: str
) -> dict[str, Any]:
    reasons: list[str] = []
    if acceptance.get("principal") != policy.get("owner"):
        reasons.append("principal_mismatch")
    if acceptance.get("action") != capability:
        reasons.append("action_mismatch")
    if capability not in policy.get("capabilities", []):
        reasons.append("capability_not_granted")
    unsigned = {
        "schema": "ailig.authorization-decision/0.1",
        "acceptance": acceptance,
        "policy": policy,
        "capability": capability,
        "allowed": not reasons,
        "reasons": reasons,
    }
    decision = {**unsigned, "decision_sha256": canonical_hash(unsigned)}
    return validate_authorization_decision(decision)
