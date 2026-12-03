//! Canonical success/failure envelope for typed CIR 0.2 execution.

use serde_json::{Value, json};

use crate::{Result, canonical_hash, execute_typed_function_body};

fn finish(mut unsigned: Value) -> Result<Value> {
    let identity = canonical_hash(&unsigned)?;
    unsigned
        .as_object_mut()
        .expect("outcome object")
        .insert("outcome_sha256".into(), Value::String(identity));
    validate_typed_execution_outcome(&unsigned)?;
    Ok(unsigned)
}

fn failure(
    subject_sha256: &str,
    arguments_sha256: &str,
    phase: &str,
    code: &str,
    operation: Option<&str>,
) -> Result<Value> {
    finish(json!({
        "schema": "ailig.typed-execution-outcome/0.2",
        "subject_sha256": subject_sha256,
        "arguments_sha256": arguments_sha256,
        "status": "failed",
        "receipt": null,
        "failure": {"phase": phase, "code": code, "operation": operation},
        "effects": [],
        "read_only": true,
    }))
}

pub fn execute_typed_function_body_outcome(body: &Value, arguments: &[Value]) -> Result<Value> {
    let subject_sha256 = canonical_hash(body)?;
    let arguments_value = Value::Array(arguments.to_vec());
    let arguments_sha256 = canonical_hash(&arguments_value)?;
    if crate::typed_function_body_0_2::validate_typed_function_body(body).is_err() {
        return failure(
            &subject_sha256,
            &arguments_sha256,
            "validation",
            "invalid_body",
            None,
        );
    }
    match execute_typed_function_body(body, arguments) {
        Ok(receipt) => finish(json!({
            "schema": "ailig.typed-execution-outcome/0.2",
            "subject_sha256": subject_sha256,
            "arguments_sha256": arguments_sha256,
            "status": "succeeded",
            "receipt": receipt,
            "failure": null,
            "effects": [],
            "read_only": true,
        })),
        Err(error) if error.contains("overflow") => {
            let operation = error.split_once(':').map(|(operation, _)| operation);
            failure(
                &subject_sha256,
                &arguments_sha256,
                "execution",
                "arithmetic_overflow",
                operation,
            )
        }
        Err(_) => failure(
            &subject_sha256,
            &arguments_sha256,
            "argument",
            "invalid_arguments",
            None,
        ),
    }
}

pub fn validate_typed_execution_outcome(value: &Value) -> Result<()> {
    let item = value
        .as_object()
        .ok_or("$: typed execution outcome must be an object")?;
    let mut keys = item.keys().map(String::as_str).collect::<Vec<_>>();
    keys.sort_unstable();
    let expected = [
        "arguments_sha256",
        "effects",
        "failure",
        "outcome_sha256",
        "read_only",
        "receipt",
        "schema",
        "status",
        "subject_sha256",
    ];
    if keys != expected
        || item["schema"] != "ailig.typed-execution-outcome/0.2"
        || item["read_only"] != true
        || item["effects"] != json!([])
    {
        return Err("$: invalid typed execution outcome contract".into());
    }
    match item["status"].as_str() {
        Some("succeeded") => {
            if !item["failure"].is_null() {
                return Err("$: success outcome cannot contain failure".into());
            }
            crate::cir_executor_0_2::validate_typed_execution_receipt(&item["receipt"])?;
        }
        Some("failed") => {
            if !item["receipt"].is_null() {
                return Err("$: failure outcome cannot contain receipt".into());
            }
            let evidence = item["failure"]
                .as_object()
                .ok_or("$.failure: must be an object")?;
            let mut evidence_keys = evidence.keys().map(String::as_str).collect::<Vec<_>>();
            evidence_keys.sort_unstable();
            if evidence_keys != ["code", "operation", "phase"] {
                return Err("$.failure: invalid members".into());
            }
            let pair = (evidence["phase"].as_str(), evidence["code"].as_str());
            if !matches!(
                pair,
                (Some("validation"), Some("invalid_body"))
                    | (Some("argument"), Some("invalid_arguments"))
                    | (Some("execution"), Some("arithmetic_overflow"))
            ) {
                return Err("$.failure: unknown typed execution failure".into());
            }
            if !evidence["operation"].is_null()
                && evidence["operation"]
                    .as_str()
                    .filter(|value| !value.is_empty())
                    .is_none()
            {
                return Err("$.failure.operation: invalid identity".into());
            }
        }
        _ => return Err("$.status: invalid outcome status".into()),
    }
    let declared = item["outcome_sha256"]
        .as_str()
        .ok_or("$.outcome_sha256: must be a string")?;
    let mut unsigned = item.clone();
    unsigned.remove("outcome_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.outcome_sha256: typed execution outcome identity mismatch".into());
    }
    Ok(())
}
