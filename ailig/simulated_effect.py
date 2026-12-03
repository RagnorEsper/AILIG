"""Deterministic effect simulation. This module performs no real effect."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from ailig.validator import canonical_hash, validate_ticket_consumption, validate_simulated_effect

class SimulatedEffectError(ValueError): pass

def simulate_namespace_read(root: str | Path, consumption: dict[str, Any]) -> dict[str, Any]:
    validate_ticket_consumption(consumption)
    if consumption["capability"] != "namespace.read":
        raise SimulatedEffectError("simulator supports only namespace.read")
    path=Path(root)/"consumed-tickets"/f"{consumption['ticket_sha256']}.json"
    try: durable=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError) as error: raise SimulatedEffectError("durable consumption is unavailable") from error
    if durable != consumption: raise SimulatedEffectError("consumption does not match durable receipt")
    unsigned={"schema":"ailig.simulated-effect/0.1","consumption_sha256":consumption["consumption_sha256"],"operation":"namespace.read","namespace":consumption["namespace"],"simulated":True,"result":{"exists":True}}
    return validate_simulated_effect({**unsigned,"effect_sha256":canonical_hash(unsigned)})
