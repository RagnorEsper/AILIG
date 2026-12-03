"""Pure mutation precondition observation and commit-readiness preparation."""
from __future__ import annotations
from typing import Any
from ailig.mutation_state import advance_mutation_state
from ailig.validator import canonical_hash,validate_mutation_plan,validate_mutation_precondition_evidence,validate_mutation_state,validate_read_effect

def evaluate_mutation_precondition(plan:dict[str,Any],read_effect:dict[str,Any],*,observed_at:int,ttl:int=30)->dict[str,Any]:
 validate_mutation_plan(plan);validate_read_effect(read_effect)
 if read_effect["namespace"]!=plan["target"]:raise ValueError("precondition read scope mismatch")
 if isinstance(ttl,bool) or not isinstance(ttl,int) or not 1<=ttl<=30:raise ValueError("precondition evidence ttl must be between 1 and 30 seconds")
 expected=plan["precondition"]["current_generation"]
 observed_generation=read_effect["generation"]
 unsigned={"schema":"ailig.mutation-precondition-evidence/0.1","plan_sha256":plan["plan_sha256"],"read_effect_sha256":read_effect["effect_sha256"],"expected_generation":expected,"observed_generation":observed_generation,"observed_at":observed_at,"valid_until":observed_at+ttl,"matches":expected==observed_generation}
 return validate_mutation_precondition_evidence({**unsigned,"evidence_sha256":canonical_hash(unsigned)})

def prepare_commit_ready(plan:dict[str,Any],current:dict[str,Any],evidence:dict[str,Any],*,now:int)->dict[str,Any]:
 validate_mutation_plan(plan);validate_mutation_state(current);validate_mutation_precondition_evidence(evidence)
 if current["plan_sha256"]!=plan["plan_sha256"] or evidence["plan_sha256"]!=plan["plan_sha256"]:raise ValueError("precondition evidence scope mismatch")
 if evidence["expected_generation"]!=plan["precondition"]["current_generation"]:raise ValueError("precondition expectation mismatch")
 if now<evidence["observed_at"] or now>evidence["valid_until"]:raise ValueError("mutation precondition evidence is not fresh")
 if evidence["matches"] is not True:raise ValueError("mutation precondition changed")
 return advance_mutation_state(current,"commit-ready",evidence["evidence_sha256"])
