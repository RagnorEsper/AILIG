"""Experimental fail-closed adapter from an authorized task request to a real process."""
from __future__ import annotations
import secrets,shutil,subprocess,threading
from dataclasses import dataclass,field
from typing import Callable,Sequence
from ailig.ed25519 import verify as verify_ed25519
from ailig.process_identity import observe_task_process_identity
from ailig.task_backend_attestation import build_task_backend_start_attestation
from ailig.task_backend_trust import evaluate_task_backend_attestation
from ailig.task_process_outcome import build_task_process_outcome
from ailig.task_running import build_task_backend_start_evidence,build_trusted_task_running_receipt
from ailig.task_running_journals import TaskRunningJournals
from ailig.validator import canonical_bytes,canonical_hash,validate_task_backend_trust_policy,validate_task_queue_claim,validate_task_start_request

Signer=Callable[[bytes],bytes]

def _close_owned_group(process)->None:
 close=getattr(process,"close_owned_group",None)
 if close is not None:close()

def _outcome_exit_code(code:int)->int:
 # Windows exposes a DWORD; the portable outcome contract uses signed i32.
 return code-2**32 if 2**31<=code<=2**32-1 else code

def _validate_observation_time(value:int)->None:
 if isinstance(value,bool) or not isinstance(value,int) or not 0<=value<=604800000:raise ValueError("process observation time out of range")

@dataclass
class RunningProcess:
 process:subprocess.Popen[bytes]
 request:dict
 evidence:dict
 attestation:dict
 evaluation:dict
 receipt:dict
 journals:TaskRunningJournals
 identity:dict
 _terminal_lock:threading.Lock=field(default_factory=threading.Lock,repr=False)
 _outcome:dict|None=field(default=None,init=False,repr=False)
 def stop(self,timeout:float=5.0)->int:
  if isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not 0<timeout<=604800:raise ValueError("process stop timeout must be finite and between zero and seven days")
  if self.process.poll() is None:
   self.process.terminate()
   try:self.process.wait(timeout=timeout)
   except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=timeout)
  code=_outcome_exit_code(int(self.process.returncode))
  _close_owned_group(self.process)
  return code
 def wait_outcome(self,*,observed_elapsed_ms:int,timeout:float|None=None)->dict:
  with self._terminal_lock:
   if self._outcome is not None:return self._outcome
  _validate_observation_time(observed_elapsed_ms)
  if timeout is not None and (isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not 0<=timeout<=604800):raise ValueError("process wait timeout must be finite and within seven days")
  # Waiting for the OS must not hold the publication lock: the independent
  # watchdog needs that lock to stop a process whose ordinary waiter is blocked.
  code=_outcome_exit_code(int(self.process.wait(timeout=timeout)))
  _close_owned_group(self.process)
  with self._terminal_lock:
   if self._outcome is not None:return self._outcome
   termination="completed" if code==0 else "failed"
   outcome=build_task_process_outcome(self.receipt,termination=termination,exit_code=code,observed_elapsed_ms=observed_elapsed_ms);self.journals.record_outcome(outcome);self._outcome=outcome;return outcome
 def cancel_outcome(self,*,observed_elapsed_ms:int,deadline:bool=False,timeout:float=5.0)->dict:
  with self._terminal_lock:
   if self._outcome is not None:return self._outcome
   _validate_observation_time(observed_elapsed_ms)
   if not isinstance(deadline,bool):raise ValueError("deadline flag must be boolean")
   running=self.process.poll() is None
   code=self.stop(timeout)
   # An already completed process is an observation, not a successful cancel.
   # A natural zero exit can also race with terminate; the outcome contract
   # reserves zero for completed and must not publish an impossible cancellation.
   termination=("deadline" if deadline else "cancelled") if running and code!=0 else ("completed" if code==0 else "failed")
   outcome=build_task_process_outcome(self.receipt,termination=termination,exit_code=code,observed_elapsed_ms=observed_elapsed_ms);self.journals.record_outcome(outcome);self._outcome=outcome;return outcome

class ProcessDeadlineWatchdog:
 def __init__(self,running:RunningProcess,*,delay_seconds:float,observed_elapsed_ms:int):
  if isinstance(delay_seconds,bool) or not isinstance(delay_seconds,(int,float)) or not 0<=delay_seconds<=604800:raise ValueError("watchdog delay must be finite and within seven days")
  _validate_observation_time(observed_elapsed_ms)
  self.running=running;self.delay_seconds=delay_seconds;self.observed_elapsed_ms=observed_elapsed_ms;self.outcome:dict|None=None;self.error:BaseException|None=None;self._done=threading.Event();self._thread=threading.Thread(target=self._enforce,name="ailig-process-watchdog",daemon=True)
 def _enforce(self)->None:
  try:
   if not self._done.wait(self.delay_seconds):self.outcome=self.running.cancel_outcome(observed_elapsed_ms=self.observed_elapsed_ms,deadline=True)
  except BaseException as error:self.error=error
  finally:self._done.set()
 def start(self)->ProcessDeadlineWatchdog:
  self._thread.start();return self
 def wait(self,timeout:float|None=None)->dict:
  if not self._done.wait(timeout):raise TimeoutError("process watchdog did not finish")
  if self.error is not None:raise self.error
  if self.outcome is None:raise RuntimeError("process watchdog was disarmed")
  return self.outcome
 def disarm(self)->None:self._done.set()

