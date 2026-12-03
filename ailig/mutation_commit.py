"""Pure two-phase mutation commit protocol; deliberately incapable of writes."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_commit_intent,validate_mutation_commit_outcome,validate_mutation_plan,validate_mutation_precondition_evidence,validate_mutation_state

def prepare_commit_intent(plan:dict[str,Any],state:dict[str,Any],evidence:dict[str,Any],*,issued_at:int,ttl:int=10)->dict[str,Any]:
 validate_mutation_plan(plan);validate_mutation_state(state);validate_mutation_precondition_evidence(evidence)
 if state["state"]!="commit-ready" or state["plan_sha256"]!=plan["plan_sha256"] or state["authority_sha256"]!=evidence["evidence_sha256"]:raise ValueError("commit intent inputs are not bound")
 if not evidence["matches"] or not evidence["observed_at"]<=issued_at<=evidence["valid_until"]:raise ValueError("commit evidence is not fresh")
 if isinstance(ttl,bool) or not isinstance(ttl,int) or not 1<=ttl<=10:raise ValueError("commit intent ttl must be between 1 and 10 seconds")
 unsigned={"schema":"ailig.mutation-commit-intent/0.1","plan_sha256":plan["plan_sha256"],"state_sha256":state["state_sha256"],"evidence_sha256":evidence["evidence_sha256"],"target":plan["target"],"expected_generation":evidence["observed_generation"],"new_generation":plan["request"]["generation"],"issued_at":issued_at,"expires_at":issued_at+ttl,"apply":False}
 return validate_mutation_commit_intent({**unsigned,"intent_sha256":canonical_hash(unsigned)})

def resolve_commit_intent(intent:dict[str,Any],observed_generation:str|None,*,completed_at:int)->dict[str,Any]:
 validate_mutation_commit_intent(intent)
 fresh=intent["issued_at"]<=completed_at<=intent["expires_at"]
 status="simulated" if fresh and observed_generation==intent["expected_generation"] else "aborted"
 reason=None if status=="simulated" else ("expired" if not fresh else "precondition_changed")
 unsigned={"schema":"ailig.mutation-commit-outcome/0.1","intent_sha256":intent["intent_sha256"],"status":status,"reason":reason,"observed_generation":observed_generation,"completed_at":completed_at,"changed":False}
 return validate_mutation_commit_outcome({**unsigned,"outcome_sha256":canonical_hash(unsigned)})
