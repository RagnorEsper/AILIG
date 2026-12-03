//! Deterministic namespace read simulation; performs no real effect.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{fs, path::Path};
pub fn simulate_namespace_read(
    root: impl AsRef<Path>,
    consumption: &Value,
) -> Result<Value, String> {
    validate("ticket-consumption", consumption)?;
    if consumption["capability"] != "namespace.read" {
        return Err("simulator supports only namespace.read".into());
    }
    let id = consumption["ticket_sha256"].as_str().expect("hash");
    let durable: Value = serde_json::from_slice(
        &fs::read(
            root.as_ref()
                .join("consumed-tickets")
                .join(format!("{id}.json")),
        )
        .map_err(|_| "durable consumption is unavailable")?,
    )
    .map_err(|_| "durable consumption is unavailable")?;
    if durable != *consumption {
        return Err("consumption does not match durable receipt".into());
    }
    let mut effect = json!({"schema":"ailig.simulated-effect/0.1","consumption_sha256":consumption["consumption_sha256"],"operation":"namespace.read","namespace":consumption["namespace"],"simulated":true,"result":{"exists":true}});
    effect["effect_sha256"] = Value::String(canonical_hash(&effect)?);
    validate("simulated-effect", &effect)?;
    Ok(effect)
}
