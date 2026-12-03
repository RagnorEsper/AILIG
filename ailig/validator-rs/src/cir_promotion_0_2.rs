//! Deterministic, content-addressed readiness gate for CIR 0.2 promotion.

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash};

const BOOLEAN_GATES: &[&str] = &[
    "canonical_parity",
    "diagnostic_parity",
    "dual_bundle_parity",
    "execution_result_parity",
    "full_python_suite",
    "full_rust_suite",
    "tamper_rejection",
    "trace_parity",
];
const MINIMUM_SEMANTIC_CASES: u64 = 100;
const MINIMUM_SEEDED_CASES: u64 = 1_000;

fn observations(value: &Value) -> Result<&Map<String, Value>> {
    let observations = value
        .as_object()
        .ok_or("$.observations: must be an object")?;
    let mut keys = observations.keys().map(String::as_str).collect::<Vec<_>>();
    keys.sort_unstable();
    let mut expected = BOOLEAN_GATES.to_vec();
    expected.extend(["open_blockers", "seeded_cases", "semantic_cases"]);
    expected.sort_unstable();
    if keys != expected {
        return Err("$.observations: fields do not match promotion policy".into());
    }
    for gate in BOOLEAN_GATES {
        if !observations[*gate].is_boolean() {
            return Err(format!("$.observations.{gate}: must be boolean"));
        }
    }
    observations["semantic_cases"]
        .as_u64()
        .ok_or("$.observations.semantic_cases: must be a non-negative integer")?;
    observations["seeded_cases"]
        .as_u64()
        .ok_or("$.observations.seeded_cases: must be a non-negative integer")?;
    let blockers = observations["open_blockers"]
        .as_array()
        .ok_or("$.observations.open_blockers: must be an array")?;
    let names = blockers
        .iter()
        .map(|item| {
            item.as_str()
                .filter(|name| !name.is_empty())
                .ok_or_else(|| {
                    "$.observations.open_blockers[]: must be a non-empty string".to_owned()
                })
        })
        .collect::<Result<Vec<_>>>()?;
    let mut canonical = names.clone();
    canonical.sort_unstable();
    canonical.dedup();
    if names != canonical {
        return Err("$.observations.open_blockers: must be unique and sorted".into());
    }
    Ok(observations)
}

fn build_unchecked(raw: &Value) -> Result<Value> {
    let observations = observations(raw)?;
    let mut blockers = BOOLEAN_GATES
        .iter()
        .filter(|gate| observations[**gate] != true)
        .map(|gate| format!("gate.{gate}"))
        .collect::<Vec<_>>();
    if observations["semantic_cases"].as_u64().unwrap() < MINIMUM_SEMANTIC_CASES {
        blockers.push("coverage.semantic_cases".into());
    }
    if observations["seeded_cases"].as_u64().unwrap() < MINIMUM_SEEDED_CASES {
        blockers.push("coverage.seeded_cases".into());
    }
    if !observations["open_blockers"].as_array().unwrap().is_empty() {
        blockers.push("project.open_blockers".into());
    }
    blockers.sort();
    let mut value = json!({
        "schema": "ailig.cir-promotion-evaluation/0.2",
        "candidate": "cir-0.2",
        "compatibility": "cir-0.1",
        "policy": {
            "minimum_semantic_cases": MINIMUM_SEMANTIC_CASES,
            "minimum_seeded_cases": MINIMUM_SEEDED_CASES,
            "required_boolean_gates": BOOLEAN_GATES,
            "require_zero_open_blockers": true,
        },
        "observations": raw,
        "decision": if blockers.is_empty() { "ready" } else { "blocked" },
        "blockers": blockers,
        "read_only": true,
    });
    let identity = canonical_hash(&value)?;
    value
        .as_object_mut()
        .expect("evaluation object")
        .insert("evaluation_sha256".into(), Value::String(identity));
    Ok(value)
}

pub fn build_cir_promotion_evaluation(raw: &Value) -> Result<Value> {
    let value = build_unchecked(raw)?;
    validate_cir_promotion_evaluation(&value)?;
    Ok(value)
}

pub fn validate_cir_promotion_evaluation(value: &Value) -> Result<()> {
    let item = value
        .as_object()
        .ok_or("$: promotion evaluation must be an object")?;
    let mut keys = item.keys().map(String::as_str).collect::<Vec<_>>();
    keys.sort_unstable();
    let expected = [
        "blockers",
        "candidate",
        "compatibility",
        "decision",
        "evaluation_sha256",
        "observations",
        "policy",
        "read_only",
        "schema",
    ];
    if keys != expected {
        return Err("$: invalid CIR promotion evaluation members".into());
    }
    let rebuilt = build_unchecked(&item["observations"])?;
    if rebuilt != *value {
        return Err("$: CIR promotion evaluation mismatch".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn gates(semantic_cases: u64, seeded_cases: u64) -> Value {
        json!({
            "canonical_parity": true,
            "diagnostic_parity": true,
            "dual_bundle_parity": true,
            "execution_result_parity": true,
            "full_python_suite": true,
            "full_rust_suite": true,
            "tamper_rejection": true,
            "trace_parity": true,
            "semantic_cases": semantic_cases,
            "seeded_cases": seeded_cases,
            "open_blockers": [],
        })
    }

    #[test]
    fn coverage_blocks_premature_promotion() {
        let evaluation = build_cir_promotion_evaluation(&gates(9, 100)).unwrap();
        assert_eq!(evaluation["decision"], "blocked");
        assert_eq!(
            evaluation["blockers"],
            json!(["coverage.seeded_cases", "coverage.semantic_cases"])
        );
    }

    #[test]
    fn every_gate_is_required_for_readiness() {
        let evaluation = build_cir_promotion_evaluation(&gates(100, 1_000)).unwrap();
        assert_eq!(evaluation["decision"], "ready");
        assert!(evaluation["blockers"].as_array().unwrap().is_empty());
    }
}