class RealProcessAdapter:
 supports_hard_budget=False
 def _spawn(self,argv:Sequence[str]):
  return subprocess.Popen(list(argv),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,shell=False)
 def __init__(self,*,executor_id:str,backend_instance_sha256:str,public_key:str,signer:Signer,allowed_argv:Sequence[Sequence[str]]):
  self.executor_id=executor_id;self.backend_instance_sha256=backend_instance_sha256;self.public_key=public_key;self.signer=signer
  self.allowed_argv={tuple(command) for command in allowed_argv}
  if not self.allowed_argv or any(not command or any(not isinstance(part,str) or not part for part in command) for command in self.allowed_argv):raise ValueError("allowed argv must contain non-empty exact commands")
 def start(self,request:dict,claim:dict,policy:dict,journals:TaskRunningJournals,argv:Sequence[str],*,started_elapsed_ms:int)->RunningProcess:
  request=validate_task_start_request(request);claim=validate_task_queue_claim(claim);policy=validate_task_backend_trust_policy(policy);command=tuple(argv)
  if command not in self.allowed_argv:raise ValueError("process command is not allowlisted")
  if request["executor_id"]!=self.executor_id or claim["executor_id"]!=self.executor_id or policy["executor_id"]!=self.executor_id:raise ValueError("process adapter executor binding mismatch")
  if request["claim_sha256"]!=claim["claim_sha256"]:raise ValueError("backend start evidence request binding mismatch")
  if isinstance(started_elapsed_ms,bool) or not isinstance(started_elapsed_ms,int) or not claim["claimed_elapsed_ms"]<=started_elapsed_ms<claim["lease_deadline_ms"]:raise ValueError("backend start observation outside claim lease")
  if self.public_key not in policy["trusted_public_keys"]:raise ValueError("trusted running receipt requires matching trusted evaluation")
  if not isinstance(self.backend_instance_sha256,str) or len(self.backend_instance_sha256)!=64 or any(character not in "0123456789abcdef" for character in self.backend_instance_sha256):raise ValueError("invalid process backend instance identity")
  executable=shutil.which(command[0])
  if executable is None:raise ValueError("allowlisted process executable is unavailable")
  # Prove the configured signer controls the trusted key before creating a
  # process. This domain-separated challenge is not running evidence and is
  # never entered in its journal. Actual observation is still signed below.
  challenge=canonical_bytes({"domain":"ailig.process-start-preflight/0.1","request_sha256":request["request_sha256"],"claim_sha256":claim["claim_sha256"],"backend_instance_sha256":self.backend_instance_sha256,"nonce":secrets.token_hex(32)})
  signature=self.signer(challenge)
  if not isinstance(signature,bytes):raise TypeError("backend signer must return signature bytes")
  if not verify_ed25519(bytes.fromhex(self.public_key),challenge,signature):raise ValueError("backend signer preflight verification failed")
  # The durable create is the single-use dispatch claim. A replay must be
  # reconciled by its existing journal; it must never start another process.
  if not journals.record_request(request):raise ValueError("task start request already recorded; reconcile before retry")
  nonce=secrets.token_hex(32);control=secrets.token_hex(32)
  process=self._spawn([executable,*command[1:]])
  try:
   if process.poll() is not None:raise RuntimeError("process exited before running observation")
   identity=observe_task_process_identity(process.pid,nonce);journals.record_identity(request["request_sha256"],identity)
   observation=canonical_hash({"pid":process.pid,"process_identity_sha256":identity["identity_sha256"],"control_channel_sha256":control,"exit_observed":False})
   evidence=build_task_backend_start_evidence(request,claim,backend_instance_sha256=self.backend_instance_sha256,process_identity_sha256=identity["identity_sha256"],control_channel_sha256=control,observation_sha256=observation,started_elapsed_ms=started_elapsed_ms)
   journals.record_evidence(evidence)
   signed={"schema":"ailig.task-backend-start-attestation/0.1","evidence":evidence,"algorithm":"ed25519","public_key":self.public_key,"read_only":True}
   signature=self.signer(canonical_bytes(signed))
   if not isinstance(signature,bytes):raise TypeError("backend signer must return signature bytes")
   attestation=build_task_backend_start_attestation(evidence,self.public_key,signature.hex());journals.record_attestation(attestation)
   evaluation=evaluate_task_backend_attestation(policy,attestation);journals.record_evaluation(evaluation)
   receipt=build_trusted_task_running_receipt(request,claim,attestation,evaluation);journals.record_receipt(receipt)
   if process.poll() is not None:raise RuntimeError("process exited before trusted running publication")
   return RunningProcess(process,request,evidence,attestation,evaluation,receipt,journals,identity)
  except BaseException:
   try:
    if process.poll() is None:
     process.terminate()
     try:process.wait(timeout=2)
     except subprocess.TimeoutExpired:process.kill();process.wait(timeout=2)
   finally:_close_owned_group(process)
   raise
