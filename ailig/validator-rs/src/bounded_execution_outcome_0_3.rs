//! Total structured outcomes for bounded AILIG CIR 0.3 execution.

use crate::{Result, canonical_hash};
use serde_json::{Value, json};

fn failure(phase: &str, code: &str, detail: &str) -> Value {
    json!({"phase":phase,"code":code,"detail":detail})
}
fn classify(message: &str) -> Value {
    if message.contains("argument count") {
        failure(
            "arguments",
            "wrong_arity",
            "argument count differs from parameters",
        )
    } else if message.contains("$.arguments")
        || message.contains("base64url")
        || message.contains("UTF-8 capacity")
        || message.contains("string exceeds")
        || message.contains("u64 integer")
        || message.contains("must be boolean")
    {
        failure(
            "arguments",
            "invalid_value",
            "argument does not inhabit its declared bounded type",
        )
    } else if message.contains("execution limit") {
        failure(
            "resources",
            "invalid_limit",
            "live capacity limit is outside the supported range",
        )
    } else if message.contains("capacity exceeds") || message.contains("memory limit") {
        failure(
            "resources",
            "capacity_exceeded",
            "declared live capacity exceeds the supplied limit",
        )
    } else if message.contains("division by zero") {
        let domain = if message.contains("i64") {
            "i64"
        } else {
            "u64"
        };
        failure(
            "execution",
            "division_by_zero",
            &format!("checked {domain} division has zero divisor"),
        )
    } else if message.contains("arithmetic overflow") {
        let domain = if message.contains("i64") {
            "i64"
        } else {
            "u64"
        };
        failure(
            "execution",
            "arithmetic_overflow",
            &format!("checked {domain} arithmetic exceeded its domain"),
        )
    } else {
        failure(
            "execution",
            "internal_error",
            "validated bounded execution failed unexpectedly",
        )
    }
}
pub fn execute_typed_function_body_outcome_0_3(
    body: &Value,
    arguments: &Value,
    limit: &Value,
) -> Result<Value> {
    let body_input_sha256 = canonical_hash(body)?;
    let body_sha256 = body
        .get("body_sha256")
        .filter(|value| value.is_string())
        .cloned()
        .unwrap_or(Value::Null);
    let mut failed = None;
    let mut receipt = None;
    if crate::typed_function_body_0_3::validate_typed_function_body_0_3(body).is_err() {
        failed = Some(failure(
            "validation",
            "invalid_body",
            "typed function body validation failed",
        ));
    }
    let numeric_limit = limit
        .as_u64()
        .filter(|value| *value > 0 && *value <= i64::MAX as u64);
    if failed.is_none() && numeric_limit.is_none() {
        failed = Some(failure(
            "resources",
            "invalid_limit",
            "live capacity limit is outside the supported range",
        ));
    }
    let argument_array = arguments.as_array();
    if failed.is_none() && argument_array.is_none() {
        failed = Some(failure(
            "arguments",
            "invalid_container",
            "arguments must be an array",
        ));
    }
    if failed.is_none() {
        match crate::bounded_executor_0_3::execute_typed_function_body_0_3(
            body,
            argument_array.unwrap(),
            numeric_limit.unwrap(),
        ) {
            Ok(value) => receipt = Some(value),
            Err(error) => failed = Some(classify(&error)),
        }
    }
    let mut outcome = json!({"schema":"ailig.bounded-execution-outcome/0.3","body_input_sha256":body_input_sha256,"body_sha256":body_sha256,"arguments":arguments,"max_live_capacity_bytes":limit,"status":if failed.is_some(){"failed"}else{"succeeded"},"read_only":true});
    if let Some(value) = failed {
        outcome["failure"] = value
    } else {
        outcome["receipt"] = receipt.ok_or("receipt missing")?
    }
    let identity = canonical_hash(&outcome)?;
    outcome
        .as_object_mut()
        .ok_or("outcome must be object")?
        .insert("outcome_sha256".into(), Value::String(identity));
    Ok(outcome)
}
pub fn validate_bounded_execution_outcome_0_3(outcome: &Value, body: &Value) -> Result<()> {
    let expected = execute_typed_function_body_outcome_0_3(
        body,
        &outcome["arguments"],
        &outcome["max_live_capacity_bytes"],
    )?;
    if &expected != outcome {
        return Err("bounded execution outcome mismatch".into());
    }
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn invalid_body_is_total_and_hash_bound() {
        let body = json!({"schema":"invalid","body_sha256":"declared"});
        let outcome =
            execute_typed_function_body_outcome_0_3(&body, &json!([]), &json!(32)).unwrap();
        assert_eq!(outcome["status"], "failed");
        assert_eq!(outcome["failure"]["code"], "invalid_body");
        assert_ne!(outcome["body_input_sha256"], outcome["body_sha256"]);
    }
}
