//! Pure two-phase commit protocol; deliberately incapable of writes.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn prepare_commit_intent(
    plan: &Value,
    state: &Value,
    evidence: &Value,
    issued_at: u64,
    ttl: u64,
) -> Result<Value, String> {
    validate("mutation-plan", plan)?;
    validate("mutation-state", state)?;
    validate("mutation-precondition-evidence", evidence)?;
    if state["state"] != "commit-ready"
        || state["plan_sha256"] != plan["plan_sha256"]
        || state["authority_sha256"] != evidence["evidence_sha256"]
    {
        return Err("commit intent inputs are not bound".into());
    }
    if evidence["matches"] != true
        || issued_at < evidence["observed_at"].as_u64().expect("time")
        || issued_at > evidence["valid_until"].as_u64().expect("time")
    {
        return Err("commit evidence is not fresh".into());
    }
    if !(1..=10).contains(&ttl) {
        return Err("commit intent ttl must be between 1 and 10 seconds".into());
    }
    let mut intent = json!({"schema":"ailig.mutation-commit-intent/0.1","plan_sha256":plan["plan_sha256"],"state_sha256":state["state_sha256"],"evidence_sha256":evidence["evidence_sha256"],"target":plan["target"],"expected_generation":evidence["observed_generation"],"new_generation":plan["request"]["generation"],"issued_at":issued_at,"expires_at":issued_at+ttl,"apply":false});
    intent["intent_sha256"] = Value::String(canonical_hash(&intent)?);
    validate("mutation-commit-intent", &intent)?;
    Ok(intent)
}
pub fn resolve_commit_intent(
    intent: &Value,
    observed_generation: Option<&str>,
    completed_at: u64,
) -> Result<Value, String> {
    validate("mutation-commit-intent", intent)?;
    let fresh = completed_at >= intent["issued_at"].as_u64().expect("time")
        && completed_at <= intent["expires_at"].as_u64().expect("time");
    let matches = intent["expected_generation"].as_str() == observed_generation;
    let (status, reason) = if fresh && matches {
        ("simulated", None)
    } else if !fresh {
        ("aborted", Some("expired"))
    } else {
        ("aborted", Some("precondition_changed"))
    };
    let mut outcome = json!({"schema":"ailig.mutation-commit-outcome/0.1","intent_sha256":intent["intent_sha256"],"status":status,"reason":reason,"observed_generation":observed_generation,"completed_at":completed_at,"changed":false});
    outcome["outcome_sha256"] = Value::String(canonical_hash(&outcome)?);
    validate("mutation-commit-outcome", &outcome)?;
    Ok(outcome)
}
