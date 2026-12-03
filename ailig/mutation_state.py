"""Pure, immutable mutation approval state transitions."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_plan,validate_mutation_state
from ailig.ticket_consumer import TicketConsumer

_ALLOWED={"planned":{"approved","rejected"},"approved":{"commit-ready","rejected"},"commit-ready":{"simulated","rejected"}}

def initial_mutation_state(plan:dict[str,Any])->dict[str,Any]:
 validate_mutation_plan(plan)
 unsigned={"schema":"ailig.mutation-state/0.1","plan_sha256":plan["plan_sha256"],"state":"planned","previous_state":None,"sequence":0,"predecessor_sha256":None,"authority_sha256":None}
 return validate_mutation_state({**unsigned,"state_sha256":canonical_hash(unsigned)})

def advance_mutation_state(current:dict[str,Any],target:str,authority_sha256:str|None=None)->dict[str,Any]:
 validate_mutation_state(current)
 if target not in _ALLOWED.get(current["state"],set()):raise ValueError("invalid mutation state transition")
 requires_authority=target in {"approved","commit-ready","rejected"}
 if requires_authority!=(authority_sha256 is not None):raise ValueError("transition authority mismatch")
 unsigned={"schema":"ailig.mutation-state/0.1","plan_sha256":current["plan_sha256"],"state":target,"previous_state":current["state"],"sequence":current["sequence"]+1,"predecessor_sha256":current["state_sha256"],"authority_sha256":authority_sha256}
 return validate_mutation_state({**unsigned,"state_sha256":canonical_hash(unsigned)})

def authorize_mutation_state(root:str,plan:dict[str,Any],current:dict[str,Any],ticket:dict[str,Any],*,now:int)->dict[str,Any]:
 validate_mutation_plan(plan);validate_mutation_state(current)
 if current["plan_sha256"]!=plan["plan_sha256"]:raise ValueError("mutation state does not belong to plan")
 receipt=TicketConsumer(root).consume(ticket,now=now,principal=ticket["principal"],namespace=plan["target"],capability="namespace.bind")
 return advance_mutation_state(current,"approved",receipt["consumption_sha256"])
