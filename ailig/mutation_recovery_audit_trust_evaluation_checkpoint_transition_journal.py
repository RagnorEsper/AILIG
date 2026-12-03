"""Append-only, fork-detecting journal for checkpoint transitions."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.validator import canonical_bytes,validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition

class MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError(ValueError):pass
class MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal:
 def __init__(self,root:str|Path):
  base=Path(root)/"mutation-recovery-audit-trust-evaluation-transitions";self.transitions=base/"transitions";self.predecessors=base/"by-previous";self.transitions.mkdir(parents=True,exist_ok=True);self.predecessors.mkdir(parents=True,exist_ok=True)
 def _read(self,path:Path,message:str)->dict[str,Any]:
  try:item=json.loads(path.read_text(encoding="utf-8"));validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition(item);return item
  except (OSError,json.JSONDecodeError,ValueError) as error:raise MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError(message) from error
 def record(self,transition:dict[str,Any])->tuple[dict[str,Any],bool]:
  validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition(transition);identity=transition["transition_sha256"];path=self.transitions/f"{identity}.json";claim=self.predecessors/f"{transition['previous_checkpoint']['checkpoint_sha256']}.json";descriptor,temporary=tempfile.mkstemp(prefix=".pending-",suffix=".tmp",dir=self.transitions)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(canonical_bytes(transition));stream.flush();os.fsync(stream.fileno())
   try:os.link(temporary,path);created=True
   except FileExistsError:created=False
  finally:
   try:os.unlink(temporary)
   except FileNotFoundError:pass
  if not created:
   existing=self._read(path,"existing checkpoint transition is unavailable")
   if existing!=transition:raise MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError("conflicting checkpoint transition identity already exists")
  try:
   try:os.link(path,claim);claimed=True
   except FileExistsError:claimed=False
  except OSError as error:
   if created:
    try:path.unlink()
    except OSError:pass
   raise MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError("checkpoint transition predecessor claim failed") from error
  if not claimed:
   existing_claim=self._read(claim,"checkpoint transition predecessor claim is corrupt")
   if existing_claim["transition_sha256"]!=identity:
    if created:
     try:path.unlink()
     except OSError:pass
    raise MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError("checkpoint transition fork detected")
  return transition,created
 def recover(self)->list[dict[str,Any]]:
  recovered=[];by_previous={}
  for path in sorted(self.transitions.glob("*.json")):
   item=self._read(path,"checkpoint transition journal is corrupt")
   if path.stem!=item["transition_sha256"]:raise MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError("checkpoint transition journal is corrupt")
   previous=item["previous_checkpoint"]["checkpoint_sha256"]
   if previous in by_previous:raise MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError("checkpoint transition fork detected")
   by_previous[previous]=item;recovered.append(item)
  claims={}
  for path in sorted(self.predecessors.glob("*.json")):
   item=self._read(path,"checkpoint transition predecessor claim is corrupt");previous=item["previous_checkpoint"]["checkpoint_sha256"]
   if path.stem!=previous or previous in claims:raise MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError("checkpoint transition predecessor claim is corrupt")
   claims[previous]=item
  if claims!=by_previous:raise MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError("checkpoint transition journal and predecessor claims diverge")
  return recovered
