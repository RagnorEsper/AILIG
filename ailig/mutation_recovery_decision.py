"""Build a read-only recovery decision from an explicitly bound scan selection."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_mutation_recovery_decision,validate_mutation_recovery_scan_selection

def decide_mutation_recovery(selection:dict[str,Any])->dict[str,Any]:
 validate_mutation_recovery_scan_selection(selection);records=selection["records"];identities=sorted(record["record_sha256"] for record in records);inventory=None
 if not records:status,reason="blocked","no_matching_record"
 elif any(record["session"]["result"]!="stable" for record in records):status,reason="blocked","unstable_scan"
 else:
  inventories={record["session"]["inventory"]["inventory_sha256"] for record in records}
  if len(inventories)!=1:status,reason="blocked","conflicting_inventory"
  else:status,reason,inventory="ready","stable_inventory",records[0]["session"]["inventory"]
 unsigned={"schema":"ailig.mutation-recovery-decision/0.1","selection_sha256":selection["selection_sha256"],"status":status,"reason":reason,"record_sha256s":identities,"inventory":inventory,"read_only":True}
 return validate_mutation_recovery_decision({**unsigned,"decision_sha256":canonical_hash(unsigned)})
