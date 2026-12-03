"""Canonical self-contained audit of persistence receipts for one simulation plan."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_simulation_audit,validate_mutation_recovery_simulation_receipt

def audit_mutation_recovery_simulation_receipts(plan_sha256:str,receipts:list[dict[str,Any]])->dict[str,Any]:
 if not isinstance(plan_sha256,str) or len(plan_sha256)!=64 or any(character not in "0123456789abcdef" for character in plan_sha256):raise ValueError("invalid recovery simulation plan identity")
 validated=[validate_mutation_recovery_simulation_receipt(receipt) for receipt in receipts];selected=sorted((receipt for receipt in validated if receipt["plan"]["plan_sha256"]==plan_sha256),key=lambda receipt:receipt["receipt_sha256"]);created=[receipt for receipt in selected if receipt["created"]];replayed=[receipt for receipt in selected if not receipt["created"]]
 if len(created)>1 or len(replayed)>1:raise ValueError("ambiguous recovery simulation receipt history")
 if created:status,reason="verified","creation_and_replay" if replayed else "creation_only"
 else:status,reason="blocked","missing_creation" if replayed else "no_receipts"
 unsigned={"schema":"ailig.mutation-recovery-simulation-audit/0.1","plan_sha256":plan_sha256,"status":status,"reason":reason,"receipts":selected,"read_only":True}
 return validate_mutation_recovery_simulation_audit({**unsigned,"audit_sha256":canonical_hash(unsigned)})

def persist_mutation_recovery_simulation_audit(root:str,plan_sha256:str)->dict[str,Any]:
 from ailig.mutation_recovery_simulation_audit_journal import MutationRecoverySimulationAuditJournal
 from ailig.mutation_recovery_simulation_receipt_journal import MutationRecoverySimulationReceiptJournal
 audit=audit_mutation_recovery_simulation_receipts(plan_sha256,MutationRecoverySimulationReceiptJournal(root).recover());return MutationRecoverySimulationAuditJournal(root).record(audit)[0]
