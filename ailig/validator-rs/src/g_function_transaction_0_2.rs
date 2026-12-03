//! One-call compile, bind, budget and execute transaction for AILIG-G 0.2.

use serde_json::{Value, json};

use crate::{
    GFunctionDiagnostic, Result, build_linked_execution_limits_0_2,
    build_linked_execution_requirements_0_2, build_linked_module_0_2, canonical_hash,
    compile_g_function_with_source_map_0_2, execute_linked_module_outcome_0_2,
    validate_linked_execution_limits_0_2, validate_linked_execution_outcome_0_2,
    validate_linked_execution_requirements_0_2, validate_linked_module_0_2,
};

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum GFunctionTransactionError {
    Compile(GFunctionDiagnostic),
    Pipeline {
        phase: &'static str,
        code: &'static str,
        message: String,
    },
}

impl From<GFunctionDiagnostic> for GFunctionTransactionError {
    fn from(value: GFunctionDiagnostic) -> Self {
        Self::Compile(value)
    }
}

impl std::fmt::Display for GFunctionTransactionError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Compile(diagnostic) => write!(formatter, "g-parse: {}", diagnostic.message),
            Self::Pipeline {
                phase,
                code,
                message,
            } => write!(formatter, "{phase}:{code}: {message}"),
        }
    }
}

impl std::error::Error for GFunctionTransactionError {}

impl GFunctionTransactionError {
    pub fn as_value(&self) -> Result<Value> {
        let (phase, code, message, diagnostic) = match self {
            Self::Compile(diagnostic) => (
                "g-parse",
                diagnostic.code.as_str(),
                diagnostic.message.as_str(),
                diagnostic.as_value(),
            ),
            Self::Pipeline {
                phase,
                code,
                message,
            } => (*phase, *code, message.as_str(), Value::Null),
        };
        let mut value = json!({
            "schema": "ailig.g-function-transaction-error/0.2",
            "phase": phase,
            "code": code,
            "message": message,
            "diagnostic": diagnostic,
            "retryable": false,
            "read_only": true,
        });
        let identity = canonical_hash(&value)?;
        value
            .as_object_mut()
            .expect("error object")
            .insert("error_sha256".to_owned(), Value::String(identity));
        validate_g_function_transaction_error_0_2(&value)?;
        Ok(value)
    }
}

pub fn validate_g_function_transaction_error_0_2(value: &Value) -> Result<()> {
    let item = value
        .as_object()
        .ok_or_else(|| "$: function transaction error must be an object".to_owned())?;
    let expected = [
        "schema",
        "phase",
        "code",
        "message",
        "diagnostic",
        "retryable",
        "read_only",
        "error_sha256",
    ];
    if item.len() != expected.len() || expected.iter().any(|name| !item.contains_key(*name)) {
        return Err("$: invalid function transaction error members".to_owned());
    }
    if item["schema"] != "ailig.g-function-transaction-error/0.2"
        || item["retryable"] != false
        || item["read_only"] != true
        || item["phase"].as_str().is_none()
        || item["code"].as_str().is_none()
        || item["message"].as_str().is_none()
    {
        return Err("$.schema: unsupported function transaction error".to_owned());
    }
    if item["phase"] == "g-parse" {
        if item["diagnostic"]["schema"] != "ailig.diagnostic/0.1"
            || item["diagnostic"]["phase"] != item["phase"]
            || item["diagnostic"]["code"] != item["code"]
            || item["diagnostic"]["message"] != item["message"]
        {
            return Err("$.diagnostic: compile diagnostic differs from error".to_owned());
        }
    } else if !item["diagnostic"].is_null() {
        return Err("$.diagnostic: pipeline error cannot contain diagnostic".to_owned());
    }
    let declared = item["error_sha256"]
        .as_str()
        .ok_or_else(|| "$.error_sha256: must be a string".to_owned())?;
    let mut unsigned = item.clone();
    unsigned.remove("error_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.error_sha256: transaction error identity mismatch".to_owned());
    }
    Ok(())
}

