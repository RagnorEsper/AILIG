"""Append-only journal for self-contained recovery simulation receipts."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_recovery_simulation_receipt

class MutationRecoverySimulationReceiptJournalError(ValueError):pass
class MutationRecoverySimulationReceiptJournal:
 def __init__(self,root:str|Path):self.receipts=Path(root)/"mutation-recovery-simulation-receipts";self.receipts.mkdir(parents=True,exist_ok=True)
 def record(self,receipt:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_simulation_receipt(receipt);path=self.receipts/f"{receipt['receipt_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.receipts)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(receipt));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   try:existing=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_simulation_receipt(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoverySimulationReceiptJournalError("existing recovery simulation receipt is unavailable") from error
   if existing!=receipt:raise MutationRecoverySimulationReceiptJournalError("conflicting recovery simulation receipt already exists")
   return existing,False
  return receipt,True
 def recover(self)->list[dict[str,Any]]:
  recovered=[]
  for path in sorted(self.receipts.glob("*.json")):
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_simulation_receipt(item)
   except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoverySimulationReceiptJournalError("recovery simulation receipt journal is corrupt") from error
   if path.stem!=item["receipt_sha256"]:raise MutationRecoverySimulationReceiptJournalError("recovery simulation receipt journal is corrupt")
   recovered.append(item)
  return recovered
