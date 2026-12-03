"""Detect concurrent storage changes around a read-only recovery inventory scan."""
from __future__ import annotations
import hashlib
from pathlib import Path
from typing import Any,Callable
from ailig.mutation_recovery_inventory import inspect_mutation_recovery_inventory
from ailig.validator import canonical_hash,validate_mutation_recovery_scan,validate_mutation_recovery_scan_session
from ailig.mutation_recovery_scan_journal import MutationRecoveryScanJournal

DIRECTORIES=("mutation-states","mutation-transcripts","mutation-transcript-receipts")
def recovery_storage_fingerprint(root:str|Path)->str:
 base=Path(root);entries=[]
 for directory_name in DIRECTORIES:
  directory=base/directory_name
  if not directory.exists():continue
  for path in sorted(directory.rglob("*"),key=lambda item:item.relative_to(base).as_posix()):
   relative=path.relative_to(base).as_posix()
   if path.is_dir():entries.append({"path":relative,"kind":"directory","sha256":None})
   elif path.is_file():
    try:digest=hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:digest=None
    entries.append({"path":relative,"kind":"file","sha256":digest})
   else:entries.append({"path":relative,"kind":"other","sha256":None})
 return canonical_hash(entries)
def scan_mutation_recovery(root:str|Path,*,after_inventory:Callable[[],None]|None=None)->dict[str,Any]:
 before=recovery_storage_fingerprint(root);inventory=inspect_mutation_recovery_inventory(root)
 if after_inventory is not None:after_inventory()
 after=recovery_storage_fingerprint(root);stable=before==after
 unsigned={"schema":"ailig.mutation-recovery-scan/0.1","status":"stable" if stable else "changed","before_sha256":before,"after_sha256":after,"inventory":inventory if stable else None,"attempts":1,"read_only":True}
 return validate_mutation_recovery_scan({**unsigned,"scan_sha256":canonical_hash(unsigned)})
def scan_mutation_recovery_with_retry(root:str|Path,*,max_attempts:int=3,after_inventory:Callable[[int],None]|None=None)->dict[str,Any]:
 if isinstance(max_attempts,bool) or not isinstance(max_attempts,int) or not 1<=max_attempts<=3:raise ValueError("max_attempts must be between 1 and 3")
 attempts=[]
 for number in range(1,max_attempts+1):
  hook=None if after_inventory is None else lambda number=number:after_inventory(number)
  scan=scan_mutation_recovery(root,after_inventory=hook);attempts.append(scan)
  if scan["status"]=="stable":break
 stable=attempts[-1]["status"]=="stable";unsigned={"schema":"ailig.mutation-recovery-scan-session/0.1","result":"stable" if stable else "exhausted","attempts":attempts,"max_attempts":max_attempts,"inventory":attempts[-1]["inventory"] if stable else None,"read_only":True}
 return validate_mutation_recovery_scan_session({**unsigned,"session_sha256":canonical_hash(unsigned)})
def persist_mutation_recovery_scan_session(root:str|Path,*,max_attempts:int=3)->dict[str,Any]:
 session=scan_mutation_recovery_with_retry(root,max_attempts=max_attempts);return MutationRecoveryScanJournal(root).record(session)[0]
