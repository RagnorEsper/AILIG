"""Canonical end-to-end transcript for a fully simulated mutation."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from ailig.mutation_commit_journal import MutationCommitJournal
from ailig.mutation_state_journal import MutationStateJournal
from ailig.mutation_transcript_journal import MutationTranscriptJournal
from ailig.mutation_transcript_receipt_journal import MutationTranscriptReceiptJournal
from ailig.validator import canonical_hash,validate_mutation_commit_intent,validate_mutation_commit_outcome,validate_mutation_plan,validate_mutation_precondition_evidence,validate_mutation_state,validate_mutation_transcript,validate_mutation_transcript_receipt,validate_read_effect

def build_simulated_mutation_transcript(plan:dict[str,Any],planned:dict[str,Any],approved:dict[str,Any],read_effect:dict[str,Any],evidence:dict[str,Any],ready:dict[str,Any],intent:dict[str,Any],outcome:dict[str,Any])->dict[str,Any]:
 validate_mutation_plan(plan);[validate_mutation_state(x) for x in (planned,approved,ready)];validate_read_effect(read_effect);validate_mutation_precondition_evidence(evidence);validate_mutation_commit_intent(intent);validate_mutation_commit_outcome(outcome)
 if [planned["state"],approved["state"],ready["state"]]!=["planned","approved","commit-ready"] or approved["predecessor_sha256"]!=planned["state_sha256"] or ready["predecessor_sha256"]!=approved["state_sha256"]:raise ValueError("mutation state chain mismatch")
 if any(x["plan_sha256"]!=plan["plan_sha256"] for x in (planned,approved,ready,evidence,intent)):raise ValueError("mutation transcript plan mismatch")
 if read_effect["effect_sha256"]!=evidence["read_effect_sha256"] or evidence["evidence_sha256"]!=ready["authority_sha256"] or ready["state_sha256"]!=intent["state_sha256"] or intent["intent_sha256"]!=outcome["intent_sha256"] or outcome["status"]!="simulated" or outcome["changed"] is not False:raise ValueError("mutation transcript binding mismatch")
 events=[{"kind":kind,"sha256":value[key]} for kind,value,key in [("plan",plan,"plan_sha256"),("state.planned",planned,"state_sha256"),("state.approved",approved,"state_sha256"),("read-effect",read_effect,"effect_sha256"),("precondition-evidence",evidence,"evidence_sha256"),("state.commit-ready",ready,"state_sha256"),("commit-intent",intent,"intent_sha256"),("commit-outcome",outcome,"outcome_sha256")]]
 unsigned={"schema":"ailig.mutation-transcript/0.1","plan_sha256":plan["plan_sha256"],"events":events,"result":"simulated","changed":False}
 return validate_mutation_transcript({**unsigned,"transcript_sha256":canonical_hash(unsigned)})

def build_simulated_mutation_transcript_from_journals(root:str|Path,plan:dict[str,Any],read_effect:dict[str,Any],evidence:dict[str,Any])->dict[str,Any]:
 """Reconstruct only from a complete, validated state/commit journal chain."""
 validate_mutation_plan(plan);validate_read_effect(read_effect);validate_mutation_precondition_evidence(evidence)
 states=MutationStateJournal(root).load(plan["plan_sha256"])
 if len(states)!=3:raise ValueError("mutation transcript requires exactly three durable states")
 commit=MutationCommitJournal(root);commit.recover()
 try:
  intents=[json.loads(path.read_text(encoding="utf-8")) for path in commit.intents.glob("*.json")]
  matching=[item for item in intents if item["plan_sha256"]==plan["plan_sha256"]]
  if len(matching)!=1:raise ValueError("mutation transcript requires one durable intent for its plan")
  intent=matching[0];outcome=json.loads((commit.outcomes/f"{intent['intent_sha256']}.json").read_text(encoding="utf-8"))
 except (OSError,json.JSONDecodeError) as error:raise ValueError("mutation transcript durable commit artifacts unavailable") from error
 return build_simulated_mutation_transcript(plan,states[0],states[1],read_effect,evidence,states[2],intent,outcome)

def persist_simulated_mutation_transcript_from_journals(root:str|Path,plan:dict[str,Any],read_effect:dict[str,Any],evidence:dict[str,Any],*,recorded_at:int)->dict[str,Any]:
 """Reconstruct, durably record, then issue a non-applying receipt."""
 if isinstance(recorded_at,bool) or not isinstance(recorded_at,int) or recorded_at<0:raise ValueError("invalid transcript receipt time")
 transcript=build_simulated_mutation_transcript_from_journals(root,plan,read_effect,evidence)
 durable,created=MutationTranscriptJournal(root).record(transcript)
 unsigned={"schema":"ailig.mutation-transcript-receipt/0.1","plan_sha256":plan["plan_sha256"],"transcript_sha256":durable["transcript_sha256"],"recorded_at":recorded_at,"persisted":True,"created":created,"apply":False,"changed":False}
 receipt=validate_mutation_transcript_receipt({**unsigned,"receipt_sha256":canonical_hash(unsigned)})
 MutationTranscriptReceiptJournal(root).record(receipt)
 return receipt
