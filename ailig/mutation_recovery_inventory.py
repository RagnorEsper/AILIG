"""Canonical read-only inventory of every discoverable mutation recovery plan."""
from __future__ import annotations
from pathlib import Path
from typing import Any
from ailig.mutation_recovery_report import inspect_mutation_recovery
import json
from ailig.validator import canonical_hash,validate_mutation_recovery_inventory,validate_mutation_transcript_receipt

def _hash(value:str)->bool:return len(value)==64 and all(character in "0123456789abcdef" for character in value)
def inspect_mutation_recovery_inventory(root:str|Path)->dict[str,Any]:
 base=Path(root);plans=set();invalid=0
 states=base/"mutation-states";transcripts=base/"mutation-transcripts";receipts=base/"mutation-transcript-receipts"
 if states.exists():
  for path in states.iterdir():
   if path.is_dir() and _hash(path.name):plans.add(path.name)
   else:invalid+=1
 if transcripts.exists():
  for path in transcripts.iterdir():
   if path.is_file() and path.suffix==".json" and _hash(path.stem):plans.add(path.stem)
   elif not path.name.startswith(".pending-"):invalid+=1
 if receipts.exists():
  for path in receipts.iterdir():
   if path.name.startswith(".pending-"):continue
   try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_transcript_receipt(item)
   except (OSError,json.JSONDecodeError,ValueError):invalid+=1;continue
   if not path.is_file() or path.suffix!=".json" or path.stem!=item["receipt_sha256"]:invalid+=1;continue
   plans.add(item["plan_sha256"])
 entries=[inspect_mutation_recovery(base,plan) for plan in sorted(plans)];counts={status:sum(entry["status"]==status for entry in entries) for status in ("complete","incomplete","corrupt")}
 unsigned={"schema":"ailig.mutation-recovery-inventory/0.1","entries":entries,"counts":counts,"invalid_entries":invalid,"read_only":True}
 return validate_mutation_recovery_inventory({**unsigned,"inventory_sha256":canonical_hash(unsigned)})