pub fn validate_g_function_transaction_result_0_2(value: &Value) -> Result<()> {
    let item = value
        .as_object()
        .ok_or_else(|| "$: function transaction result must be an object".to_owned())?;
    let expected = [
        "schema",
        "status",
        "transaction",
        "error",
        "read_only",
        "result_sha256",
    ];
    if item.len() != expected.len() || expected.iter().any(|name| !item.contains_key(*name)) {
        return Err("$: invalid function transaction result members".to_owned());
    }
    if item["schema"] != "ailig.g-function-transaction-result/0.2" || item["read_only"] != true {
        return Err("$.schema: unsupported function transaction result".to_owned());
    }
    match item["status"].as_str() {
        Some("succeeded") => {
            if !item["error"].is_null() {
                return Err("$.error: successful result cannot contain error".to_owned());
            }
            validate_g_function_transaction_0_2(&item["transaction"])?;
        }
        Some("failed") => {
            if !item["transaction"].is_null() {
                return Err("$.transaction: failed result cannot contain transaction".to_owned());
            }
            validate_g_function_transaction_error_0_2(&item["error"])?;
        }
        _ => return Err("$.status: unknown function transaction result status".to_owned()),
    }
    let declared = item["result_sha256"]
        .as_str()
        .ok_or_else(|| "$.result_sha256: must be a string".to_owned())?;
    let mut unsigned = item.clone();
    unsigned.remove("result_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.result_sha256: transaction result identity mismatch".to_owned());
    }
    Ok(())
}

pub fn run_g_function_transaction_0_2(
    source: &str,
    source_name: &str,
    entrypoint: &str,
    arguments: &[Value],
) -> Result<Value> {
    let (status, transaction, error) =
        match compile_link_execute_g_function_0_2(source, source_name, entrypoint, arguments) {
            Ok(transaction) => ("succeeded", transaction, Value::Null),
            Err(error) => ("failed", Value::Null, error.as_value()?),
        };
    let mut result = json!({
        "schema": "ailig.g-function-transaction-result/0.2",
        "status": status,
        "transaction": transaction,
        "error": error,
        "read_only": true,
    });
    let identity = canonical_hash(&result)?;
    result
        .as_object_mut()
        .expect("result object")
        .insert("result_sha256".to_owned(), Value::String(identity));
    validate_g_function_transaction_result_0_2(&result)?;
    Ok(result)
}

pub fn run_g_function_values_0_2(
    source: &str,
    source_name: &str,
    entrypoint: &str,
    values: &[Value],
) -> Result<Value> {
    let arguments = match crate::compile_g_function_0_2(source) {
        Ok((_, bodies)) => {
            let Some(parameters) = bodies
                .get(entrypoint)
                .and_then(|body| body["parameters"].as_array())
            else {
                let error = GFunctionTransactionError::Pipeline {
                    phase: "entrypoint",
                    code: "entrypoint_not_exported",
                    message: "entrypoint is not exported by linked module".to_owned(),
                };
                return total_error_result(error.as_value()?);
            };
            values
                .iter()
                .enumerate()
                .map(|(index, value)| {
                    let (name, identity) = parameters.get(index).map_or_else(
                        || (format!("extra-{index:03}"), "0".repeat(64)),
                        |parameter| {
                            (
                                parameter["name"].as_str().unwrap_or("").to_owned(),
                                parameter["type_sha256"].as_str().unwrap_or("").to_owned(),
                            )
                        },
                    );
                    json!({"name": name, "type_sha256": identity, "value": value})
                })
                .collect::<Vec<_>>()
        }
        Err(diagnostic) => {
            return total_error_result(GFunctionTransactionError::Compile(diagnostic).as_value()?);
        }
    };
    run_g_function_transaction_0_2(source, source_name, entrypoint, &arguments)
}

fn total_error_result(error: Value) -> Result<Value> {
    let mut result = json!({
        "schema": "ailig.g-function-transaction-result/0.2",
        "status": "failed",
        "transaction": null,
        "error": error,
        "read_only": true,
    });
    let identity = canonical_hash(&result)?;
    result
        .as_object_mut()
        .expect("result object")
        .insert("result_sha256".to_owned(), Value::String(identity));
    validate_g_function_transaction_result_0_2(&result)?;
    Ok(result)
}

fn pipeline<T>(
    result: Result<T>,
    phase: &'static str,
    code: &'static str,
) -> std::result::Result<T, GFunctionTransactionError> {
    result.map_err(|message| GFunctionTransactionError::Pipeline {
        phase,
        code,
        message,
    })
}

