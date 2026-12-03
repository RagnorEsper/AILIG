"""Owned Windows process groups with explicit, partial resource enforcement.

This low-level Windows 10+ backend does not grant authority and is not an
implementation of the complete ``ailig.resource-budget/0.1`` contract. It limits
job-wide committed virtual memory, active processes and aggregate *user-mode*
CPU time. It does not limit physical RAM, total/kernel CPU, elapsed wall time,
output, cumulative file I/O, filesystem access, network access or credentials.
Consequently it must not advertise ``supports_hard_budget=True`` for that
portable seven-dimensional contract. A caller must authorize exact commands
and implement the remaining restrictions independently. This is not a security
sandbox: launching indirectly through an external service can escape ordinary
CreateProcess child inheritance, and access rights remain those of the caller.

Children are created suspended and atomically assigned through JOB_LIST. There
is no uncontained suspended-process window between creation and assignment.
The owner then checks membership and resumes the initial thread. Closing the
last non-inherited job handle kills the associated process tree. Waiting never
holds a lock needed to terminate that tree. Importing this module is portable;
constructing a job requires Windows 10 or newer.
"""
from __future__ import annotations

import ctypes
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
from dataclasses import dataclass
from functools import lru_cache
from typing import Sequence


_DWORD = ctypes.c_uint32
_HANDLE = ctypes.c_void_p
_SIZE_T = ctypes.c_size_t
_BOOL = ctypes.c_int32
_WAIT_OBJECT_0 = 0
_WAIT_TIMEOUT = 258
_INFINITE = 0xFFFFFFFF
_ERROR_INSUFFICIENT_BUFFER = 122
_PROC_THREAD_ATTRIBUTE_JOB_LIST = 0x0002000D
_CREATE_SUSPENDED = 0x00000004
_CREATE_NO_WINDOW = 0x08000000
_EXTENDED_STARTUPINFO_PRESENT = 0x00080000
_JOB_OBJECT_LIMIT_JOB_TIME = 0x00000004
_JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x00000008
_JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00000200
_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000


class _BasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", _DWORD),
        ("MinimumWorkingSetSize", _SIZE_T),
        ("MaximumWorkingSetSize", _SIZE_T),
        ("ActiveProcessLimit", _DWORD),
        ("Affinity", _SIZE_T),
        ("PriorityClass", _DWORD),
        ("SchedulingClass", _DWORD),
    ]


class _IOCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _ExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimitInformation),
        ("IoInfo", _IOCounters),
        ("ProcessMemoryLimit", _SIZE_T),
        ("JobMemoryLimit", _SIZE_T),
        ("PeakProcessMemoryUsed", _SIZE_T),
        ("PeakJobMemoryUsed", _SIZE_T),
    ]


class _BasicAccountingInformation(ctypes.Structure):
    _fields_ = [(name, ctypes.c_int64) for name in (
        "TotalUserTime", "TotalKernelTime", "ThisPeriodTotalUserTime",
        "ThisPeriodTotalKernelTime")] + [(name, _DWORD) for name in (
        "TotalPageFaultCount", "TotalProcesses", "ActiveProcesses",
        "TotalTerminatedProcesses")]


class _StartupInfo(ctypes.Structure):
    _fields_ = [
        ("cb", _DWORD), ("lpReserved", ctypes.c_wchar_p),
        ("lpDesktop", ctypes.c_wchar_p), ("lpTitle", ctypes.c_wchar_p),
        *[(name, _DWORD) for name in (
            "dwX", "dwY", "dwXSize", "dwYSize", "dwXCountChars",
            "dwYCountChars", "dwFillAttribute", "dwFlags")],
        ("wShowWindow", ctypes.c_uint16), ("cbReserved2", ctypes.c_uint16),
        ("lpReserved2", ctypes.c_void_p), ("hStdInput", _HANDLE),
        ("hStdOutput", _HANDLE), ("hStdError", _HANDLE),
    ]


class _StartupInfoEx(ctypes.Structure):
    _fields_ = [("StartupInfo", _StartupInfo), ("lpAttributeList", ctypes.c_void_p)]


class _ProcessInformation(ctypes.Structure):
    _fields_ = [("hProcess", _HANDLE), ("hThread", _HANDLE),
                ("dwProcessId", _DWORD), ("dwThreadId", _DWORD)]


