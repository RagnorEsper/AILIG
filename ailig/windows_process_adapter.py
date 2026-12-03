"""Explicit Windows Job backend for already-authorized exact process commands.

No hard seven-dimensional budget is claimed: job commit and user CPU are not
resident RAM, total CPU, or read/write byte enforcement. This is not a sandbox.
"""
from __future__ import annotations

import os
import subprocess
import threading
from typing import Sequence

from ailig.real_process_adapter import RealProcessAdapter
from ailig.windows_job import WindowsJob,WindowsJobLimits
from ailig.validator import validate_resource_budget


class _WindowsOwnedProcess:
    def __init__(self,job:WindowsJob,child,argv:Sequence[str]):
        self._job,self._child,self._argv=job,child,tuple(argv)
        self.pid=child.pid
        self._lock=threading.Lock()
        self._returncode=None

    @property
    def returncode(self):
        with self._lock:return self._returncode

    def wait(self,timeout=None):
        with self._lock:
            if self._returncode is not None:return self._returncode
        try:code=self._child.wait(timeout)
        except TimeoutError as error:raise subprocess.TimeoutExpired(self._argv,timeout) from error
        except ValueError:
            # A peer may have observed exit and closed the owned handles between
            # the initial cache check and the native duplicate-handle operation.
            with self._lock:
                if self._returncode is not None:return self._returncode
            raise
        with self._lock:
            self._returncode=code
            return code

    def poll(self):
        try:return self.wait(0)
        except subprocess.TimeoutExpired:return None

    def terminate(self):
        if self.poll() is None:self._job.terminate(1)

    def kill(self):self.terminate()

    def close_owned_group(self):
        self._job.close()

    def resource_observation(self):
        return self._job.query()


class WindowsJobProcessAdapter(RealProcessAdapter):
    """Preserves authorization/journals; creates each process inside its own job."""
    supports_hard_budget=False

    def __init__(self,*,job_limits:WindowsJobLimits,**kwargs):
        if os.name!='nt':raise OSError('Windows Job process adapter requires Windows')
        if not isinstance(job_limits,WindowsJobLimits):raise TypeError('job_limits must be WindowsJobLimits')
        super().__init__(**kwargs)
        self.job_limits=job_limits

    def start(self,request:dict,claim:dict,policy:dict,journals,argv:Sequence[str],*,started_elapsed_ms:int,resource_budget:dict|None=None):
        if resource_budget is not None:
            validate_resource_budget(resource_budget)
            raise ValueError('Windows Job backend cannot enforce the complete hard resource budget: read/write bytes and total CPU are unsupported')
        return super().start(request,claim,policy,journals,argv,started_elapsed_ms=started_elapsed_ms)

    def _spawn(self,argv:Sequence[str]):
        job=WindowsJob(self.job_limits)
        try:return _WindowsOwnedProcess(job,job.start_owned(argv),argv)
        except BaseException:
            job.close()
            raise