pub fn validate_g_function_transaction_0_2(value: &Value) -> Result<()> {
    let item = value
        .as_object()
        .ok_or_else(|| "$: function transaction must be an object".to_owned())?;
    let expected = [
        "schema",
        "source_map",
        "linked",
        "requirements",
        "limits",
        "outcome",
        "read_only",
        "transaction_sha256",
    ];
    if item.len() != expected.len() || expected.iter().any(|name| !item.contains_key(*name)) {
        return Err("$: invalid function transaction members".to_owned());
    }
    if item["schema"] != "ailig.g-function-transaction/0.2" || item["read_only"] != true {
        return Err("$.schema: unsupported function transaction".to_owned());
    }
    validate_linked_module_0_2(&item["linked"])?;
    let source_map = item["source_map"]
        .as_object()
        .ok_or_else(|| "$.source_map: must be an object".to_owned())?;
    let source_map_keys = [
        "schema",
        "source",
        "source_sha256",
        "module_sha256",
        "functions",
        "read_only",
        "source_map_sha256",
    ];
    if source_map.len() != source_map_keys.len()
        || source_map_keys
            .iter()
            .any(|name| !source_map.contains_key(*name))
        || source_map["schema"] != "ailig.function-source-map/0.2"
        || source_map["read_only"] != true
        || source_map["module_sha256"] != item["linked"]["interface"]["module_sha256"]
    {
        return Err("$.source_map: invalid source map binding".to_owned());
    }
    let mapped_functions = source_map["functions"]
        .as_array()
        .ok_or_else(|| "$.source_map.functions: must be an array".to_owned())?;
    let bodies = item["linked"]["bodies"]
        .as_array()
        .ok_or_else(|| "$.linked.bodies: must be an array".to_owned())?;
    if mapped_functions.len() != bodies.len() {
        return Err("$.source_map.functions: differs from linked bodies".to_owned());
    }
    for (mapped, body) in mapped_functions.iter().zip(bodies) {
        if mapped["function"] != body["function"] || mapped["body_sha256"] != body["body_sha256"] {
            return Err("$.source_map.functions: differs from linked body".to_owned());
        }
        let mapped_operations = mapped["operations"]
            .as_array()
            .ok_or_else(|| "$.source_map.operations: must be an array".to_owned())?;
        let operations = body["operations"]
            .as_array()
            .ok_or_else(|| "$.linked.operations: must be an array".to_owned())?;
        if mapped_operations.len() != operations.len()
            || mapped_operations
                .iter()
                .zip(operations)
                .any(|(entry, operation)| entry["operation_id"] != operation["id"])
        {
            return Err("$.source_map.operations: differs from linked body".to_owned());
        }
    }
    let declared_source_map = source_map["source_map_sha256"]
        .as_str()
        .ok_or_else(|| "$.source_map.source_map_sha256: must be a string".to_owned())?;
    let mut unsigned_source_map = source_map.clone();
    unsigned_source_map.remove("source_map_sha256");
    if declared_source_map != canonical_hash(&Value::Object(unsigned_source_map))? {
        return Err("$.source_map.source_map_sha256: identity mismatch".to_owned());
    }
    validate_linked_execution_requirements_0_2(&item["requirements"])?;
    validate_linked_execution_limits_0_2(&item["limits"])?;
    validate_linked_execution_outcome_0_2(&item["outcome"])?;
    let linked_hash = &item["linked"]["linked_sha256"];
    if item["requirements"]["linked_sha256"] != *linked_hash
        || item["outcome"]["linked_sha256"] != *linked_hash
        || item["outcome"]["limits"] != item["limits"]
    {
        return Err("$.linked: transaction artifact bindings differ".to_owned());
    }
    let entrypoint = item["outcome"]["entrypoint"]
        .as_str()
        .ok_or_else(|| "$.outcome.entrypoint: must be a string".to_owned())?;
    let requirement = item["requirements"]["entrypoints"]
        .as_array()
        .and_then(|values| {
            values
                .iter()
                .find(|value| value["name"].as_str() == Some(entrypoint))
        })
        .ok_or_else(|| "$.limits: entrypoint requirement is missing".to_owned())?;
    for (limit, required) in [
        ("max_call_depth", "call_depth"),
        ("max_operations", "operations"),
        ("max_trace_entries", "trace_entries"),
        ("max_argument_bytes", "argument_bytes"),
        ("max_live_value_bytes", "peak_live_value_bytes"),
    ] {
        if item["limits"][limit] != requirement[required] {
            return Err("$.limits: limits differ from exact requirements".to_owned());
        }
    }
    let declared = item["transaction_sha256"]
        .as_str()
        .ok_or_else(|| "$.transaction_sha256: must be a string".to_owned())?;
    let mut unsigned = item.clone();
    unsigned.remove("transaction_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.transaction_sha256: transaction identity mismatch".to_owned());
    }
    Ok(())
}

