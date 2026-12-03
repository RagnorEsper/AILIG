"""Append-only durable journal for canonical recovery scan sessions."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_mutation_recovery_scan_record,validate_mutation_recovery_scan_selection,validate_mutation_recovery_scan_session

RECOVERY_CONTEXT={"schema":"ailig.mutation-recovery-context/0.1","directories":["mutation-states","mutation-transcripts","mutation-transcript-receipts"]}
RECOVERY_CONTEXT_SHA256=canonical_hash(RECOVERY_CONTEXT)

def bind_mutation_recovery_scan_session(session:dict[str,Any])->dict[str,Any]:
 validate_mutation_recovery_scan_session(session)
 unsigned={"schema":"ailig.mutation-recovery-scan-record/0.1","context_sha256":RECOVERY_CONTEXT_SHA256,"storage_epoch_sha256":session["attempts"][-1]["after_sha256"],"session":session}
 return validate_mutation_recovery_scan_record({**unsigned,"record_sha256":canonical_hash(unsigned)})

class MutationRecoveryScanJournalError(ValueError):pass
class MutationRecoveryScanJournal:
 def __init__(self,root:str|Path):self.sessions=Path(root)/"mutation-recovery-scan-sessions";self.sessions.mkdir(parents=True,exist_ok=True)
 def record(self,session:dict[str,Any])->tuple[dict[str,Any],bool]:
  record=bind_mutation_recovery_scan_session(session);path=self.sessions/f"{record['record_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.sessions)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(record));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_scan_record(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryScanJournalError("existing recovery scan session is unavailable") from error
   if existing!=record:raise MutationRecoveryScanJournalError("conflicting recovery scan session already exists")
   return existing,False
  return record,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.sessions.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_scan_record(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryScanJournalError("recovery scan session journal is corrupt") from error
   if path.stem!=item["record_sha256"]:raise MutationRecoveryScanJournalError("recovery scan session journal is corrupt")
   recovered.append(item)
  return recovered
 def select(self,context_sha256:str,storage_epoch_sha256:str)->dict[str,Any]:
  if not isinstance(context_sha256,str) or len(context_sha256)!=64 or any(character not in "0123456789abcdef" for character in context_sha256):raise MutationRecoveryScanJournalError("invalid recovery scan context")
  if not isinstance(storage_epoch_sha256,str) or len(storage_epoch_sha256)!=64 or any(character not in "0123456789abcdef" for character in storage_epoch_sha256):raise MutationRecoveryScanJournalError("invalid recovery scan storage epoch")
  records=[record for record in self.recover() if record["context_sha256"]==context_sha256 and record["storage_epoch_sha256"]==storage_epoch_sha256]
  records.sort(key=lambda record:record["record_sha256"]);unsigned={"schema":"ailig.mutation-recovery-scan-selection/0.1","context_sha256":context_sha256,"storage_epoch_sha256":storage_epoch_sha256,"matched":bool(records),"records":records}
  return validate_mutation_recovery_scan_selection({**unsigned,"selection_sha256":canonical_hash(unsigned)})