def _integer(value: int, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer in {minimum}..{maximum}")
    return value


@dataclass(frozen=True)
class WindowsJobLimits:
    """Finite job-wide commit, process-count and user-mode CPU limits."""

    max_commit_bytes: int
    max_active_processes: int
    max_user_cpu_ms: int

    def __post_init__(self) -> None:
        _integer(self.max_commit_bytes, "max_commit_bytes", 1024 * 1024,
                 min(1024 ** 4, 2 ** (8 * ctypes.sizeof(_SIZE_T)) - 1))
        _integer(self.max_active_processes, "max_active_processes", 1, 4096)
        _integer(self.max_user_cpu_ms, "max_user_cpu_ms", 1, 86400000)


class _Kernel32:
    def __init__(self) -> None:
        # No WinDLL access occurs at module import or during pure limit validation.
        native = ctypes.WinDLL("kernel32", use_last_error=True)
        declarations = {
            "CreateJobObjectW": ([_HANDLE, ctypes.c_wchar_p], _HANDLE),
            "SetInformationJobObject": ([_HANDLE, ctypes.c_int, ctypes.c_void_p, _DWORD], _BOOL),
            "QueryInformationJobObject": ([_HANDLE, ctypes.c_int, ctypes.c_void_p, _DWORD,
                                           ctypes.POINTER(_DWORD)], _BOOL),
            "TerminateJobObject": ([_HANDLE, _DWORD], _BOOL),
            "CloseHandle": ([_HANDLE], _BOOL),
            "InitializeProcThreadAttributeList": ([ctypes.c_void_p, _DWORD, _DWORD,
                                                    ctypes.POINTER(_SIZE_T)], _BOOL),
            "UpdateProcThreadAttribute": ([ctypes.c_void_p, _DWORD, _SIZE_T,
                                           ctypes.c_void_p, _SIZE_T, ctypes.c_void_p,
                                           ctypes.POINTER(_SIZE_T)], _BOOL),
            "DeleteProcThreadAttributeList": ([ctypes.c_void_p], None),
            "CreateProcessW": ([ctypes.c_wchar_p, ctypes.c_wchar_p, _HANDLE, _HANDLE,
                                _BOOL, _DWORD, ctypes.c_void_p, ctypes.c_wchar_p,
                                ctypes.POINTER(_StartupInfoEx),
                                ctypes.POINTER(_ProcessInformation)], _BOOL),
            "ResumeThread": ([_HANDLE], _DWORD),
            "IsProcessInJob": ([_HANDLE, _HANDLE, ctypes.POINTER(_BOOL)], _BOOL),
            "WaitForSingleObject": ([_HANDLE, _DWORD], _DWORD),
            "GetExitCodeProcess": ([_HANDLE, ctypes.POINTER(_DWORD)], _BOOL),
            "TerminateProcess": ([_HANDLE, _DWORD], _BOOL),
            "GetCurrentProcess": ([], _HANDLE),
            "DuplicateHandle": ([_HANDLE, _HANDLE, _HANDLE, ctypes.POINTER(_HANDLE),
                                 _DWORD, _BOOL, _DWORD], _BOOL),
        }
        for name, (args, result) in declarations.items():
            function = getattr(native, name)
            function.argtypes, function.restype = args, result
            setattr(self, name, function)


@lru_cache(maxsize=1)
def _load_api() -> _Kernel32:
    if sys.platform != "win32" or sys.getwindowsversion().major < 10:
        raise OSError("WindowsJob requires Windows 10 or newer")
    return _Kernel32()


def _error() -> OSError:
    return ctypes.WinError(ctypes.get_last_error())


def _wait_milliseconds(timeout: float | None) -> int:
    if timeout is None:
        return _INFINITE
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout) or not 0 <= timeout <= 4294967.294):
        raise ValueError("timeout must be finite, nonnegative seconds or None")
    return math.ceil(timeout * 1000)


