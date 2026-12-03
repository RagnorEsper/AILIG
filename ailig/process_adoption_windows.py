"""Windows effect boundary for authorized process-handle adoption."""
from __future__ import annotations
import ctypes,json,secrets,sys
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from ailig.process_identity import observe_windows_process_handle
from ailig.process_adoption_trust import build_task_adopted_termination_intent,build_task_adopted_termination_receipt
from ailig.task_process_outcome import build_task_process_outcome
from ailig.validator import canonical_hash,validate_task_adopted_control_receipt,validate_task_process_adoption_evidence,validate_task_process_adoption_request,validate_task_process_identity,validate_task_running_receipt,validate_ticket_consumption

def _kernel():
 kernel=ctypes.WinDLL("kernel32",use_last_error=True);kernel.CloseHandle.argtypes=(wintypes.HANDLE,);kernel.TerminateProcess.argtypes=(wintypes.HANDLE,wintypes.UINT);kernel.WaitForSingleObject.argtypes=(wintypes.HANDLE,wintypes.DWORD);kernel.WaitForSingleObject.restype=wintypes.DWORD;return kernel

@dataclass
class AdoptedWindowsProcess:
 handle:int
 evidence:dict[str,Any]
 request:dict[str,Any]
 _closed:bool=False
 def close(self)->None:
  if not self._closed:_kernel().CloseHandle(self.handle);self._closed=True
 def terminate(self,exit_code:int=1)->None:
  if self._closed:raise RuntimeError("adopted process handle is closed")
  kernel=_kernel()
  if not kernel.TerminateProcess(self.handle,exit_code):raise OSError(ctypes.get_last_error(),"TerminateProcess failed")
 def terminate_outcome(self,receipt:dict[str,Any],control_receipt:dict[str,Any],termination_consumption:dict[str,Any],authorization_root,journals,adoption_journal,*,observed_elapsed_ms:int,exit_code:int=1)->dict[str,Any]:
  receipt=validate_task_running_receipt(receipt);control_receipt=validate_task_adopted_control_receipt(control_receipt);termination_consumption=validate_ticket_consumption(termination_consumption)
  if receipt["receipt_sha256"]!=self.request["running_receipt_sha256"] or receipt["process_identity_sha256"]!=self.evidence["process_identity_sha256"]:raise ValueError("adopted process outcome binding mismatch")
  if control_receipt["adoption_request_sha256"]!=self.request["adoption_request_sha256"] or control_receipt["adoption_evidence_sha256"]!=self.evidence["evidence_sha256"] or control_receipt["handle_instance_sha256"]!=self.evidence["handle_instance_sha256"] or control_receipt["process_identity_sha256"]!=self.evidence["process_identity_sha256"]:raise ValueError("adopted process control receipt binding mismatch")
  expected=(self.request["principal"],self.request["executor_id"],"task.process.terminate")
  actual=(termination_consumption["principal"],termination_consumption["namespace"],termination_consumption["capability"])
  if actual!=expected:raise ValueError("adopted process termination authorization mismatch")
  durable_path=Path(authorization_root)/"consumed-tickets"/f"{termination_consumption['ticket_sha256']}.json"
  try:durable=validate_ticket_consumption(json.loads(durable_path.read_text(encoding="utf-8")))
  except (OSError,json.JSONDecodeError,ValueError) as error:raise ValueError("durable process termination authorization is unavailable") from error
  if durable!=termination_consumption:raise ValueError("durable process termination authorization mismatch")
  adoption_journal.record_termination_intent(build_task_adopted_termination_intent(self.request,control_receipt,termination_consumption,exit_code))
  self.terminate(exit_code);kernel=_kernel()
  if kernel.WaitForSingleObject(self.handle,5000)!=0:raise TimeoutError("adopted process did not terminate")
  outcome=build_task_process_outcome(receipt,termination="cancelled",exit_code=exit_code,observed_elapsed_ms=observed_elapsed_ms);journals.record_outcome(outcome);adoption_journal.record_termination(build_task_adopted_termination_receipt(self.request,control_receipt,termination_consumption,outcome));return outcome
 def __enter__(self)->AdoptedWindowsProcess:return self
 def __exit__(self,*_)->None:self.close()

def adopt_windows_process(request:dict[str,Any],identity:dict[str,Any],journal=None)->AdoptedWindowsProcess:
 request=validate_task_process_adoption_request(request);identity=validate_task_process_identity(identity)
 if sys.platform!="win32" or identity["platform"]!="windows":raise RuntimeError("Windows process adoption is unavailable")
 if request["process_identity_sha256"]!=identity["identity_sha256"]:raise ValueError("process adoption identity binding mismatch")
 if journal is not None:journal.record_request(request)
 kernel=_kernel();kernel.OpenProcess.argtypes=(wintypes.DWORD,wintypes.BOOL,wintypes.DWORD);kernel.OpenProcess.restype=wintypes.HANDLE
 rights=0x0001|0x1000|0x100000;handle=kernel.OpenProcess(rights,False,identity["pid"])
 if not handle:raise ProcessLookupError(identity["pid"])
 try:
  token,executable=observe_windows_process_handle(handle)
  if token!=identity["start_token"] or canonical_hash(executable)!=identity["executable_sha256"]:raise RuntimeError("process identity changed after handle open")
  instance=canonical_hash({"adoption_request_sha256":request["adoption_request_sha256"],"process_identity_sha256":identity["identity_sha256"],"nonce":secrets.token_hex(32)})
  unsigned={"schema":"ailig.task-process-adoption-evidence/0.1","adoption_request_sha256":request["adoption_request_sha256"],"process_identity_sha256":identity["identity_sha256"],"platform":"windows","handle_instance_sha256":instance,"rights":["query","synchronize","terminate"],"identity_revalidated":True,"control_handle_opened":True,"adopted":True,"effect":True,"read_only":False}
  evidence=validate_task_process_adoption_evidence({**unsigned,"evidence_sha256":canonical_hash(unsigned)})
  if journal is not None:journal.record_evidence(evidence)
  return AdoptedWindowsProcess(handle,evidence,request)
 except BaseException:kernel.CloseHandle(handle);raise
