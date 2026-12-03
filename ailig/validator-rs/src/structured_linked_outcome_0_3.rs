//! Total hash-bound outcomes for structured linked AILIG 0.3.
use crate::{
    Result, canonical_hash, execute_structured_linked_module_bounded_0_3,
    validate_structured_linked_execution_limits_0_3, validate_structured_linked_module_0_3,
};
use serde_json::{Map, Value, json};
fn failure(phase: &str, code: &str, detail: &str) -> Value {
    json!({"phase":phase,"code":code,"detail":detail})
}
fn classify(message: &str) -> Value {
    if message.contains("division by zero") {
        let name = message.split_whitespace().next().unwrap_or("integer");
        failure(
            "execution",
            "division_by_zero",
            &format!("checked {name} division has zero divisor"),
        )
    } else if message.contains("arithmetic overflow") {
        failure(
            "execution",
            "arithmetic_overflow",
            "checked arithmetic exceeded its domain",
        )
    } else if message.contains("entrypoint") {
        failure(
            "entrypoint",
            "invalid_entrypoint",
            "entrypoint is not an exported linked function",
        )
    } else if let Some(code) = message.strip_prefix("resource:") {
        failure(
            "resources",
            code,
            "structured linked execution budget was exceeded",
        )
    } else if message.contains("argument") {
        failure(
            "arguments",
            "invalid_arguments",
            "arguments differ from the entry signature",
        )
    } else {
        failure(
            "execution",
            "internal_error",
            "validated linked execution failed unexpectedly",
        )
    }
}
pub fn execute_structured_linked_module_outcome_0_3(
    linked: &Value,
    entrypoint: &Value,
    arguments: &Value,
    limits: &Value,
) -> Result<Value> {
    let mut base = Map::new();
    base.insert(
        "schema".into(),
        json!("ailig.structured-linked-execution-outcome/0.3"),
    );
    base.insert("linked_input_sha256".into(), json!(canonical_hash(linked)?));
    base.insert(
        "linked_sha256".into(),
        linked
            .get("linked_sha256")
            .filter(|value| value.is_string())
            .cloned()
            .unwrap_or(Value::Null),
    );
    base.insert("entrypoint".into(), entrypoint.clone());
    base.insert("arguments".into(), arguments.clone());
    base.insert("limits".into(), limits.clone());
    base.insert("read_only".into(), json!(true));
    let mut receipt = Value::Null;
    let mut failed = None;
    if validate_structured_linked_module_0_3(linked).is_err() {
        failed = Some(failure(
            "validation",
            "invalid_linked",
            "structured linked module validation failed",
        ));
    }
    if failed.is_none() && validate_structured_linked_execution_limits_0_3(limits).is_err() {
        failed = Some(failure(
            "resources",
            "invalid_limits",
            "structured linked limits validation failed",
        ));
    }
    let name = entrypoint.as_str();
    if failed.is_none() && name.is_none() {
        failed = Some(failure(
            "entrypoint",
            "invalid_entrypoint",
            "entrypoint must be a string",
        ));
    }
    let args = arguments.as_array();
    if failed.is_none() && args.is_none() {
        failed = Some(failure(
            "arguments",
            "invalid_container",
            "arguments must be an array",
        ));
    }
    if failed.is_none() {
        match execute_structured_linked_module_bounded_0_3(
            linked,
            name.unwrap(),
            args.unwrap(),
            limits,
        ) {
            Ok(value) => receipt = value,
            Err(message) => failed = Some(classify(&message)),
        }
    }
    base.insert(
        "status".into(),
        json!(if failed.is_none() {
            "succeeded"
        } else {
            "failed"
        }),
    );
    base.insert("receipt".into(), receipt);
    base.insert("failure".into(), failed.unwrap_or(Value::Null));
    let identity = canonical_hash(&Value::Object(base.clone()))?;
    base.insert("outcome_sha256".into(), json!(identity));
    Ok(Value::Object(base))
}
pub fn validate_structured_linked_execution_outcome_0_3(
    value: &Value,
    linked: &Value,
) -> Result<()> {
    let expected = execute_structured_linked_module_outcome_0_3(
        linked,
        &value["entrypoint"],
        &value["arguments"],
        &value["limits"],
    )?;
    if value != &expected {
        return Err("structured linked outcome mismatch".into());
    }
    Ok(())
}
