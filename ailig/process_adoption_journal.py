"""Append-only single-use persistence for process adoption requests and evidence."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any,Callable
from ailig.validator import canonical_bytes,validate_task_adopted_control_receipt,validate_task_adopted_termination_intent,validate_task_adopted_termination_receipt,validate_task_adopted_termination_reconciliation,validate_task_adopted_termination_resolution,validate_task_process_adoption_attestation,validate_task_process_adoption_evidence,validate_task_process_adoption_request,validate_task_process_adoption_trust_evaluation
class TaskProcessAdoptionJournal:
 def __init__(self,root:str|Path):
  root=Path(root);self.requests=root/"task-process-adoption-requests";self.evidence=root/"task-process-adoption-evidence";self.attestations=root/"task-process-adoption-attestations";self.evaluations=root/"task-process-adoption-trust-evaluations";self.receipts=root/"task-adopted-control-receipts";self.intents=root/"task-adopted-termination-intents";self.reconciliations=root/"task-adopted-termination-reconciliations";self.resolutions=root/"task-adopted-termination-resolutions";self.terminations=root/"task-adopted-termination-receipts"
  for path in (self.requests,self.evidence,self.attestations,self.evaluations,self.receipts,self.intents,self.reconciliations,self.resolutions,self.terminations):path.mkdir(parents=True,exist_ok=True)
 def _load(self,path:Path,validator:Callable,message:str)->dict:
  try:value=json.loads(path.read_text(encoding="utf-8"));return validator(value)
  except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError(message) from error
 def _record(self,path:Path,value:dict,validator:Callable,conflict:str)->bool:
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
 def record_request(self,request:dict[str,Any])->bool:
  request=validate_task_process_adoption_request(request);return self._record(self.requests/f"{request['adoption_request_sha256']}.json",request,validate_task_process_adoption_request,"conflicting process adoption request")
 def record_evidence(self,evidence:dict[str,Any])->bool:
  evidence=validate_task_process_adoption_evidence(evidence);request=self._load(self.requests/f"{evidence['adoption_request_sha256']}.json",validate_task_process_adoption_request,"process adoption request is unavailable")
  if evidence["process_identity_sha256"]!=request["process_identity_sha256"]:raise ValueError("process adoption evidence binding mismatch")
  return self._record(self.evidence/f"{request['adoption_request_sha256']}.json",evidence,validate_task_process_adoption_evidence,"conflicting process adoption evidence")
 def record_attestation(self,attestation:dict[str,Any])->bool:
  attestation=validate_task_process_adoption_attestation(attestation);evidence=attestation["evidence"];stored=self._load(self.evidence/f"{evidence['adoption_request_sha256']}.json",validate_task_process_adoption_evidence,"process adoption evidence is unavailable")
  if evidence!=stored:raise ValueError("process adoption attestation binding mismatch")
  return self._record(self.attestations/f"{evidence['adoption_request_sha256']}.json",attestation,validate_task_process_adoption_attestation,"conflicting process adoption attestation")
 def record_evaluation(self,evaluation:dict[str,Any])->bool:
  evaluation=validate_task_process_adoption_trust_evaluation(evaluation);attestation=self._load(self.attestations/f"{evaluation['adoption_request_sha256']}.json",validate_task_process_adoption_attestation,"process adoption attestation is unavailable")
  if evaluation["attestation_sha256"]!=attestation["attestation_sha256"] or evaluation["public_key"]!=attestation["public_key"]:raise ValueError("process adoption trust evaluation binding mismatch")
  return self._record(self.evaluations/f"{evaluation['adoption_request_sha256']}.json",evaluation,validate_task_process_adoption_trust_evaluation,"conflicting process adoption trust evaluation")
 def record_receipt(self,receipt:dict[str,Any])->bool:
  receipt=validate_task_adopted_control_receipt(receipt);name=f"{receipt['adoption_request_sha256']}.json";request=self._load(self.requests/name,validate_task_process_adoption_request,"process adoption request is unavailable");evidence=self._load(self.evidence/name,validate_task_process_adoption_evidence,"process adoption evidence is unavailable");attestation=self._load(self.attestations/name,validate_task_process_adoption_attestation,"process adoption attestation is unavailable");evaluation=self._load(self.evaluations/name,validate_task_process_adoption_trust_evaluation,"process adoption trust evaluation is unavailable")
  expected=(request["executor_id"],request["process_identity_sha256"],evidence["evidence_sha256"],evidence["handle_instance_sha256"],attestation["attestation_sha256"],evaluation["evaluation_sha256"])
  actual=(receipt["executor_id"],receipt["process_identity_sha256"],receipt["adoption_evidence_sha256"],receipt["handle_instance_sha256"],receipt["attestation_sha256"],receipt["trust_evaluation_sha256"])
  if actual!=expected or evaluation["status"]!="trusted":raise ValueError("adopted control receipt binding mismatch")
  return self._record(self.receipts/name,receipt,validate_task_adopted_control_receipt,"conflicting adopted control receipt")
 def record_termination(self,termination:dict[str,Any])->bool:
  termination=validate_task_adopted_termination_receipt(termination);name=f"{termination['adoption_request_sha256']}.json";control=self._load(self.receipts/name,validate_task_adopted_control_receipt,"adopted control receipt is unavailable");intent=self._load(self.intents/name,validate_task_adopted_termination_intent,"adopted termination intent is unavailable")
  if termination["adopted_control_receipt_sha256"]!=control["receipt_sha256"] or termination["executor_id"]!=control["executor_id"] or termination["process_identity_sha256"]!=control["process_identity_sha256"] or termination["termination_consumption_sha256"]!=intent["termination_consumption_sha256"] or termination["exit_code"]!=intent["exit_code"]:raise ValueError("adopted termination receipt binding mismatch")
  return self._record(self.terminations/name,termination,validate_task_adopted_termination_receipt,"conflicting adopted termination receipt")
 def record_termination_intent(self,intent:dict[str,Any])->bool:
  intent=validate_task_adopted_termination_intent(intent);name=f"{intent['adoption_request_sha256']}.json";control=self._load(self.receipts/name,validate_task_adopted_control_receipt,"adopted control receipt is unavailable")
  if intent["adopted_control_receipt_sha256"]!=control["receipt_sha256"] or intent["executor_id"]!=control["executor_id"] or intent["process_identity_sha256"]!=control["process_identity_sha256"]:raise ValueError("adopted termination intent binding mismatch")
  return self._record(self.intents/name,intent,validate_task_adopted_termination_intent,"conflicting adopted termination intent")
 def record_termination_reconciliation(self,reconciliation:dict[str,Any])->bool:
  reconciliation=validate_task_adopted_termination_reconciliation(reconciliation);name=f"{reconciliation['adoption_request_sha256']}.json";intent=self._load(self.intents/name,validate_task_adopted_termination_intent,"adopted termination intent is unavailable")
  if reconciliation["termination_intent_sha256"]!=intent["intent_sha256"] or reconciliation["process_identity_sha256"]!=intent["process_identity_sha256"]:raise ValueError("adopted termination reconciliation binding mismatch")
  return self._record(self.reconciliations/name,reconciliation,validate_task_adopted_termination_reconciliation,"conflicting adopted termination reconciliation")
 def record_termination_resolution(self,resolution:dict[str,Any])->bool:
  resolution=validate_task_adopted_termination_resolution(resolution);name=f"{resolution['adoption_request_sha256']}.json";reconciliation=self._load(self.reconciliations/name,validate_task_adopted_termination_reconciliation,"adopted termination reconciliation is unavailable")
  if resolution["termination_reconciliation_sha256"]!=reconciliation["reconciliation_sha256"] or resolution["process_identity_sha256"]!=reconciliation["process_identity_sha256"] or resolution["observation"]!=reconciliation["observation"]:raise ValueError("adopted termination resolution binding mismatch")
  return self._record(self.resolutions/name,resolution,validate_task_adopted_termination_resolution,"conflicting adopted termination resolution")
 def recover(self)->list[dict[str,Any]]:
  result=[];known=set()
  for path in sorted(self.requests.glob("*.json")):
   request=self._load(path,validate_task_process_adoption_request,"process adoption journal is corrupt")
   if path.stem!=request["adoption_request_sha256"]:raise ValueError("process adoption journal is corrupt")
   known.add(path.name);evidence_path=self.evidence/path.name;evidence=self._load(evidence_path,validate_task_process_adoption_evidence,"process adoption journal is corrupt") if evidence_path.exists() else None
   if evidence is not None and (evidence["adoption_request_sha256"],evidence["process_identity_sha256"])!=(request["adoption_request_sha256"],request["process_identity_sha256"]):raise ValueError("process adoption journal is corrupt")
   attestation_path=self.attestations/path.name;attestation=self._load(attestation_path,validate_task_process_adoption_attestation,"process adoption journal is corrupt") if attestation_path.exists() else None
   evaluation_path=self.evaluations/path.name;evaluation=self._load(evaluation_path,validate_task_process_adoption_trust_evaluation,"process adoption journal is corrupt") if evaluation_path.exists() else None
   receipt_path=self.receipts/path.name;receipt=self._load(receipt_path,validate_task_adopted_control_receipt,"process adoption journal is corrupt") if receipt_path.exists() else None
   if attestation is not None and (evidence is None or attestation["evidence"]!=evidence):raise ValueError("process adoption journal is corrupt")
   if evaluation is not None and (attestation is None or evaluation["attestation_sha256"]!=attestation["attestation_sha256"]):raise ValueError("process adoption journal is corrupt")
   if receipt is not None and (evaluation is None or evaluation["status"]!="trusted" or receipt["trust_evaluation_sha256"]!=evaluation["evaluation_sha256"]):raise ValueError("process adoption journal is corrupt")
   intent_path=self.intents/path.name;intent=self._load(intent_path,validate_task_adopted_termination_intent,"process adoption journal is corrupt") if intent_path.exists() else None;reconciliation_path=self.reconciliations/path.name;reconciliation=self._load(reconciliation_path,validate_task_adopted_termination_reconciliation,"process adoption journal is corrupt") if reconciliation_path.exists() else None;resolution_path=self.resolutions/path.name;resolution=self._load(resolution_path,validate_task_adopted_termination_resolution,"process adoption journal is corrupt") if resolution_path.exists() else None;termination_path=self.terminations/path.name;termination=self._load(termination_path,validate_task_adopted_termination_receipt,"process adoption journal is corrupt") if termination_path.exists() else None
   if intent is not None and (receipt is None or intent["adopted_control_receipt_sha256"]!=receipt["receipt_sha256"]):raise ValueError("process adoption journal is corrupt")
   if reconciliation is not None and (intent is None or reconciliation["termination_intent_sha256"]!=intent["intent_sha256"]):raise ValueError("process adoption journal is corrupt")
   if resolution is not None and (reconciliation is None or resolution["termination_reconciliation_sha256"]!=reconciliation["reconciliation_sha256"]):raise ValueError("process adoption journal is corrupt")
   if termination is not None and (intent is None or termination["adopted_control_receipt_sha256"]!=receipt["receipt_sha256"] or termination["termination_consumption_sha256"]!=intent["termination_consumption_sha256"]):raise ValueError("process adoption journal is corrupt")
   status=termination["termination"] if termination else (resolution["state"] if resolution else (f"termination-pending:{reconciliation['observation']}" if reconciliation else ("termination-pending" if intent else ("controlled" if receipt else ("evaluated" if evaluation else ("attested" if attestation else ("adopted" if evidence else "authorized")))))))
   result.append({"request":request,"evidence":evidence,"attestation":attestation,"evaluation":evaluation,"receipt":receipt,"intent":intent,"reconciliation":reconciliation,"resolution":resolution,"termination":termination,"status":status})
  if any(path.name not in known for directory in (self.evidence,self.attestations,self.evaluations,self.receipts,self.intents,self.reconciliations,self.resolutions,self.terminations) for path in directory.glob("*.json")):raise ValueError("process adoption journal is corrupt")
  return result
