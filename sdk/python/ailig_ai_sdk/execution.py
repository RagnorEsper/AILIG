"""Opt-in, supervised pure execution using the trusted Rust worker."""
from dataclasses import dataclass
import json
import os
import signal
import subprocess
import sys
import threading
import time

from .client import BackendError, MAX_BYTES

SCHEMA = "ailig.ai-execution/0.1"


@dataclass(frozen=True)
class Budget:
    wall_ms: int = 3000
    cpu_seconds: int = 2
    memory_bytes: int = 256 * 1024 * 1024
    max_operations: int = 256
    max_output_bytes: int = 65536

    def __post_init__(self):
        for value, low, high in ((self.wall_ms, 100, 10000), (self.cpu_seconds, 1, 5),
                                 (self.memory_bytes, 64 * 1024**2, 512 * 1024**2),
                                 (self.max_operations, 1, 256), (self.max_output_bytes, 256, 65536)):
            if type(value) is not int or not low <= value <= high:
                raise ValueError("execution budget outside supported bounds")


def _status(status, diagnostic):
    return {"schema": SCHEMA, "status": status, "diagnostic": diagnostic}


class Executor:
    def __init__(self, executable, *, authorized=False):
        self.executable = os.path.abspath(os.fspath(executable))
        self.authorized = authorized is True
        self._slots = threading.BoundedSemaphore(2)

    def execute(self, source, budget=None, cancel=None):
        if not self.authorized:
            return _status("denied", "operator authorization required")
        if not isinstance(source, str):
            raise TypeError("source must be a string")
        budget = budget or Budget()
        if not isinstance(budget, Budget):
            raise TypeError("budget must be a Budget")
        data = json.dumps({"schema": SCHEMA, "source": source, "max_operations": budget.max_operations,
                           "max_output_bytes": budget.max_output_bytes},
                          ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(data) > MAX_BYTES:
            return _status("quota_exceeded", "input limit exceeded")
        return self._run(data, budget, cancel, SCHEMA)

    def _run(self, data, budget, cancel, schema):
        def status(code, message):
            return {"schema": schema, "status": code, "diagnostic": message}

        if cancel is not None and cancel.is_set():
            return status("cancelled", "execution cancelled")
        if sys.platform == "win32":
            command = [self.executable]
        elif sys.platform.startswith("linux"):
            command = [sys.executable, "-m", "ailig_ai_sdk._limit_exec", str(budget.memory_bytes),
                       str(budget.cpu_seconds), self.executable]
        else:
            raise BackendError("hard execution limits unsupported on this platform")
        if not self._slots.acquire(blocking=False):
            return status("busy", "concurrent execution limit reached")
        process = job = None
        try:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, shell=False,
                                       start_new_session=sys.platform.startswith("linux"))
            if sys.platform == "win32":
                from ._windows_job import Job
                job = Job(process, budget.memory_bytes, budget.cpu_seconds)
            deadline = time.monotonic() + budget.wall_ms / 1000
            first = True
            while True:
                if cancel is not None and cancel.is_set():
                    return status("cancelled", "execution cancelled")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return status("timeout", "wall time exceeded")
                try:
                    stdout, _ = process.communicate(input=data if first else None, timeout=min(0.05, remaining))
                    break
                except subprocess.TimeoutExpired:
                    first = False
            if process.returncode != 0:
                return status("execution_error", "worker stopped or exceeded a resource limit")
            if len(stdout) > budget.max_output_bytes:
                return status("quota_exceeded", "output limit exceeded")
            try:
                response = json.loads(stdout)
            except ValueError as exc:
                raise BackendError("invalid worker response") from exc
            if not isinstance(response, dict) or response.get("schema") != schema:
                raise BackendError("invalid worker response")
            return response
        except OSError as exc:
            raise BackendError("could not start or constrain execution worker") from exc
        finally:
            try:
                if process is not None and process.poll() is None:
                    if job is not None:
                        job.close()
                    elif sys.platform.startswith("linux"):
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    else:
                        process.kill()
                    process.communicate()
            finally:
                if job is not None:
                    job.close()
                self._slots.release()
