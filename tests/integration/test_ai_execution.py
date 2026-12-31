import os
from pathlib import Path
import threading
import time
import unittest

from ailig_ai_sdk import Budget, Executor

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "ailig/validator-rs/target/debug"
SUFFIX = ".exe" if os.name == "nt" else ""
RUNNER = os.environ.get("AILIG_RUNNER_BIN", str(TARGET / ("ailig-ai-runner" + SUFFIX)))
FIXTURE = os.environ.get("AILIG_SLOW_BIN", str(TARGET / "examples" / ("sdk_supervisor_fixture" + SUFFIX)))
SOURCE = "ailig 0.1\nmodule tests.runner\nprofile pure\nlet answer:i32 = 42\nreturn answer\n"


class ExecutionTests(unittest.TestCase):
    def test_authorization_and_budget(self):
        self.assertEqual(Executor(RUNNER).execute(SOURCE)["status"], "denied")
        for kwargs in ({"wall_ms": 0}, {"max_operations": 257}, {"memory_bytes": 1}, {"cpu_seconds": True}):
            with self.assertRaises(ValueError):
                Budget(**kwargs)

    def test_real_execution_and_limits(self):
        worker = Executor(RUNNER, authorized=True)
        result = worker.execute(SOURCE)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["receipt"]["result"]["value"], 42)
        self.assertEqual(result["receipt"]["effects"], [])
        self.assertEqual(worker.execute(SOURCE, Budget(max_operations=1))["status"], "quota_exceeded")
        self.assertEqual(worker.execute("bad")["status"], "invalid")
        self.assertEqual(worker.execute("x" * 65536)["status"], "quota_exceeded")

    def test_wall_timeout_and_cancellation(self):
        worker = Executor(FIXTURE, authorized=True)
        self.assertEqual(worker.execute("sleep", Budget(wall_ms=100))["status"], "timeout")
        cancel = threading.Event()
        timer = threading.Timer(0.2, cancel.set)
        timer.start()
        try:
            self.assertEqual(worker.execute("sleep", Budget(wall_ms=5000), cancel)["status"], "cancelled")
        finally:
            timer.cancel()

    def test_os_memory_and_cpu_limits(self):
        worker = Executor(FIXTURE, authorized=True)
        memory = worker.execute("memory-fixture", Budget(memory_bytes=64 * 1024**2))
        self.assertNotEqual(memory["status"], "success")
        cpu = worker.execute("cpu-fixture", Budget(cpu_seconds=1, wall_ms=10000))
        self.assertEqual(cpu["status"], "execution_error")

    def test_output_quota(self):
        source = "ailig 0.1\nmodule tests.output\nprofile pure\n"
        source += "".join(f"let value{i}:i32 = {i}\n" for i in range(60))
        source += "return value59\n"
        result = Executor(RUNNER, authorized=True).execute(source, Budget(max_output_bytes=256))
        self.assertEqual(result["status"], "quota_exceeded")

    def test_concurrency_and_cleanup(self):
        worker = Executor(FIXTURE, authorized=True)
        cancel = threading.Event()
        results = []
        threads = [threading.Thread(target=lambda: results.append(worker.execute("sleep", Budget(wall_ms=5000), cancel)))
                   for _ in range(2)]
        for thread in threads:
            thread.start()
        try:
            deadline = time.monotonic() + 2
            while worker._slots._value and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertEqual(worker.execute("sleep")["status"], "busy")
        finally:
            cancel.set()
            for thread in threads:
                thread.join(5)
        self.assertEqual([result["status"] for result in results], ["cancelled", "cancelled"])
        self.assertTrue(all(not thread.is_alive() for thread in threads))


if __name__ == "__main__":
    unittest.main()
