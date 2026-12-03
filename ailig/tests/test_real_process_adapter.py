from __future__ import annotations
import subprocess,sys,tempfile,threading,unittest
from unittest.mock import patch
from pathlib import Path
import ailig.tests.test_mutation_recovery_simulation_attestation as crypto
import ailig.tests.test_task_start_request as fixtures
from ailig.real_process_adapter import ProcessDeadlineWatchdog,RealProcessAdapter
from ailig.task_backend_trust import build_task_backend_trust_policy
from ailig.task_running_journals import TaskRunningJournals
from ailig.task_start_request import build_task_start_request
from ailig.validator import canonical_bytes,canonical_hash
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
PUBLIC="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
def signer(message:bytes)->bytes:
 public,signature=crypto.sign(message)
 if public.hex()!=PUBLIC:raise AssertionError("test key mismatch")
 return signature
class RealProcessAdapterTests(unittest.TestCase):
 def artifacts(self):
  claim,inventory,consumption=fixtures.TaskStartRequestTests().artifacts();return claim,build_task_start_request(claim,inventory,consumption)
 def test_real_process_produces_and_persists_trusted_running_chain(self):
  claim,request=self.artifacts();command=(sys.executable,"-c","import time; time.sleep(30)")
  policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
  with tempfile.TemporaryDirectory(prefix="ailig-real-process-") as root:
   journal=TaskRunningJournals(root);running=adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
   try:
    self.assertIsNone(running.process.poll());self.assertEqual(("running",True),(running.receipt["state"],running.receipt["trusted"]));self.assertEqual(running.identity["identity_sha256"],running.evidence["process_identity_sha256"])
    recovered=journal.recover();self.assertEqual(("running",running.receipt["receipt_sha256"]),(recovered[0]["status"],recovered[0]["receipt"]["receipt_sha256"]))
    paths=[]
    for name,value in (("request",request),("claim",claim),("attestation",running.attestation),("evaluation",running.evaluation)):
     path=Path(root)/f"{name}.json";path.write_bytes(canonical_bytes(value));paths.append(path)
    checked=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-trusted-task-running-receipt",*[str(path) for path in paths]],check=True,capture_output=True)
    self.assertEqual(canonical_bytes(running.receipt),checked.stdout.strip())
    outcome=running.cancel_outcome(observed_elapsed_ms=80);self.assertEqual("cancelled",outcome["termination"]);self.assertEqual("cancelled",journal.recover()[0]["status"])
   finally:
    if running.process.poll() is None:running.stop()
   self.assertIsNotNone(running.process.returncode)
 def test_untrusted_key_and_unlisted_command_fail_closed(self):
  claim,request=self.artifacts();command=(sys.executable,"-c","import time; time.sleep(30)");journal_root=tempfile.TemporaryDirectory(prefix="ailig-real-process-denied-")
  self.addCleanup(journal_root.cleanup);journal=TaskRunningJournals(journal_root.name)
  adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
  with self.assertRaisesRegex(ValueError,"not allowlisted"):adapter.start(request,claim,build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC]),journal,(sys.executable,"-c","pass"),started_elapsed_ms=20)
  with self.assertRaisesRegex(ValueError,"matching trusted"):adapter.start(request,claim,build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=["0"*64]),journal,command,started_elapsed_ms=20)

 def test_invalid_preflight_never_starts_or_records_a_process(self):
  claim,request=self.artifacts();command=(sys.executable,"-c","import time; time.sleep(30)")
  policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  wrong_request={**request,"claim_sha256":"2"*64}
  wrong_request["request_sha256"]=canonical_hash({key:value for key,value in wrong_request.items() if key!="request_sha256"})
  attempts=[
   (wrong_request,policy,"1"*64,signer,20),
   (request,policy,"1"*64,signer,claim["lease_deadline_ms"]),
   (request,policy,"1"*64,signer,claim["claimed_elapsed_ms"]-1),
   (request,policy,"1"*64,signer,True),
   (request,policy,"invalid",signer,20),
   (request,build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=["0"*64]),"1"*64,signer,20),
   (request,policy,"1"*64,lambda _:b"\0"*64,20),
   (request,policy,"1"*64,lambda _:"not bytes",20),
  ]
  for index,(current_request,current_policy,backend,current_signer,elapsed) in enumerate(attempts):
   with self.subTest(index=index),tempfile.TemporaryDirectory(prefix="ailig-preflight-") as root:
    journal=TaskRunningJournals(root)
    adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256=backend,public_key=PUBLIC,signer=current_signer,allowed_argv=[command])
    with patch("ailig.real_process_adapter.subprocess.Popen") as create:
     with self.assertRaises((ValueError,TypeError)):adapter.start(current_request,claim,current_policy,journal,command,started_elapsed_ms=elapsed)
     create.assert_not_called()
    self.assertEqual([],journal.recover())

 def test_replayed_request_does_not_start_a_second_process(self):
  claim,request=self.artifacts();command=(sys.executable,"-c","import time; time.sleep(30)")
  policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
  with tempfile.TemporaryDirectory(prefix="ailig-process-replay-") as root:
   journal=TaskRunningJournals(root);running=adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
   try:
    with patch("ailig.real_process_adapter.subprocess.Popen") as create:
     with self.assertRaisesRegex(ValueError,"already recorded"):adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
     create.assert_not_called()
    self.assertEqual(running.identity,journal.recover()[0]["identity"])
   finally:running.cancel_outcome(observed_elapsed_ms=80)

 def test_watchdog_interrupts_concurrent_waiters_and_publishes_one_outcome(self):
  claim,request=self.artifacts();command=(sys.executable,"-c","import time; time.sleep(30)")
  policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
  with tempfile.TemporaryDirectory(prefix="ailig-concurrent-wait-") as root:
   journal=TaskRunningJournals(root);running=adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
   started=[threading.Event(),threading.Event()];outcomes=[];errors=[];workers=[]
   original_wait=running.process.wait
   def observed_wait(*args,**kwargs):
    name=threading.current_thread().name
    if name.startswith("test-process-waiter-"):started[int(name.rsplit("-",1)[1])].set()
    return original_wait(*args,**kwargs)
   def collect():
    try:outcomes.append(running.wait_outcome(observed_elapsed_ms=80))
    except BaseException as error:errors.append(error)
   try:
    with patch.object(running.process,"wait",side_effect=observed_wait):
     for index in range(2):
      worker=threading.Thread(target=collect,name=f"test-process-waiter-{index}",daemon=True);workers.append(worker);worker.start()
     self.assertTrue(all(event.wait(2) for event in started),"ordinary process waits did not begin")
     deadline=ProcessDeadlineWatchdog(running,delay_seconds=0.01,observed_elapsed_ms=80).start().wait(timeout=3)
     for worker in workers:worker.join(2)
     self.assertFalse(any(worker.is_alive() for worker in workers))
     self.assertEqual([],errors)
     self.assertEqual("deadline",deadline["termination"])
     self.assertEqual([deadline,deadline],outcomes)
     self.assertEqual(deadline,running.cancel_outcome(observed_elapsed_ms=90))
     self.assertEqual(1,len(list(journal.outcomes.glob("*.json"))))
     self.assertEqual(deadline,journal.recover()[0]["outcome"])
   finally:
    if running.process.poll() is None:running.stop()
    for worker in workers:worker.join(2)

 def test_cancel_observes_natural_zero_exit_as_completed(self):
  claim,request=self.artifacts()
  with tempfile.TemporaryDirectory(prefix="ailig-process-natural-") as root:
   done=Path(root)/"finish"
   source="import pathlib,time\np=pathlib.Path("+repr(str(done))+")\nwhile not p.exists(): time.sleep(0.01)"
   command=(sys.executable,"-c",source)
   policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
   adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
   journal=TaskRunningJournals(Path(root)/"journal");running=adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
   try:
    done.write_text("finish",encoding="utf-8");self.assertEqual(0,running.process.wait(timeout=3))
    outcome=running.cancel_outcome(observed_elapsed_ms=80,deadline=True)
    self.assertEqual(("completed",False,False),(outcome["termination"],outcome["deadline_exceeded"],outcome["cancelled"]))
    self.assertEqual(outcome,running.wait_outcome(observed_elapsed_ms=90))
   finally:
    if running.process.poll() is None:running.stop()

 def test_journal_failure_before_dispatch_creates_no_process(self):
  claim,request=self.artifacts();command=(sys.executable,"-c","import time; time.sleep(30)")
  policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
  with tempfile.TemporaryDirectory(prefix="ailig-request-failure-") as root:
   journal=TaskRunningJournals(root)
   with patch.object(journal,"record_request",side_effect=OSError("journal unavailable")),patch("ailig.real_process_adapter.subprocess.Popen") as create:
    with self.assertRaisesRegex(OSError,"journal unavailable"):adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
    create.assert_not_called()

 def test_journal_failure_after_dispatch_stops_child_and_preserves_request(self):
  claim,request=self.artifacts();command=(sys.executable,"-c","import time; time.sleep(30)")
  policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
  processes=[];original_popen=subprocess.Popen
  def remember_process(*args,**kwargs):
   process=original_popen(*args,**kwargs);processes.append(process);return process
  with tempfile.TemporaryDirectory(prefix="ailig-identity-failure-") as root:
   journal=TaskRunningJournals(root)
   try:
    with patch.object(journal,"record_identity",side_effect=OSError("identity journal unavailable")),patch("ailig.real_process_adapter.subprocess.Popen",side_effect=remember_process):
     with self.assertRaisesRegex(OSError,"identity journal unavailable"):adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
    self.assertEqual(1,len(processes));self.assertIsNotNone(processes[0].poll())
    self.assertEqual("requested",journal.recover()[0]["status"])
    with patch("ailig.real_process_adapter.subprocess.Popen") as create:
     with self.assertRaisesRegex(ValueError,"already recorded"):adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
     create.assert_not_called()
   finally:
    for process in processes:
     if process.poll() is None:process.kill();process.wait(timeout=3)

 def test_invalid_cancellation_arguments_do_not_stop_a_running_process(self):
  claim,request=self.artifacts();command=(sys.executable,"-c","import time; time.sleep(30)")
  policy=build_task_backend_trust_policy(policy_id="backend.test",executor_id="executor.local",trusted_public_keys=[PUBLIC])
  adapter=RealProcessAdapter(executor_id="executor.local",backend_instance_sha256="1"*64,public_key=PUBLIC,signer=signer,allowed_argv=[command])
  with tempfile.TemporaryDirectory(prefix="ailig-invalid-cancel-") as root:
   journal=TaskRunningJournals(root);running=adapter.start(request,claim,policy,journal,command,started_elapsed_ms=20)
   try:
    for elapsed in (-1,True,604800001):
     with self.subTest(elapsed=elapsed),patch.object(running,"stop") as stop:
      with self.assertRaises(ValueError):running.cancel_outcome(observed_elapsed_ms=elapsed)
      stop.assert_not_called()
    for deadline in ("false",0,1,None):
     with self.subTest(deadline=deadline),patch.object(running,"stop") as stop:
      with self.assertRaises(ValueError):running.cancel_outcome(observed_elapsed_ms=80,deadline=deadline)
      stop.assert_not_called()
    for timeout in (0,True,float("nan"),float("inf"),1e308):
     with self.subTest(timeout=timeout),self.assertRaises(ValueError):running.stop(timeout=timeout)
    for timeout in (-1,True,float("nan"),float("inf"),1e308):
     with self.subTest(wait_timeout=timeout),patch.object(running.process,"wait") as wait:
      with self.assertRaises(ValueError):running.wait_outcome(observed_elapsed_ms=80,timeout=timeout)
      wait.assert_not_called()
    for delay in (-1,True,float("nan"),float("inf"),1e308):
     with self.subTest(delay=delay),patch("ailig.real_process_adapter.threading.Thread") as thread:
      with self.assertRaises(ValueError):ProcessDeadlineWatchdog(running,delay_seconds=delay,observed_elapsed_ms=80)
      thread.assert_not_called()
    self.assertIsNone(running.process.poll());self.assertEqual([],list(journal.outcomes.glob("*.json")))
   finally:running.cancel_outcome(observed_elapsed_ms=80)
