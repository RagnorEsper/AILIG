"""Exclusive durable reservations for canonical idempotency keys."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,canonical_hash,validate_idempotency_key,validate_idempotency_reservation,validate_idempotency_result

class IdempotencyJournalError(ValueError): pass

class IdempotencyJournal:
 def __init__(self,root:str|Path):
  base=Path(root);self.reservations=base/"idempotency-reservations";self.results=base/"idempotency-results";self.reservations.mkdir(parents=True,exist_ok=True);self.results.mkdir(parents=True,exist_ok=True)
 def _publish(self,path:Path,value:dict[str,Any])->bool:
  descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=path.parent)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(value));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);return True
   except FileExistsError:return False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
 def reserve(self,key:dict[str,Any],*,now:int)->tuple[dict[str,Any],bool]:
  validate_idempotency_key(key)
  if isinstance(now,bool) or not isinstance(now,int) or now<0: raise IdempotencyJournalError("now must be non-negative")
  unsigned={"schema":"ailig.idempotency-reservation/0.1","key":key,"reserved_at":now,"state":"reserved"}; receipt=validate_idempotency_reservation({**unsigned,"reservation_sha256":canonical_hash(unsigned)})
  path=self.reservations/f"{key['key_sha256']}.json"
  if not self._publish(path,receipt):
   try: existing=json.loads(path.read_text(encoding="utf-8"))
   except (OSError,json.JSONDecodeError) as error: raise IdempotencyJournalError("existing reservation is unavailable") from error
   try: validate_idempotency_reservation(existing)
   except ValueError as error: raise IdempotencyJournalError("existing reservation is invalid") from error
   if existing["key"]!=key: raise IdempotencyJournalError("existing reservation is invalid")
   return existing,False
  return receipt,True
 def complete_simulated(self,reservation:dict[str,Any],*,now:int)->tuple[dict[str,Any],bool]:
  validate_idempotency_reservation(reservation); durable_path=self.reservations/f"{reservation['key']['key_sha256']}.json"
  try: durable=json.loads(durable_path.read_text(encoding="utf-8"))
  except (OSError,json.JSONDecodeError) as error: raise IdempotencyJournalError("durable reservation is unavailable") from error
  if durable!=reservation: raise IdempotencyJournalError("reservation does not match durable receipt")
  unsigned={"schema":"ailig.idempotency-result/0.1","reservation_sha256":reservation["reservation_sha256"],"completed_at":now,"status":"simulated","changed":False};result=validate_idempotency_result({**unsigned,"result_sha256":canonical_hash(unsigned)});path=self.results/f"{reservation['reservation_sha256']}.json"
  if not self._publish(path,result):
   try: existing=json.loads(path.read_text(encoding="utf-8"));validate_idempotency_result(existing)
   except (OSError,json.JSONDecodeError,ValueError) as error: raise IdempotencyJournalError("existing result is invalid") from error
   if existing["reservation_sha256"]!=reservation["reservation_sha256"]: raise IdempotencyJournalError("existing result is invalid")
   return existing,False
  return result,True
 def pending(self)->list[str]:
  pending=[]
  for path in sorted(self.reservations.glob("*.json")):
   try: reservation=json.loads(path.read_text(encoding="utf-8"));validate_idempotency_reservation(reservation)
   except (OSError,json.JSONDecodeError,ValueError) as error: raise IdempotencyJournalError("reservation journal is corrupt") from error
   if path.stem!=reservation["key"]["key_sha256"]: raise IdempotencyJournalError("reservation journal is corrupt")
   result_path=self.results/f"{reservation['reservation_sha256']}.json"
   if result_path.exists():
    try: result=json.loads(result_path.read_text(encoding="utf-8"));validate_idempotency_result(result)
    except (OSError,json.JSONDecodeError,ValueError) as error: raise IdempotencyJournalError("result journal is corrupt") from error
    if result["reservation_sha256"]!=reservation["reservation_sha256"]: raise IdempotencyJournalError("result journal is corrupt")
   else: pending.append(reservation["reservation_sha256"])
  return pending
