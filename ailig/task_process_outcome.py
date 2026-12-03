"""Terminal process observation bound to one trusted running receipt."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_process_outcome,validate_task_running_receipt
def build_task_process_outcome(receipt:dict[str,Any],*,termination:str,exit_code:int,observed_elapsed_ms:int)->dict[str,Any]:
 receipt=validate_task_running_receipt(receipt)
 if receipt["schema"]!="ailig.task-running-receipt/0.2":raise ValueError("process outcome requires trusted running receipt")
 states={"completed":(True,False,False),"failed":(False,False,False),"cancelled":(False,True,False),"deadline":(False,False,True)}
 if termination not in states:raise ValueError("invalid process termination")
 success,cancelled,deadline=states[termination]
 if (termination=="completed")!=(exit_code==0):raise ValueError("process termination and exit code disagree")
 unsigned={"schema":"ailig.task-process-outcome/0.1","running_receipt_sha256":receipt["receipt_sha256"],"executor_id":receipt["executor_id"],"process_identity_sha256":receipt["process_identity_sha256"],"control_channel_sha256":receipt["control_channel_sha256"],"observed_elapsed_ms":observed_elapsed_ms,"termination":termination,"exit_code":exit_code,"success":success,"cancelled":cancelled,"deadline_exceeded":deadline,"terminal":True,"read_only":True}
 return validate_task_process_outcome({**unsigned,"outcome_sha256":canonical_hash(unsigned)})