class WindowsJobProcess:
    """A process handle owned by its job; no PID-based termination is exposed."""

    def __init__(self, api: _Kernel32, handle: int, pid: int) -> None:
        self.pid = pid
        self._api, self._handle = api, handle
        self._lock = threading.Lock()

    def _duplicate_handle(self) -> int:
        with self._lock:
            if self._handle is None:
                raise ValueError("process handle is closed")
            duplicate = _HANDLE()
            current = self._api.GetCurrentProcess()
            if not self._api.DuplicateHandle(current, self._handle, current,
                                             ctypes.byref(duplicate), 0, False, 2):
                raise _error()
            return duplicate.value

    def wait(self, timeout: float | None = None) -> int:
        milliseconds = _wait_milliseconds(timeout)
        handle = self._duplicate_handle()
        try:
            status = self._api.WaitForSingleObject(handle, milliseconds)
            if status == _WAIT_TIMEOUT:
                raise TimeoutError("owned Windows process did not finish")
            if status != _WAIT_OBJECT_0:
                raise _error()
            code = _DWORD()
            if not self._api.GetExitCodeProcess(handle, ctypes.byref(code)):
                raise _error()
            return code.value
        finally:
            self._api.CloseHandle(handle)

    def poll(self) -> int | None:
        try:
            return self.wait(0)
        except TimeoutError:
            return None

    def _close_handle(self) -> None:
        with self._lock:
            if self._handle is not None:
                if not self._api.CloseHandle(self._handle):
                    raise _error()
                self._handle = None


