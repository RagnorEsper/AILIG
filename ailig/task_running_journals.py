"""Ordered append-only persistence for task start requests, backend evidence and running receipts."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any,Callable
from ailig.validator import canonical_bytes,validate_task_backend_start_attestation,validate_task_backend_start_evidence,validate_task_backend_trust_evaluation,validate_task_process_identity,validate_task_process_outcome,validate_task_running_receipt,validate_task_start_request
class TaskRunningJournals:
 def __init__(self,root:str|Path):
  root=Path(root);self.requests=root/"task-start-requests";self.identities=root/"task-process-identities";self.evidence=root/"task-backend-start-evidence";self.attestations=root/"task-backend-start-attestations";self.evaluations=root/"task-backend-trust-evaluations";self.receipts=root/"task-running-receipts";self.outcomes=root/"task-process-outcomes"
  for path in (self.requests,self.identities,self.evidence,self.attestations,self.evaluations,self.receipts,self.outcomes):path.mkdir(parents=True,exist_ok=True)
 def _load(self,path:Path,validator:Callable[[Any],dict[str,Any]],message:str)->dict[str,Any]:
  try:value=json.loads(path.read_text(encoding="utf-8"));validator(value);return value
  except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError(message) from error
 def _record(self,path:Path,value:dict[str,Any],validator:Callable[[Any],dict[str,Any]],conflict:str)->bool:
  validator(value);descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=path.parent)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(value));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);return True
   except FileExistsError:
    if self._load(path,validator,conflict)!=value:raise ValueError(conflict)
    return False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
 def record_request(self,request:dict[str,Any])->bool:return self._record(self.requests/f"{request['request_sha256']}.json",request,validate_task_start_request,"conflicting task start request")
 def record_identity(self,request_sha256:str,identity:dict[str,Any])->bool:
  identity=validate_task_process_identity(identity);request=self._load(self.requests/f"{request_sha256}.json",validate_task_start_request,"task start request is unavailable")
  return self._record(self.identities/f"{request['request_sha256']}.json",identity,validate_task_process_identity,"conflicting task process identity")
 def record_evidence(self,evidence:dict[str,Any])->bool:
  validate_task_backend_start_evidence(evidence);request=self._load(self.requests/f"{evidence['request_sha256']}.json",validate_task_start_request,"task start request is unavailable")
  if request["request_sha256"]!=evidence["request_sha256"] or request["claim_sha256"]!=evidence["claim_sha256"] or request["executor_id"]!=evidence["executor_id"]:raise ValueError("backend evidence does not match durable request")
  identity_path=self.identities/f"{evidence['request_sha256']}.json"
  if identity_path.exists() and self._load(identity_path,validate_task_process_identity,"task process identity is corrupt")["identity_sha256"]!=evidence["process_identity_sha256"]:raise ValueError("backend evidence does not match durable process identity")
  return self._record(self.evidence/f"{evidence['request_sha256']}.json",evidence,validate_task_backend_start_evidence,"conflicting backend start evidence")
 def record_attestation(self,attestation:dict[str,Any])->bool:
  attestation=validate_task_backend_start_attestation(attestation);evidence=attestation["evidence"];durable=self._load(self.evidence/f"{evidence['request_sha256']}.json",validate_task_backend_start_evidence,"backend start evidence is unavailable")
  if durable!=evidence:raise ValueError("backend attestation does not match durable evidence")
  return self._record(self.attestations/f"{evidence['request_sha256']}.json",attestation,validate_task_backend_start_attestation,"conflicting backend start attestation")
 def record_evaluation(self,evaluation:dict[str,Any])->bool:
  evaluation=validate_task_backend_trust_evaluation(evaluation)
  matches=list(self.attestations.glob("*.json"))
  attestation=next((self._load(path,validate_task_backend_start_attestation,"task running journal is corrupt") for path in matches if self._load(path,validate_task_backend_start_attestation,"task running journal is corrupt")["attestation_sha256"]==evaluation["attestation_sha256"]),None)
  if attestation is None:raise ValueError("backend start attestation is unavailable")
  evidence=attestation["evidence"]
  if evaluation["public_key"]!=attestation["public_key"] or evaluation["executor_id"]!=evidence["executor_id"]:raise ValueError("backend trust evaluation does not match durable attestation")
  return self._record(self.evaluations/f"{evidence['request_sha256']}.json",evaluation,validate_task_backend_trust_evaluation,"conflicting backend trust evaluation")
 def record_receipt(self,receipt:dict[str,Any])->bool:
  validate_task_running_receipt(receipt);request=self._load(self.requests/f"{receipt['request_sha256']}.json",validate_task_start_request,"task start request is unavailable");evidence=self._load(self.evidence/f"{receipt['request_sha256']}.json",validate_task_backend_start_evidence,"backend start evidence is unavailable")
  if (receipt["claim_sha256"],receipt["evidence_sha256"],receipt["executor_id"])!=(request["claim_sha256"],evidence["evidence_sha256"],request["executor_id"]):raise ValueError("running receipt does not match durable inputs")
  if receipt["schema"]=="ailig.task-running-receipt/0.2":
   attestation=self._load(self.attestations/f"{receipt['request_sha256']}.json",validate_task_backend_start_attestation,"backend start attestation is unavailable");evaluation=self._load(self.evaluations/f"{receipt['request_sha256']}.json",validate_task_backend_trust_evaluation,"backend trust evaluation is unavailable")
   if receipt["attestation_sha256"]!=attestation["attestation_sha256"] or receipt["trust_evaluation_sha256"]!=evaluation["evaluation_sha256"] or evaluation["status"]!="trusted":raise ValueError("trusted running receipt does not match durable trust chain")
  return self._record(self.receipts/f"{receipt['request_sha256']}.json",receipt,validate_task_running_receipt,"conflicting task running receipt")
 def record_outcome(self,outcome:dict[str,Any])->bool:
  outcome=validate_task_process_outcome(outcome)
  matches=[path for path in self.receipts.glob("*.json") if self._load(path,validate_task_running_receipt,"task running journal is corrupt")["receipt_sha256"]==outcome["running_receipt_sha256"]]
  if len(matches)!=1:raise ValueError("trusted running receipt is unavailable")
  receipt=self._load(matches[0],validate_task_running_receipt,"task running journal is corrupt")
  if receipt["schema"]!="ailig.task-running-receipt/0.2" or (outcome["executor_id"],outcome["process_identity_sha256"],outcome["control_channel_sha256"])!=(receipt["executor_id"],receipt["process_identity_sha256"],receipt["control_channel_sha256"]):raise ValueError("process outcome does not match durable running receipt")
  return self._record(self.outcomes/matches[0].name,outcome,validate_task_process_outcome,"conflicting task process outcome")
 def recover(self)->list[dict[str,Any]]:
  result=[]
  for path in sorted(self.requests.glob("*.json")):
   request=self._load(path,validate_task_start_request,"task running journal is corrupt")
   if path.stem!=request["request_sha256"]:raise ValueError("task running journal is corrupt")
   identity_path=self.identities/path.name;evidence_path=self.evidence/path.name;attestation_path=self.attestations/path.name;evaluation_path=self.evaluations/path.name;receipt_path=self.receipts/path.name;outcome_path=self.outcomes/path.name;identity=self._load(identity_path,validate_task_process_identity,"task running journal is corrupt") if identity_path.exists() else None;evidence=self._load(evidence_path,validate_task_backend_start_evidence,"task running journal is corrupt") if evidence_path.exists() else None;attestation=self._load(attestation_path,validate_task_backend_start_attestation,"task running journal is corrupt") if attestation_path.exists() else None;evaluation=self._load(evaluation_path,validate_task_backend_trust_evaluation,"task running journal is corrupt") if evaluation_path.exists() else None;receipt=self._load(receipt_path,validate_task_running_receipt,"task running journal is corrupt") if receipt_path.exists() else None;outcome=self._load(outcome_path,validate_task_process_outcome,"task running journal is corrupt") if outcome_path.exists() else None
   if identity is not None and evidence is not None and identity["identity_sha256"]!=evidence["process_identity_sha256"]:raise ValueError("task running journal is corrupt")
   if receipt is not None and evidence is None:raise ValueError("task running journal is corrupt")
   if attestation is not None and (evidence is None or attestation["evidence"]!=evidence):raise ValueError("task running journal is corrupt")
   if evaluation is not None and (attestation is None or evaluation["attestation_sha256"]!=attestation["attestation_sha256"]):raise ValueError("task running journal is corrupt")
   if receipt is not None and receipt["schema"]=="ailig.task-running-receipt/0.2" and (attestation is None or evaluation is None or evaluation["status"]!="trusted" or receipt["attestation_sha256"]!=attestation["attestation_sha256"] or receipt["trust_evaluation_sha256"]!=evaluation["evaluation_sha256"]):raise ValueError("task running journal is corrupt")
   if outcome is not None and (receipt is None or outcome["running_receipt_sha256"]!=receipt["receipt_sha256"]):raise ValueError("task running journal is corrupt")
   status=outcome["termination"] if outcome else ("running" if receipt else ("trusted" if evaluation is not None and evaluation["status"]=="trusted" else ("evaluated" if evaluation else ("attested" if attestation else ("observed" if evidence else "requested")))))
   result.append({"request":request,"identity":identity,"evidence":evidence,"attestation":attestation,"evaluation":evaluation,"receipt":receipt,"outcome":outcome,"status":status})
  known={path.name for path in self.requests.glob("*.json")}
  if any(path.name not in known for directory in (self.identities,self.evidence,self.attestations,self.evaluations,self.receipts,self.outcomes) for path in directory.glob("*.json")):raise ValueError("task running journal is corrupt")
  return result
 def incomplete(self)->list[dict[str,Any]]:
  return [entry for entry in self.recover() if entry["status"]=="running"]
 def reconcile_incomplete(self)->list[dict[str,str]]:
  from ailig.process_identity import reconcile_task_process_identity
  return [{"request_sha256":entry["request"]["request_sha256"],"receipt_sha256":entry["receipt"]["receipt_sha256"],"state":"identity-unavailable" if entry["identity"] is None else reconcile_task_process_identity(entry["identity"])} for entry in self.incomplete()]
