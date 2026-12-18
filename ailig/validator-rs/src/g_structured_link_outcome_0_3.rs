//! Total hash-bound outcome for structured package linking 0.3.
use crate::{Result, canonical_hash, link_g_structured_packages_0_3};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
fn failure(phase: &str, code: &str, detail: &str) -> Value {
    json!({"phase":phase,"code":code,"detail":detail})
}
fn classify(message: &str) -> Value {
    if message.starts_with("undeclared package call:") {
        failure(
            "import",
            "undeclared_call",
            "package call requires an explicit import",
        )
    } else if message.contains("inventory") {
        failure(
            "resolution",
            "invalid_inventory",
            "resolved package inventory differs from lock",
        )
    } else if message.contains("identity differs") {
        failure(
            "resolution",
            "identity_mismatch",
            "resolved package identity differs from lock",
        )
    } else if message.contains("not locked") {
        failure(
            "import",
            "package_not_locked",
            "import package is absent from lock",
        )
    } else if message.contains("lock") {
        failure(
            "lock",
            "invalid_lock",
            "package lock validation or binding failed",
        )
    } else if message.contains("not exported") {
        failure(
            "import",
            "function_not_exported",
            "imported function is not exported",
        )
    } else if message.contains("signature mismatch") {
        failure(
            "import",
            "signature_mismatch",
            "import signature differs from package artifact",
        )
    } else if message.contains("collides") {
        failure(
            "link",
            "symbol_collision",
            "qualified package symbol collides with root",
        )
    } else {
        failure(
            "link",
            "link_failed",
            "validated inputs could not be linked",
        )
    }
}
pub fn link_g_structured_packages_outcome_0_3(
    source: &Value,
    lock: &Value,
    resolved: &Value,
) -> Result<Value> {
    let bytes = source.as_str().unwrap_or("").as_bytes();
    let mut value = json!({"schema":"ailig.structured-package-link-outcome/0.3","source_sha256":format!("{:x}",Sha256::digest(bytes)),"lock_input_sha256":canonical_hash(lock)?,"resolved_input_sha256":canonical_hash(resolved)?,"read_only":true});
    let (link, problem) = if !source.is_string() {
        (
            Value::Null,
            failure("source", "invalid_source", "source must be UTF-8 text"),
        )
    } else if !resolved.is_object() {
        (
            Value::Null,
            failure(
                "resolution",
                "invalid_inventory",
                "resolved packages must be an object",
            ),
        )
    } else {
        let packages = resolved
            .as_object()
            .unwrap()
            .iter()
            .map(|(k, v)| (k.clone(), v.clone()))
            .collect::<BTreeMap<_, _>>();
        match link_g_structured_packages_0_3(source.as_str().unwrap(), lock, &packages) {
            Ok(link) => (link, Value::Null),
            Err(message) => (Value::Null, classify(&message)),
        }
    };
    value["status"] = json!(if problem.is_null() {
        "succeeded"
    } else {
        "failed"
    });
    value["link"] = link;
    value["failure"] = problem;
    value["outcome_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_g_structured_package_link_outcome_0_3(
    value: &Value,
    source: &Value,
    lock: &Value,
    resolved: &Value,
) -> Result<()> {
    if value != &link_g_structured_packages_outcome_0_3(source, lock, resolved)? {
        return Err("structured package link outcome mismatch".into());
    }
    Ok(())
}
