"""Read-only canonical recovery classification for one mutation plan."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from ailig.mutation_transcript_receipt_journal import MutationTranscriptReceiptJournal,MutationTranscriptReceiptJournalError
from ailig.validator import canonical_hash,validate_mutation_recovery_report,validate_mutation_transcript,validate_mutation_transcript_receipt

def inspect_mutation_recovery(root:str|Path,plan_sha256:str)->dict[str,Any]:
 if len(plan_sha256)!=64 or any(character not in "0123456789abcdef" for character in plan_sha256):raise ValueError("invalid mutation plan identity")
 base=Path(root);path=base/"mutation-transcripts"/f"{plan_sha256}.json"
 status="incomplete";reason="transcript_missing";transcript_sha256=None;receipts=[]
 receipt_directory=base/"mutation-transcript-receipts"
 if not path.exists() and receipt_directory.exists():
  for receipt_path in receipt_directory.glob("*.json"):
   try:item=json.loads(receipt_path.read_text(encoding="utf-8"));validate_mutation_transcript_receipt(item)
   except (OSError,json.JSONDecodeError,ValueError):continue
   if receipt_path.stem==item["receipt_sha256"] and item["plan_sha256"]==plan_sha256:status="corrupt";reason="receipt_invalid";break
 if path.exists():
  try:
   transcript=json.loads(path.read_text(encoding="utf-8"));validate_mutation_transcript(transcript)
   if transcript["plan_sha256"]!=plan_sha256:raise ValueError("foreign transcript")
   transcript_sha256=transcript["transcript_sha256"]
  except (OSError,json.JSONDecodeError,ValueError):status="corrupt";reason="transcript_invalid"
  else:
   try:receipts=MutationTranscriptReceiptJournal(base).recover(plan_sha256)
   except MutationTranscriptReceiptJournalError:status="corrupt";reason="receipt_invalid"
   else:
    if receipts:status="complete";reason=None
    else:reason="receipt_missing"
 unsigned={"schema":"ailig.mutation-recovery-report/0.1","plan_sha256":plan_sha256,"status":status,"reason":reason,"transcript_sha256":transcript_sha256,"receipt_count":len(receipts),"latest_receipt_sha256":None if not receipts else receipts[-1]["receipt_sha256"],"read_only":True}
 return validate_mutation_recovery_report({**unsigned,"report_sha256":canonical_hash(unsigned)})