class WindowsJob:
    """An owned resource group. Use as a context manager or close explicitly.

    ``start_owned`` is a low-level effect, not an authorization decision. The
    caller must supply an authorized absolute executable and exact arguments.
    Existing outside processes cannot be adopted by this API. Observed counters
    are Windows snapshots, not an atomic transaction or a portable budget
    receipt. Native accounting can include console helpers and reported peaks
    during denied allocation attempts; it is not a physical-memory measurement.
    """

    def __init__(self, limits: WindowsJobLimits) -> None:
        if not isinstance(limits, WindowsJobLimits):
            raise TypeError("limits must be WindowsJobLimits")
        self.limits = limits
        self._lock = threading.RLock()
        self._processes: list[WindowsJobProcess] = []
        self._handle = None
        self._api = _load_api()
        handle = self._api.CreateJobObjectW(None, None)
        if not handle:
            raise _error()
        try:
            information = _ExtendedLimitInformation()
            information.BasicLimitInformation.LimitFlags = (
                _JOB_OBJECT_LIMIT_JOB_TIME | _JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                | _JOB_OBJECT_LIMIT_JOB_MEMORY | _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
            information.BasicLimitInformation.PerJobUserTimeLimit = limits.max_user_cpu_ms * 10000
            information.BasicLimitInformation.ActiveProcessLimit = limits.max_active_processes
            information.JobMemoryLimit = limits.max_commit_bytes
            if not self._api.SetInformationJobObject(handle, 9, ctypes.byref(information),
                                                    ctypes.sizeof(information)):
                raise _error()
            # Terminate the entire job when its aggregate user-mode CPU limit expires.
            action = _DWORD(0)
            if not self._api.SetInformationJobObject(handle, 6, ctypes.byref(action),
                                                    ctypes.sizeof(action)):
                raise _error()
        except BaseException:
            self._api.CloseHandle(handle)
            raise
        self._handle = handle

    def _require_open(self) -> int:
        if self._handle is None:
            raise ValueError("Windows job is closed")
        return self._handle

    @staticmethod
    def _command(argv: Sequence[str], cwd: str | os.PathLike[str] | None) -> tuple[str, str, str | None]:
        if (isinstance(argv, (str, bytes)) or not isinstance(argv, Sequence)
                or not 1 <= len(argv) <= 256
                or any(not isinstance(part, str) or "\0" in part for part in argv)
                or not argv[0]):
            raise ValueError("argv must contain an executable and at most 255 textual arguments")
        executable = Path(argv[0])
        if not executable.is_absolute() or not executable.is_file():
            raise ValueError("executable must be an existing absolute file")
        command = subprocess.list2cmdline(argv)
        if len(command) >= 32767:
            raise ValueError("Windows command line is too long")
        directory = None
        if cwd is not None:
            directory_path = Path(cwd)
            if not directory_path.is_absolute() or not directory_path.is_dir():
                raise ValueError("cwd must be an existing absolute directory")
            directory = str(directory_path)
        return str(executable), command, directory

    def start_owned(self, argv: Sequence[str], *, cwd: str | os.PathLike[str] | None = None) -> WindowsJobProcess:
        executable, command, directory = self._command(argv, cwd)
        with self._lock:
            job = self._require_open()
            size = _SIZE_T()
            ctypes.set_last_error(0)
            initialized = self._api.InitializeProcThreadAttributeList(None, 1, 0, ctypes.byref(size))
            if initialized or ctypes.get_last_error() != _ERROR_INSUFFICIENT_BUFFER or not size.value:
                raise _error()
            attributes = ctypes.create_string_buffer(size.value)
            if not self._api.InitializeProcThreadAttributeList(attributes, 1, 0, ctypes.byref(size)):
                raise _error()
            process = _ProcessInformation()
            created = False
            try:
                jobs = (_HANDLE * 1)(job)
                if not self._api.UpdateProcThreadAttribute(
                    attributes, 0, _PROC_THREAD_ATTRIBUTE_JOB_LIST, jobs,
                    ctypes.sizeof(jobs), None, None
                ):
                    raise _error()
                startup = _StartupInfoEx()
                startup.StartupInfo.cb = ctypes.sizeof(startup)
                startup.lpAttributeList = ctypes.addressof(attributes)
                command_buffer = ctypes.create_unicode_buffer(command)
                if not self._api.CreateProcessW(
                    executable, command_buffer, None, None, False,
                    _CREATE_SUSPENDED | _CREATE_NO_WINDOW | _EXTENDED_STARTUPINFO_PRESENT,
                    None, directory, ctypes.byref(startup), ctypes.byref(process)
                ):
                    raise _error()
                created = True
                member = _BOOL()
                if not self._api.IsProcessInJob(process.hProcess, job, ctypes.byref(member)):
                    raise _error()
                if not member.value:
                    raise RuntimeError("new process was not atomically assigned to its owned job")
                suspended = self._api.ResumeThread(process.hThread)
                if suspended == _INFINITE:
                    raise _error()
                if suspended != 1:
                    raise RuntimeError("new process had an unexpected initial suspend count")
                owned = WindowsJobProcess(self._api, process.hProcess, process.dwProcessId)
                self._processes.append(owned)
                # The process handle now belongs to the job's owned handle set.
                process.hProcess = None
                return owned
            except BaseException:
                if created and process.hProcess:
                    self._api.TerminateProcess(process.hProcess, 1)
                    self._api.WaitForSingleObject(process.hProcess, 5000)
                raise
            finally:
                if process.hThread:
                    self._api.CloseHandle(process.hThread)
                if process.hProcess:
                    self._api.CloseHandle(process.hProcess)
                self._api.DeleteProcThreadAttributeList(attributes)

    def contains(self, process: WindowsJobProcess) -> bool:
        with self._lock:
            job = self._require_open()
            if process not in self._processes:
                raise ValueError("process is not owned by this job")
            handle = process._duplicate_handle()
            try:
                result = _BOOL()
                if not self._api.IsProcessInJob(handle, job, ctypes.byref(result)):
                    raise _error()
                return bool(result.value)
            finally:
                self._api.CloseHandle(handle)

    def query(self) -> dict[str, int | bool | str]:
        with self._lock:
            job = self._require_open()
            limits, accounting = _ExtendedLimitInformation(), _BasicAccountingInformation()
            for kind, information in ((9, limits), (1, accounting)):
                if not self._api.QueryInformationJobObject(job, kind, ctypes.byref(information),
                                                          ctypes.sizeof(information), None):
                    raise _error()
            return {
                "memory_kind": "committed-virtual-bytes",
                "cpu_time_kind": "aggregate-user-mode-ms",
                "max_commit_bytes": limits.JobMemoryLimit,
                "max_active_processes": limits.BasicLimitInformation.ActiveProcessLimit,
                "max_user_cpu_ms": limits.BasicLimitInformation.PerJobUserTimeLimit // 10000,
                "kill_on_job_close": bool(limits.BasicLimitInformation.LimitFlags
                                          & _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE),
                "reported_peak_commit_bytes": limits.PeakJobMemoryUsed,
                "active_processes": accounting.ActiveProcesses,
                "total_processes": accounting.TotalProcesses,
                "terminated_processes": accounting.TotalTerminatedProcesses,
                "total_user_cpu_ms": accounting.TotalUserTime // 10000,
                "total_kernel_cpu_ms": accounting.TotalKernelTime // 10000,
            }

    def terminate(self, exit_code: int = 1) -> None:
        _integer(exit_code, "exit_code", 0, 0xFFFFFFFF)
        with self._lock:
            if not self._api.TerminateJobObject(self._require_open(), exit_code):
                raise _error()

    def close(self) -> None:
        with self._lock:
            if self._handle is None:
                return
            if not self._api.CloseHandle(self._handle):
                raise _error()
            self._handle = None
            processes, self._processes = self._processes, []
        first_error = None
        for process in processes:
            try:
                process._close_handle()
            except OSError as error:
                first_error = first_error or error
        if first_error is not None:
            raise first_error

    def __enter__(self) -> WindowsJob:
        self._require_open()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            self.close()
        except BaseException:
            pass
