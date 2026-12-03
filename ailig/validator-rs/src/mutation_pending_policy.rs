//! Explicit policy for pending, non-applying commit intents.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn plan_pending_action(
    intent: &Value,
    requested_action: &str,
    observed_at: u64,
) -> Result<Value, String> {
    validate("mutation-commit-intent", intent)?;
    if !matches!(requested_action, "inspect" | "abort-simulated") {
        return Err("unsupported pending action".into());
    }
    let status = if observed_at > intent["expires_at"].as_u64().expect("time") {
        "expired"
    } else {
        "pending"
    };
    let allowed = requested_action == "inspect" || status == "expired";
    let reason = if allowed {
        None
    } else {
        Some("intent_not_expired")
    };
    let mut action = json!({"schema":"ailig.mutation-pending-action/0.1","intent_sha256":intent["intent_sha256"],"intent_status":status,"requested_action":requested_action,"allowed":allowed,"reason":reason,"observed_at":observed_at,"apply":false});
    action["action_sha256"] = Value::String(canonical_hash(&action)?);
    validate("mutation-pending-action", &action)?;
    Ok(action)
}
