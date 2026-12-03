//! Pure, immutable mutation approval state transitions.
use crate::{TicketConsumer, canonical_hash, validate};
use serde_json::{Value, json};
use std::path::Path;

pub fn initial_mutation_state(plan: &Value) -> Result<Value, String> {
    validate("mutation-plan", plan)?;
    let mut state = json!({"schema":"ailig.mutation-state/0.1","plan_sha256":plan["plan_sha256"],"state":"planned","previous_state":null,"sequence":0,"predecessor_sha256":null,"authority_sha256":null});
    state["state_sha256"] = Value::String(canonical_hash(&state)?);
    validate("mutation-state", &state)?;
    Ok(state)
}

pub fn advance_mutation_state(
    current: &Value,
    target: &str,
    authority_sha256: Option<&str>,
) -> Result<Value, String> {
    validate("mutation-state", current)?;
    let allowed = matches!(
        (current["state"].as_str(), target),
        (Some("planned"), "approved" | "rejected")
            | (Some("approved"), "commit-ready" | "rejected")
            | (Some("commit-ready"), "simulated" | "rejected")
    );
    if !allowed {
        return Err("invalid mutation state transition".into());
    }
    if matches!(target, "approved" | "commit-ready" | "rejected") != authority_sha256.is_some() {
        return Err("transition authority mismatch".into());
    }
    let mut next = json!({"schema":"ailig.mutation-state/0.1","plan_sha256":current["plan_sha256"],"state":target,"previous_state":current["state"],"sequence":current["sequence"].as_u64().expect("sequence")+1,"predecessor_sha256":current["state_sha256"],"authority_sha256":authority_sha256});
    next["state_sha256"] = Value::String(canonical_hash(&next)?);
    validate("mutation-state", &next)?;
    Ok(next)
}

pub fn authorize_mutation_state(
    root: impl AsRef<Path>,
    plan: &Value,
    current: &Value,
    ticket: &Value,
    now: u64,
) -> Result<Value, String> {
    validate("mutation-plan", plan)?;
    validate("mutation-state", current)?;
    if current["plan_sha256"] != plan["plan_sha256"] {
        return Err("mutation state does not belong to plan".into());
    }
    let receipt = TicketConsumer::new(root)?.consume(
        ticket,
        now,
        ticket["principal"]
            .as_str()
            .ok_or("invalid ticket principal")?,
        plan["target"].as_str().expect("validated target"),
        "namespace.bind",
    )?;
    advance_mutation_state(
        current,
        "approved",
        Some(
            receipt["consumption_sha256"]
                .as_str()
                .expect("receipt hash"),
        ),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{IdempotencyJournal, derive_idempotency_key, plan_namespace_bind};
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn transition_chain_rejects_skips_and_terminal_replay() {
        let root = std::env::temp_dir().join(format!(
            "ailig-mutation-state-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let request = json!({"generation":"5".repeat(64)});
        let key =
            derive_idempotency_key(&"4".repeat(64), "namespace.bind", "games.pokemon", &request)
                .unwrap();
        let (reservation, _) = IdempotencyJournal::new(&root)
            .unwrap()
            .reserve(&key, 100)
            .unwrap();
        let plan = plan_namespace_bind(&reservation, None, &request).unwrap();
        let planned = initial_mutation_state(&plan).unwrap();
        assert!(advance_mutation_state(&planned, "commit-ready", None).is_err());
        let rejected = advance_mutation_state(&planned, "rejected", Some(&"7".repeat(64))).unwrap();
        assert!(advance_mutation_state(&rejected, "approved", Some(&"6".repeat(64))).is_err());
        std::fs::remove_dir_all(root).unwrap();
    }
}