pub fn compile_link_execute_g_function_0_2(
    source: &str,
    source_name: &str,
    entrypoint: &str,
    arguments: &[Value],
) -> std::result::Result<Value, GFunctionTransactionError> {
    let (interface, bodies, source_map) =
        compile_g_function_with_source_map_0_2(source, source_name)?;
    let linked = pipeline(
        build_linked_module_0_2(&interface, &bodies, None),
        "link",
        "link_failed",
    )?;
    let requirements = pipeline(
        build_linked_execution_requirements_0_2(&linked),
        "requirements",
        "requirements_failed",
    )?;
    let requirement = requirements["entrypoints"]
        .as_array()
        .and_then(|items| {
            items
                .iter()
                .find(|item| item["name"].as_str() == Some(entrypoint))
        })
        .ok_or_else(|| GFunctionTransactionError::Pipeline {
            phase: "entrypoint",
            code: "entrypoint_not_exported",
            message: "entrypoint is not exported by linked module".to_owned(),
        })?;
    let number = |name: &str| -> std::result::Result<u64, GFunctionTransactionError> {
        requirement[name]
            .as_u64()
            .ok_or_else(|| GFunctionTransactionError::Pipeline {
                phase: "requirements",
                code: "invalid_requirement",
                message: format!("entrypoint requirement {name} is not an integer"),
            })
    };
    let limits = pipeline(
        build_linked_execution_limits_0_2(
            number("call_depth")?,
            number("operations")?,
            number("trace_entries")?,
            number("argument_bytes")?,
            number("peak_live_value_bytes")?,
        ),
        "limits",
        "limits_failed",
    )?;
    let outcome = pipeline(
        execute_linked_module_outcome_0_2(&linked, entrypoint, arguments, &limits),
        "execution",
        "execution_outcome_failed",
    )?;
    let mut transaction = json!({
        "schema": "ailig.g-function-transaction/0.2",
        "source_map": source_map,
        "linked": linked,
        "requirements": requirements,
        "limits": limits,
        "outcome": outcome,
        "read_only": true,
    });
    let identity = pipeline(
        canonical_hash(&transaction),
        "canonicalization",
        "canonicalization_failed",
    )?;
    transaction
        .as_object_mut()
        .expect("transaction object")
        .insert("transaction_sha256".to_owned(), Value::String(identity));
    pipeline(
        validate_g_function_transaction_0_2(&transaction),
        "validation",
        "transaction_invalid",
    )?;
    Ok(transaction)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn executes_a_function_module_in_one_transaction() {
        let source = "ailig 0.2\nmodule tests.transaction\nprofile pure\nexport fn main(left:i64, right:i64) -> i64\n  let answer:i64 = arith.add left right\n  return answer\nend\n";
        let (_, bodies, _) =
            compile_g_function_with_source_map_0_2(source, "transaction.ailig").unwrap();
        let parameters = bodies["main"]["parameters"].as_array().unwrap();
        let arguments = parameters
            .iter()
            .zip([20, 22])
            .map(|(parameter, value)| {
                json!({"name": parameter["name"], "type_sha256": parameter["type_sha256"], "value": value})
            })
            .collect::<Vec<_>>();
        let transaction =
            compile_link_execute_g_function_0_2(source, "transaction.ailig", "main", &arguments)
                .unwrap();
        assert_eq!(transaction["outcome"]["status"], "succeeded");
        assert_eq!(transaction["outcome"]["receipt"]["result"]["value"], 42);
        validate_g_function_transaction_0_2(&transaction).unwrap();
        let mut altered = transaction;
        altered["outcome"]["linked_sha256"] = json!("0".repeat(64));
        assert!(validate_g_function_transaction_0_2(&altered).is_err());
    }
}
