"""Append-only receipts bound to already durable mutation transcripts."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_transcript,validate_mutation_transcript_receipt

class MutationTranscriptReceiptJournalError(ValueError):pass
class MutationTranscriptReceiptJournal:
 def __init__(self,root:str|Path):
  base=Path(root);self.transcripts=base/"mutation-transcripts";self.receipts=base/"mutation-transcript-receipts";self.receipts.mkdir(parents=True,exist_ok=True)
 def _validate_binding(self,receipt:dict[str,Any])->None:
  validate_mutation_transcript_receipt(receipt)
  try:transcript=json.loads((self.transcripts/f"{receipt['plan_sha256']}.json").read_text(encoding="utf-8"));validate_mutation_transcript(transcript)
  except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationTranscriptReceiptJournalError("durable mutation transcript is unavailable") from error
  if transcript["transcript_sha256"]!=receipt["transcript_sha256"]:raise MutationTranscriptReceiptJournalError("receipt does not match durable mutation transcript")
 def record(self,receipt:dict[str,Any])->tuple[dict[str,Any],bool]:
  self._validate_binding(receipt);path=self.receipts/f"{receipt['receipt_sha256']}.json"
  descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.receipts)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(receipt));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));self._validate_binding(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationTranscriptReceiptJournalError("existing transcript receipt is unavailable") from error
   if existing!=receipt:raise MutationTranscriptReceiptJournalError("conflicting transcript receipt already exists")
   return existing,False
  return receipt,True
 def recover(self,plan_sha256:str|None=None)->list[dict[str,Any]]:
  recovered=[]
  for path in self.receipts.glob("*.json"):
   try:item=json.loads(path.read_text(encoding="utf-8"));self._validate_binding(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationTranscriptReceiptJournalError("mutation transcript receipt journal is corrupt") from error
   if path.stem!=item["receipt_sha256"]:raise MutationTranscriptReceiptJournalError("mutation transcript receipt journal is corrupt")
   if plan_sha256 is None or item["plan_sha256"]==plan_sha256:recovered.append(item)
  return sorted(recovered,key=lambda item:(item["recorded_at"],item["receipt_sha256"]))
