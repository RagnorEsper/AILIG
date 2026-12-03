"""Canonical self-contained receipt for recovery simulation plan persistence."""
from __future__ import annotations
from typing import Any
from ailig.mutation_recovery_simulation_plan import plan_mutation_recovery_simulation
from ailig.mutation_recovery_simulation_plan_journal import MutationRecoverySimulationPlanJournal
from ailig.validator import canonical_hash,validate_mutation_recovery_simulation_plan,validate_mutation_recovery_simulation_receipt

def build_mutation_recovery_simulation_receipt(plan:dict[str,Any],created:bool)->dict[str,Any]:
 validate_mutation_recovery_simulation_plan(plan)
 if not isinstance(created,bool):raise ValueError("created must be boolean")
 unsigned={"schema":"ailig.mutation-recovery-simulation-receipt/0.1","plan":plan,"created":created,"persisted":True,"apply":False,"changed":False}
 return validate_mutation_recovery_simulation_receipt({**unsigned,"receipt_sha256":canonical_hash(unsigned)})

def persist_mutation_recovery_simulation_with_receipt(root:str,decision:dict[str,Any])->dict[str,Any]:
 from ailig.mutation_recovery_simulation_receipt_journal import MutationRecoverySimulationReceiptJournal
 plan=plan_mutation_recovery_simulation(decision);persisted,created=MutationRecoverySimulationPlanJournal(root).record(plan);receipt=build_mutation_recovery_simulation_receipt(persisted,created);return MutationRecoverySimulationReceiptJournal(root).record(receipt)[0]
