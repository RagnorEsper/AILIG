"""Explicit policy for pending non-applying commit intents."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_commit_intent,validate_mutation_pending_action

def plan_pending_action(intent:dict[str,Any],requested_action:str,*,observed_at:int)->dict[str,Any]:
 validate_mutation_commit_intent(intent)
 if requested_action not in {"inspect","abort-simulated"}:raise ValueError("unsupported pending action")
 status="expired" if observed_at>intent["expires_at"] else "pending"
 allowed=requested_action=="inspect" or status=="expired"
 reason=None if allowed else "intent_not_expired"
 unsigned={"schema":"ailig.mutation-pending-action/0.1","intent_sha256":intent["intent_sha256"],"intent_status":status,"requested_action":requested_action,"allowed":allowed,"reason":reason,"observed_at":observed_at,"apply":False}
 return validate_mutation_pending_action({**unsigned,"action_sha256":canonical_hash(unsigned)})
