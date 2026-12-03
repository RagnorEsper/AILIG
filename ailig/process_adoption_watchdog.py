"""Pure watchdog policy for process-adoption inventory transitions."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_process_adoption_inventory_diff,validate_task_process_adoption_watchdog_evaluation
def build_task_process_adoption_watchdog_evaluation(diff:dict[str,Any])->dict[str,Any]:
 diff=validate_task_process_adoption_inventory_diff(diff);alerts=[]
 for transition in diff["transitions"]:
  kind,status=transition["kind"],transition["to_status"]
  if kind=="removed":severity,reason,route="critical","chain-removed","operator"
  elif status in {"termination-pending:reused-or-changed","resolved-conflict"}:severity,reason,route="critical","identity-conflict","operator"
  elif status=="termination-pending:gone":severity,reason,route="warning","terminal-outcome-missing","operator"
  elif status in {"termination-pending","termination-pending:running","pending"}:severity,reason,route="warning","termination-pending","orchestrator"
  elif kind=="added":severity,reason,route="info","chain-added","orchestrator"
  else:severity,reason,route="info","state-changed","orchestrator"
  alerts.append({"adoption_request_sha256":transition["adoption_request_sha256"],"severity":severity,"reason":reason,"route":route,"action":"notify-only"})
 counts={level:sum(alert["severity"]==level for alert in alerts) for level in ("info","warning","critical")};counts["total"]=len(alerts);overall=next((level for level in ("critical","warning","info") if counts[level]),"none");unsigned={"schema":"ailig.task-process-adoption-watchdog-evaluation/0.1","inventory_diff_sha256":diff["diff_sha256"],"severity":overall,"alerts":alerts,"counts":counts,"effect":False,"read_only":True}
 return validate_task_process_adoption_watchdog_evaluation({**unsigned,"evaluation_sha256":canonical_hash(unsigned)})
