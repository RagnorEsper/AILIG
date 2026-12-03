//! Pure derivation of bounded retry schedules.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};

pub fn plan_retry(policy: &Value, outcome: &Value) -> Result<Value, String> {
    validate("retry-policy", policy)?;
    validate("effect-outcome", outcome)?;
    if policy["operation"] != outcome["operation"] {
        return Err("retry policy operation mismatch".into());
    }
    let (decision, reason, delays) = if outcome["status"] == "ok" {
        ("stop", "success", vec![])
    } else {
        let code = outcome["error"]["code"].as_str().expect("validated code");
        let allowed = outcome["error"]["retryable"] == true
            && policy["retryable_codes"]
                .as_array()
                .expect("validated codes")
                .iter()
                .any(|item| item == code);
        if !allowed {
            ("stop", "non_retryable", vec![])
        } else {
            let mut delays = Vec::new();
            let mut delay = policy["initial_delay_ms"]
                .as_u64()
                .expect("validated delay");
            let maximum = policy["max_delay_ms"].as_u64().expect("validated maximum");
            let multiplier = policy["backoff_multiplier"]
                .as_u64()
                .expect("validated multiplier");
            for _ in 1..policy["max_attempts"].as_u64().expect("validated attempts") {
                delays.push(delay.min(maximum));
                delay = delay.saturating_mul(multiplier).min(maximum)
            }
            ("retry", "transient", delays)
        }
    };
    let mut plan = json!({"schema":"ailig.retry-plan/0.1","policy_sha256":policy["policy_sha256"],"outcome_sha256":outcome["outcome_sha256"],"decision":decision,"reason":reason,"delays_ms":delays});
    plan["plan_sha256"] = Value::String(canonical_hash(&plan)?);
    validate("retry-plan", &plan)?;
    Ok(plan)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn plans_without_io() {
        let policy: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/bounded.retry-policy.json"
        ))
        .unwrap();
        let success: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/success.effect-outcome.json"
        ))
        .unwrap();
        assert_eq!(plan_retry(&policy, &success).unwrap()["decision"], "stop");
        let mut transient = json!({"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":"3333333333333333333333333333333333333333333333333333333333333333","status":"error","effect":null,"error":{"code":"store_unavailable","retryable":true}});
        transient["outcome_sha256"] = Value::String(canonical_hash(&transient).unwrap());
        assert_eq!(
            plan_retry(&policy, &transient).unwrap()["delays_ms"],
            json!([250, 500])
        );
    }
}
