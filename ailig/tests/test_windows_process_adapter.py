import ctypes
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from ailig.tests import test_real_process_adapter as helpers
from ailig.real_process_adapter import ProcessDeadlineWatchdog
from ailig.task_backend_trust import build_task_backend_trust_policy
from ailig.task_running_journals import TaskRunningJournals
from ailig.windows_job import WindowsJobLimits
from ailig.windows_process_adapter import WindowsJobProcessAdapter
from ailig.resource_budget import build_resource_budget


@unittest.skipUnless(os.name=='nt','Windows Job integration')
class WindowsProcessAdapterTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='ailig-job-adapter-')
        self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        self.claim,self.request=helpers.RealProcessAdapterTests().artifacts()
        self.policy=build_task_backend_trust_policy(policy_id='backend.test',executor_id='executor.local',trusted_public_keys=[helpers.PUBLIC])
        self.journals=TaskRunningJournals(self.root/'journals')
        self.kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        self.kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int32,ctypes.c_uint32]
        self.kernel.OpenProcess.restype=ctypes.c_void_p
        self.kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32]
        self.kernel.CloseHandle.argtypes=[ctypes.c_void_p]

    def adapter(self,command):
        return WindowsJobProcessAdapter(job_limits=WindowsJobLimits(512*1024**2,4,5000),executor_id='executor.local',backend_instance_sha256='1'*64,public_key=helpers.PUBLIC,signer=helpers.signer,allowed_argv=[command])

    def start(self,command):
        running=self.adapter(command).start(self.request,self.claim,self.policy,self.journals,command,started_elapsed_ms=20)
        self.addCleanup(lambda:running.stop() if running.process.poll() is None else None)
        return running

    def child_command(self,root_sleep):
        path=self.root/'child.pid'
        code="import subprocess,sys,time;from pathlib import Path;p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);Path(sys.argv[1]).write_text(str(p.pid));time.sleep(float(sys.argv[2]))"
        return (sys.executable,'-c',code,str(path),str(root_sleep)),path

    def child_handle(self,path):
        deadline=time.monotonic()+5
        while not path.exists() and time.monotonic()<deadline:time.sleep(.02)
        self.assertTrue(path.exists(),'child did not publish its owned PID')
        handle=self.kernel.OpenProcess(0x100000,False,int(path.read_text()))
        self.assertTrue(handle)
        self.addCleanup(lambda:self.kernel.CloseHandle(handle))
        return handle

    def test_cancel_kills_owned_descendants_and_preserves_trusted_chain(self):
        command,path=self.child_command(60);running=self.start(command)
        handle=self.child_handle(path)
        observed=running.process.resource_observation()
        self.assertGreaterEqual(observed['active_processes'],2)
        self.assertFalse(self.adapter(command).supports_hard_budget)
        outcome=running.cancel_outcome(observed_elapsed_ms=80)
        self.assertEqual('cancelled',outcome['termination'])
        self.assertEqual(0,self.kernel.WaitForSingleObject(handle,3000))
        self.assertEqual(outcome,running.wait_outcome(observed_elapsed_ms=90))
        self.assertIsNotNone(self.journals.recover()[0]['receipt'])

    def test_natural_root_exit_also_closes_its_child_group(self):
        command,path=self.child_command(60)
        finish=self.root/'finish'
        code=command[2].replace('time.sleep(float(sys.argv[2]))',"exec('while not Path(sys.argv[2]).exists(): time.sleep(.01)')")
        command=(*command[:2],code,str(path),str(finish))
        running=self.start(command)
        handle=self.child_handle(path)
        finish.write_text('finish',encoding='utf-8')
        outcome=running.wait_outcome(observed_elapsed_ms=80,timeout=4)
        self.assertEqual('completed',outcome['termination'])
        self.assertEqual(0,self.kernel.WaitForSingleObject(handle,3000))
        self.assertEqual(0,running.process.wait(timeout=0))

    def test_watchdog_can_interrupt_waiter_with_single_terminal_result(self):
        command=(sys.executable,'-c','import time;time.sleep(60)');running=self.start(command)
        outcomes=[];errors=[];waiting=threading.Event()
        original=running.process.wait
        def wait(timeout=None):
            if threading.current_thread().name=='job-waiter':waiting.set()
            return original(timeout)
        def collect():
            try:outcomes.append(running.wait_outcome(observed_elapsed_ms=80))
            except BaseException as error:errors.append(error)
        with patch.object(running.process,'wait',side_effect=wait):
            thread=threading.Thread(target=collect,name='job-waiter');thread.start()
            self.assertTrue(waiting.wait(2))
            watchdog=ProcessDeadlineWatchdog(running,delay_seconds=.05,observed_elapsed_ms=80).start()
            outcome=watchdog.wait(4);thread.join(4)
        self.assertFalse(thread.is_alive());self.assertEqual([],errors)
        self.assertEqual([outcome],outcomes)
        self.assertEqual('deadline',outcome['termination'])

    def test_unsigned_windows_exit_status_is_encoded_as_portable_i32(self):
        finish=self.root/'finish-negative'
        code="import sys,time;from pathlib import Path;exec('while not Path(sys.argv[1]).exists(): time.sleep(.01)');sys.exit(-1)"
        command=(sys.executable,'-c',code,str(finish))
        running=self.start(command);finish.write_text('finish',encoding='utf-8')
        outcome=running.wait_outcome(observed_elapsed_ms=80,timeout=4)
        self.assertEqual(('failed',-1),(outcome['termination'],outcome['exit_code']))

    def test_preflight_and_journal_failure_never_create_a_job(self):
        command=(sys.executable,'-c','import time;time.sleep(60)');adapter=self.adapter(command)
        with patch.object(self.journals,'record_request',side_effect=OSError('journal unavailable')),patch('ailig.windows_process_adapter.WindowsJob') as create:
            with self.assertRaises(OSError):adapter.start(self.request,self.claim,self.policy,self.journals,command,started_elapsed_ms=20)
            create.assert_not_called()

    def test_full_hard_budget_is_rejected_before_journal_or_os_effect(self):
        command=(sys.executable,'-c','import time;time.sleep(60)');adapter=self.adapter(command)
        budget=build_resource_budget(max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1024**2,max_read_bytes=1024,max_write_bytes=1024,max_output_bytes=1024,max_processes=1)
        with patch('ailig.windows_process_adapter.WindowsJob') as create:
            with self.assertRaisesRegex(ValueError,'cannot enforce'):
                adapter.start(self.request,self.claim,self.policy,self.journals,command,started_elapsed_ms=20,resource_budget=budget)
            create.assert_not_called()
        self.assertEqual([],self.journals.recover())

    def test_failure_after_spawn_closes_group_and_process_handles(self):
        command=(sys.executable,'-c','import time;time.sleep(60)');adapter=self.adapter(command)
        spawned=[];original=adapter._spawn
        def spawn(argv):
            process=original(argv);spawned.append(process);return process
        with patch.object(adapter,'_spawn',side_effect=spawn),patch.object(self.journals,'record_identity',side_effect=OSError('identity unavailable')):
            with self.assertRaises(OSError):adapter.start(self.request,self.claim,self.policy,self.journals,command,started_elapsed_ms=20)
        self.assertEqual(1,len(spawned));self.assertIsNotNone(spawned[0].poll())
        with self.assertRaises(ValueError):spawned[0].resource_observation()


if __name__=='__main__':unittest.main()
