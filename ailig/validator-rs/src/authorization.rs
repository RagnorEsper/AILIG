//! Pure authorization policy evaluation; no effects are executed here.

use serde_json::{Value, json};

use crate::{canonical_hash, validate};

pub fn decide_authorization(
    acceptance: &Value,
    policy: &Value,
    capability: &str,
) -> Result<Value, String> {
    let mut reasons = Vec::new();
    if acceptance["principal"] != policy["owner"] {
        reasons.push("principal_mismatch");
    }
    if acceptance["action"] != capability {
        reasons.push("action_mismatch");
    }
    if !policy["capabilities"]
        .as_array()
        .is_some_and(|values| values.iter().any(|value| value == capability))
    {
        reasons.push("capability_not_granted");
    }
    let mut decision = json!({
        "schema": "ailig.authorization-decision/0.1",
        "acceptance": acceptance,
        "policy": policy,
        "capability": capability,
        "allowed": reasons.is_empty(),
        "reasons": reasons,
    });
    decision["decision_sha256"] = Value::String(canonical_hash(&decision)?);
    validate("authorization-decision", &decision)?;
    Ok(decision)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rust_decision_matches_canonical_fixture() {
        let expected: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/allowed.authorization-decision.json"
        ))
        .unwrap();
        let actual = decide_authorization(
            &expected["acceptance"],
            &expected["policy"],
            "namespace.read",
        )
        .unwrap();
        assert_eq!(actual, expected);
    }
}
