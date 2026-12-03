"""Read-only reconciliation for interrupted adopted-process termination."""
from __future__ import annotations
from typing import Any
from ailig.process_identity import reconcile_task_process_identity
from ailig.validator import canonical_hash,validate_task_adopted_termination_intent,validate_task_adopted_termination_reconciliation,validate_task_adopted_termination_resolution,validate_task_process_adoption_request,validate_task_process_identity,validate_ticket_consumption
def build_task_adopted_termination_reconciliation(intent:dict[str,Any],identity:dict[str,Any],observation:str|None=None)->dict[str,Any]:
 intent=validate_task_adopted_termination_intent(intent);identity=validate_task_process_identity(identity)
 if intent["process_identity_sha256"]!=identity["identity_sha256"]:raise ValueError("adopted termination reconciliation identity mismatch")
 observed=reconcile_task_process_identity(identity) if observation is None else observation;actions={"running":"manual-review","gone":"terminal-outcome-missing","reused-or-changed":"identity-conflict"}
 if observed not in actions:raise ValueError("invalid adopted termination observation")
 unsigned={"schema":"ailig.task-adopted-termination-reconciliation/0.1","adoption_request_sha256":intent["adoption_request_sha256"],"termination_intent_sha256":intent["intent_sha256"],"process_identity_sha256":identity["identity_sha256"],"observation":observed,"action":actions[observed],"retry_automatic":False,"mutated":False,"read_only":True}
 return validate_task_adopted_termination_reconciliation({**unsigned,"reconciliation_sha256":canonical_hash(unsigned)})
def build_task_adopted_termination_resolution(request:dict[str,Any],reconciliation:dict[str,Any],consumption:dict[str,Any])->dict[str,Any]:
 request=validate_task_process_adoption_request(request);reconciliation=validate_task_adopted_termination_reconciliation(reconciliation);consumption=validate_ticket_consumption(consumption)
 if reconciliation["adoption_request_sha256"]!=request["adoption_request_sha256"] or reconciliation["process_identity_sha256"]!=request["process_identity_sha256"] or (consumption["principal"],consumption["namespace"],consumption["capability"])!=(request["principal"],request["executor_id"],"task.process.resolve-termination"):raise ValueError("adopted termination resolution requires exact authorized chain")
 mapping={"running":("retain-pending","pending",False),"gone":("close-terminal-unobserved","resolved-unobserved",True),"reused-or-changed":("quarantine-identity-conflict","resolved-conflict",True)};resolution,state,closed=mapping[reconciliation["observation"]]
 unsigned={"schema":"ailig.task-adopted-termination-resolution/0.1","adoption_request_sha256":request["adoption_request_sha256"],"termination_reconciliation_sha256":reconciliation["reconciliation_sha256"],"resolution_consumption_sha256":consumption["consumption_sha256"],"executor_id":request["executor_id"],"process_identity_sha256":request["process_identity_sha256"],"observation":reconciliation["observation"],"resolution":resolution,"state":state,"closed":closed,"effect":False,"read_only":True}
 return validate_task_adopted_termination_resolution({**unsigned,"resolution_sha256":canonical_hash(unsigned)})
