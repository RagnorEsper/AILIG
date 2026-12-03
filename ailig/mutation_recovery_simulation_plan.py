"""Derive a non-applying recovery plan only from a validated bound decision."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_decision,validate_mutation_recovery_simulation_plan

def plan_mutation_recovery_simulation(decision:dict[str,Any])->dict[str,Any]:
 validate_mutation_recovery_decision(decision)
 if decision["status"]=="ready":
  targets=[{"plan_sha256":entry["plan_sha256"],"report_sha256":entry["report_sha256"],"observed_status":entry["status"],"recommendation":"inspect_missing_artifacts" if entry["status"]=="incomplete" else "quarantine_candidate"} for entry in decision["inventory"]["entries"] if entry["status"]!="complete"]
  status,reason,invalid="planned","stable_inventory",decision["inventory"]["invalid_entries"]
 else:targets=[];status,reason,invalid="blocked",decision["reason"],0
 unsigned={"schema":"ailig.mutation-recovery-simulation-plan/0.1","decision":decision,"status":status,"reason":reason,"targets":targets,"invalid_entries":invalid,"apply":False,"changed":False}
 return validate_mutation_recovery_simulation_plan({**unsigned,"plan_sha256":canonical_hash(unsigned)})

def persist_mutation_recovery_simulation_plan(root:str,decision:dict[str,Any])->dict[str,Any]:
 from ailig.mutation_recovery_simulation_plan_journal import MutationRecoverySimulationPlanJournal
 plan=plan_mutation_recovery_simulation(decision);return MutationRecoverySimulationPlanJournal(root).record(plan)[0]
