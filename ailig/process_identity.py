"""Platform-stable process identity observation and non-mutating reconciliation."""
from __future__ import annotations
import ctypes,os,sys
from ctypes import wintypes
from pathlib import Path
from typing import Any
from ailig.validator import canonical_hash,validate_task_process_identity

def observe_windows_process_handle(handle:int)->tuple[str,str]:
 kernel=ctypes.WinDLL("kernel32",use_last_error=True);kernel.GetProcessTimes.argtypes=(wintypes.HANDLE,ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME));kernel.QueryFullProcessImageNameW.argtypes=(wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD))
 creation=wintypes.FILETIME();exit_time=wintypes.FILETIME();kernel_time=wintypes.FILETIME();user_time=wintypes.FILETIME()
 if not kernel.GetProcessTimes(handle,ctypes.byref(creation),ctypes.byref(exit_time),ctypes.byref(kernel_time),ctypes.byref(user_time)):raise ProcessLookupError("process handle")
 size=wintypes.DWORD(32768);buffer=ctypes.create_unicode_buffer(size.value)
 if not kernel.QueryFullProcessImageNameW(handle,0,buffer,ctypes.byref(size)):raise ProcessLookupError("process handle")
 token=str((creation.dwHighDateTime<<32)|creation.dwLowDateTime);return token,str(Path(buffer.value).resolve())

def _windows_observation(pid:int)->tuple[str,str]:
 kernel=ctypes.WinDLL("kernel32",use_last_error=True);kernel.OpenProcess.argtypes=(wintypes.DWORD,wintypes.BOOL,wintypes.DWORD);kernel.OpenProcess.restype=wintypes.HANDLE;kernel.CloseHandle.argtypes=(wintypes.HANDLE,)
 handle=kernel.OpenProcess(0x1000,False,pid)
 if not handle:raise ProcessLookupError(pid)
 try:return observe_windows_process_handle(handle)
 finally:kernel.CloseHandle(handle)

def _linux_observation(pid:int)->tuple[str,str]:
 try:
  stat=Path(f"/proc/{pid}/stat").read_text(encoding="utf-8");end=stat.rfind(")");fields=stat[end+2:].split();token=fields[19];executable=os.readlink(f"/proc/{pid}/exe")
 except (OSError,IndexError) as error:raise ProcessLookupError(pid) from error
 return token,str(Path(executable).resolve())

def _observe(pid:int)->tuple[str,str,str]:
 if isinstance(pid,bool) or not isinstance(pid,int) or pid<=0:raise ValueError("invalid process id")
 if sys.platform=="win32":token,executable=_windows_observation(pid);platform="windows"
 elif sys.platform.startswith("linux"):token,executable=_linux_observation(pid);platform="linux"
 else:raise RuntimeError("stable process identity is unsupported on this platform")
 return platform,token,executable

def observe_task_process_identity(pid:int,observer_nonce:str)->dict[str,Any]:
 platform,token,executable=_observe(pid)
 unsigned={"schema":"ailig.task-process-identity/0.1","pid":pid,"platform":platform,"start_token":token,"executable_sha256":canonical_hash(executable),"observer_nonce":observer_nonce,"read_only":True}
 return validate_task_process_identity({**unsigned,"identity_sha256":canonical_hash(unsigned)})

def reconcile_task_process_identity(identity:dict[str,Any])->str:
 identity=validate_task_process_identity(identity)
 try:platform,token,executable=_observe(identity["pid"])
 except ProcessLookupError:return "gone"
 if platform!=identity["platform"] or token!=identity["start_token"] or canonical_hash(executable)!=identity["executable_sha256"]:return "reused-or-changed"
 return "running"
