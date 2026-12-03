//! Pure mutation precondition observation and commit-readiness preparation.
use crate::{advance_mutation_state, canonical_hash, validate};
use serde_json::{Value, json};

pub fn evaluate_mutation_precondition(
    plan: &Value,
    read_effect: &Value,
    observed_at: u64,
    ttl: u64,
) -> Result<Value, String> {
    validate("mutation-plan", plan)?;
    validate("read-effect", read_effect)?;
    if read_effect["namespace"] != plan["target"] {
        return Err("precondition read scope mismatch".into());
    }
    if !(1..=30).contains(&ttl) {
        return Err("precondition evidence ttl must be between 1 and 30 seconds".into());
    }
    let expected = plan["precondition"]["current_generation"].as_str();
    let observed_generation = read_effect["generation"]
        .as_str()
        .expect("validated generation");
    let mut evidence = json!({"schema":"ailig.mutation-precondition-evidence/0.1","plan_sha256":plan["plan_sha256"],"read_effect_sha256":read_effect["effect_sha256"],"expected_generation":plan["precondition"]["current_generation"],"observed_generation":observed_generation,"observed_at":observed_at,"valid_until":observed_at+ttl,"matches":expected==Some(observed_generation)});
    evidence["evidence_sha256"] = Value::String(canonical_hash(&evidence)?);
    validate("mutation-precondition-evidence", &evidence)?;
    Ok(evidence)
}

pub fn prepare_commit_ready(
    plan: &Value,
    current: &Value,
    evidence: &Value,
    now: u64,
) -> Result<Value, String> {
    validate("mutation-plan", plan)?;
    validate("mutation-state", current)?;
    validate("mutation-precondition-evidence", evidence)?;
    if current["plan_sha256"] != plan["plan_sha256"]
        || evidence["plan_sha256"] != plan["plan_sha256"]
    {
        return Err("precondition evidence scope mismatch".into());
    }
    if evidence["expected_generation"] != plan["precondition"]["current_generation"] {
        return Err("precondition expectation mismatch".into());
    }
    if now < evidence["observed_at"].as_u64().expect("time")
        || now > evidence["valid_until"].as_u64().expect("time")
    {
        return Err("mutation precondition evidence is not fresh".into());
    }
    if evidence["matches"] != true {
        return Err("mutation precondition changed".into());
    }
    advance_mutation_state(
        current,
        "commit-ready",
        Some(evidence["evidence_sha256"].as_str().expect("hash")),
    )
}
