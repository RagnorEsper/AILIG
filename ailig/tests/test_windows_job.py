from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from ailig.windows_job import WindowsJob, WindowsJobLimits


class WindowsJobLimitTests(unittest.TestCase):
    def test_limits_are_finite_and_have_precise_scope(self):
        limits = WindowsJobLimits(96 * 1024 ** 2, 2, 5000)
        self.assertEqual(limits.max_active_processes, 2)
        self.assertFalse(hasattr(limits, "supports_hard_budget"))
        for field, value in (("max_commit_bytes", True), ("max_commit_bytes", 0),
                             ("max_active_processes", 0), ("max_active_processes", 4097),
                             ("max_user_cpu_ms", float("inf")), ("max_user_cpu_ms", 0)):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                WindowsJobLimits(**{**limits.__dict__, field: value})

    @unittest.skipIf(sys.platform == "win32", "non-Windows import contract")
    def test_non_windows_construction_fails_without_loading_a_windows_dll(self):
        with self.assertRaisesRegex(OSError, "Windows 10"):
            WindowsJob(WindowsJobLimits(96 * 1024 ** 2, 1, 1000))


@unittest.skipUnless(sys.platform == "win32", "Windows Job Objects backend only")
class WindowsJobTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ailig-windows-job-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.limits = WindowsJobLimits(96 * 1024 ** 2, 2, 5000)
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int32, ctypes.c_uint32]
        self.kernel.OpenProcess.restype = ctypes.c_void_p
        self.kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.kernel.WaitForSingleObject.restype = ctypes.c_uint32
        self.kernel.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.kernel.TerminateProcess.restype = ctypes.c_int32
        self.kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        self.kernel.CloseHandle.restype = ctypes.c_int32
        self.kernel.GetProcessIdOfThread.argtypes = [ctypes.c_void_p]
        self.kernel.GetProcessIdOfThread.restype = ctypes.c_uint32

    def wait_file(self, path, timeout=5):
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            try:
                text = path.read_text(encoding="utf-8")
                if text:
                    return text
            except (FileNotFoundError, PermissionError):
                pass
            time.sleep(0.01)
        self.fail(f"owned test process did not write {path.name}")

    def observe_process(self, pid):
        handle = self.kernel.OpenProcess(0x00100000 | 0x1000 | 1, False, pid)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        def cleanup():
            if self.kernel.WaitForSingleObject(handle, 0) == 258:
                self.kernel.TerminateProcess(handle, 1)
                self.kernel.WaitForSingleObject(handle, 5000)
            self.kernel.CloseHandle(handle)
        self.addCleanup(cleanup)
        return handle

    def test_atomic_membership_precedes_resume_and_exact_arguments_are_preserved(self):
        output = self.root / "argumentos e associação.json"
        script = ("import json,sys; from pathlib import Path; "
                  "Path(sys.argv[1]).write_text(json.dumps(sys.argv[2:]),encoding='utf-8')")
        arguments = ["espaço e ação", 'aspas " internas', "", "fim\\"]
        with WindowsJob(self.limits) as job:
            native_resume = job._api.ResumeThread
            observed = []
            def resume(thread):
                # The initial thread remains suspended when the kernel already
                # accounts for it in this exact job; no post-spawn assignment exists.
                observed.append(job.query()["active_processes"])
                return native_resume(thread)
            with patch.object(job._api, "ResumeThread", side_effect=resume):
                process = job.start_owned([sys.executable, "-c", script, str(output), *arguments])
            self.assertEqual(observed, [1])
            self.assertTrue(job.contains(process))
            self.assertEqual(process.wait(5), 0)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), arguments)
            evidence = job.query()
            self.assertEqual(evidence["max_commit_bytes"], self.limits.max_commit_bytes)
            self.assertTrue(evidence["kill_on_job_close"])

    def test_invalid_command_and_failed_preparation_never_spawn(self):
        with WindowsJob(self.limits) as job:
            with patch.object(job._api, "CreateProcessW", wraps=job._api.CreateProcessW) as spawn:
                for command in (["python", "-c", "pass"], [sys.executable, "bad\0argument"], "python"):
                    with self.subTest(command=command), self.assertRaises(ValueError):
                        job.start_owned(command)
                def fail(*_args):
                    ctypes.set_last_error(87)
                    return 0
                with patch.object(job._api, "UpdateProcThreadAttribute", side_effect=fail):
                    with self.assertRaises(OSError):
                        job.start_owned([sys.executable, "-c", "pass"])
                spawn.assert_not_called()
            self.assertEqual(job.query()["total_processes"], 0)

    def test_failed_limit_configuration_closes_job_before_any_spawn(self):
        from ailig.windows_job import _load_api
        api = _load_api()
        def fail(*_args):
            ctypes.set_last_error(87)
            return 0
        with patch.object(api, "SetInformationJobObject", side_effect=fail), \
                patch.object(api, "CloseHandle", wraps=api.CloseHandle) as close, \
                patch.object(api, "CreateProcessW", wraps=api.CreateProcessW) as spawn:
            with self.assertRaises(OSError):
                WindowsJob(self.limits)
            close.assert_called_once()
            spawn.assert_not_called()

    def test_failed_resume_terminates_only_the_new_suspended_process(self):
        forbidden = self.root / "must-not-run"
        script = f"from pathlib import Path; Path({str(forbidden)!r}).write_text('ran')"
        with WindowsJob(self.limits) as job:
            keeper = job.start_owned([sys.executable, "-c", "import time; time.sleep(30)"])
            suspended_handles = []
            def fail(thread):
                suspended_handles.append(self.observe_process(self.kernel.GetProcessIdOfThread(thread)))
                ctypes.set_last_error(87)
                return 0xFFFFFFFF
            with patch.object(job._api, "ResumeThread", side_effect=fail):
                with self.assertRaises(OSError):
                    job.start_owned([sys.executable, "-c", script])
            self.assertFalse(forbidden.exists())
            self.assertIsNone(keeper.poll())
            self.assertEqual(len(suspended_handles), 1)
            self.assertEqual(self.kernel.WaitForSingleObject(suspended_handles[0], 3000), 0)

    def test_active_process_limit_blocks_a_descendant(self):
        result = self.root / "spawn-result"
        forbidden = self.root / "descendant-ran"
        script = """
import subprocess,sys
from pathlib import Path
try:
    p=subprocess.Popen([sys.executable,'-c',sys.argv[2]],creationflags=subprocess.CREATE_NO_WINDOW)
    code=p.wait(timeout=2)
    result='terminated:'+str(code)
except OSError:
    result='blocked'
Path(sys.argv[1]).write_text(result,encoding='utf-8')
"""
        descendant = f"from pathlib import Path; Path({str(forbidden)!r}).write_text('ran')"
        with WindowsJob(WindowsJobLimits(96 * 1024 ** 2, 1, 5000)) as job:
            process = job.start_owned([sys.executable, "-c", script, str(result), descendant])
            self.assertEqual(process.wait(5), 0)
            self.assertFalse(forbidden.exists())
            self.assertTrue(result.read_text(encoding="utf-8").startswith(("blocked", "terminated:")))

    def test_oversized_commit_is_rejected_without_allocating_it(self):
        result = self.root / "memory-result"
        script = """
from pathlib import Path
import sys
try:
    allowed=bytearray(32*1024*1024)
    block=bytearray(256*1024*1024)
    result='unexpected-allocation'
except MemoryError:
    result='memory-blocked'
Path(sys.argv[1]).write_text(result,encoding='utf-8')
"""
        with WindowsJob(self.limits) as job:
            process = job.start_owned([sys.executable, "-c", script, str(result)])
            self.assertEqual(process.wait(5), 0)
            self.assertEqual(result.read_text(encoding="utf-8"), "memory-blocked")
            self.assertEqual(job.query()["max_commit_bytes"], self.limits.max_commit_bytes)

    def test_user_cpu_limit_terminates_busy_process(self):
        with WindowsJob(WindowsJobLimits(96 * 1024 ** 2, 1, 200)) as job:
            process = job.start_owned([sys.executable, "-c", "while True: pass"])
            self.assertNotEqual(process.wait(8), 0)
            self.assertGreaterEqual(job.query()["total_user_cpu_ms"], 200)

    def test_wait_does_not_block_termination_and_outside_process_survives(self):
        outside = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.addCleanup(lambda: outside.wait(timeout=5))
        self.addCleanup(lambda: outside.terminate() if outside.poll() is None else None)
        with WindowsJob(self.limits) as job:
            process = job.start_owned([sys.executable, "-c", "import time; time.sleep(30)"])
            self.assertIsNone(process.poll())
            with self.assertRaises(TimeoutError):
                process.wait(0)
            for timeout in (True, -1, float("inf"), float("nan")):
                with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                    process.wait(timeout)
            results = []
            entered_wait = threading.Event()
            native_wait = job._api.WaitForSingleObject
            def observe_wait(handle, timeout):
                if timeout == 0xFFFFFFFF:
                    entered_wait.set()
                return native_wait(handle, timeout)
            with patch.object(job._api, "WaitForSingleObject", side_effect=observe_wait):
                waiting = threading.Thread(target=lambda: results.append(process.wait()), daemon=True)
                waiting.start()
                self.assertTrue(entered_wait.wait(2))
                job.terminate(42)
                waiting.join(3)
            self.assertFalse(waiting.is_alive())
            self.assertEqual(results, [42])
            self.assertIsNone(outside.poll())

    def test_close_kills_owned_parent_and_descendant(self):
        result = self.root / "child-pid"
        script = """
import subprocess,sys,time
from pathlib import Path
p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'],creationflags=subprocess.CREATE_NO_WINDOW)
Path(sys.argv[1]).write_text(str(p.pid),encoding='utf-8')
time.sleep(30)
"""
        job = WindowsJob(self.limits)
        self.addCleanup(job.close)
        parent = job.start_owned([sys.executable, "-c", script, str(result)])
        child_pid = int(self.wait_file(result))
        parent_handle, child_handle = self.observe_process(parent.pid), self.observe_process(child_pid)
        # Windows can account for console-host helpers in addition to these two
        # explicit processes. Verify the handles of our parent and child below.
        self.assertGreaterEqual(job.query()["active_processes"], 2)
        job.close()
        self.assertEqual(self.kernel.WaitForSingleObject(parent_handle, 3000), 0)
        self.assertEqual(self.kernel.WaitForSingleObject(child_handle, 3000), 0)
        job.close()
        with self.assertRaisesRegex(ValueError, "closed"):
            job.start_owned([sys.executable, "-c", "pass"])

    def test_owner_crash_closes_last_job_handle_and_kills_child(self):
        result, gate = self.root / "orphan-pid", self.root / "owner-exit"
        script = """
import os,sys,time
from pathlib import Path
from ailig.windows_job import WindowsJob,WindowsJobLimits
job=WindowsJob(WindowsJobLimits(96*1024**2,1,5000))
p=job.start_owned([sys.executable,'-c','import time; time.sleep(30)'])
Path(sys.argv[1]).write_text(str(p.pid),encoding='utf-8')
deadline=time.monotonic()+5
while not Path(sys.argv[2]).exists() and time.monotonic()<deadline:
    time.sleep(0.01)
os._exit(0)
"""
        owner = subprocess.Popen([sys.executable, "-c", script, str(result), str(gate)],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.addCleanup(lambda: owner.wait(timeout=5))
        self.addCleanup(lambda: owner.terminate() if owner.poll() is None else None)
        child_handle = self.observe_process(int(self.wait_file(result)))
        gate.write_text("exit", encoding="utf-8")
        self.assertEqual(owner.wait(5), 0)
        self.assertEqual(self.kernel.WaitForSingleObject(child_handle, 3000), 0)


if __name__ == "__main__":
    unittest.main()
