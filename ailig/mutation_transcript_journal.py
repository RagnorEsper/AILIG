"""Append-only durable journal for complete mutation transcripts."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_transcript

class MutationTranscriptJournalError(ValueError):pass

class MutationTranscriptJournal:
 def __init__(self,root:str|Path):
  self.transcripts=Path(root)/"mutation-transcripts";self.transcripts.mkdir(parents=True,exist_ok=True)
 def record(self,transcript:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_transcript(transcript);path=self.transcripts/f"{transcript['plan_sha256']}.json";data=canonical_bytes(transcript)
  descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.transcripts)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_transcript(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationTranscriptJournalError("existing mutation transcript is unavailable") from error
   if existing!=transcript:raise MutationTranscriptJournalError("conflicting mutation transcript already exists")
   return existing,False
  if os.name!="nt":
   descriptor=os.open(self.transcripts,os.O_RDONLY)
   try:os.fsync(descriptor)
   finally:os.close(descriptor)
  return transcript,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.transcripts.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_transcript(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationTranscriptJournalError("mutation transcript journal is corrupt") from error
   if path.stem!=item["plan_sha256"]:raise MutationTranscriptJournalError("mutation transcript journal is corrupt")
   recovered.append(item)
  return recovered
