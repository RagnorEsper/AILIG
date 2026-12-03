//! Total source-to-linked-outcome transaction for structured AILIG-G 0.3.
use crate::{
    Result, build_g_structured_source_map_0_3, canonical_hash, compile_g_structured_0_3,
    execute_structured_linked_module_outcome_0_3,
};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
fn finish(mut value: Map<String, Value>) -> Result<Value> {
    let identity = canonical_hash(&Value::Object(value.clone()))?;
    value.insert("transaction_sha256".into(), json!(identity));
    Ok(Value::Object(value))
}
pub fn run_g_structured_transaction_0_3(
    source: &str,
    source_name: &str,
    entrypoint: &Value,
    arguments: &Value,
    limits: &Value,
) -> Result<Value> {
    let mut base = Map::new();
    base.insert("schema".into(), json!("ailig.g-structured-transaction/0.3"));
    base.insert("source_name".into(), json!(source_name));
    base.insert(
        "source_sha256".into(),
        json!(format!("{:x}", Sha256::digest(source.as_bytes()))),
    );
    base.insert("entrypoint".into(), entrypoint.clone());
    base.insert("arguments".into(), arguments.clone());
    base.insert("limits".into(), limits.clone());
    base.insert("read_only".into(), json!(true));
    let (interface, bodies, linked) = match compile_g_structured_0_3(source) {
        Ok(v) => v,
        Err(diagnostic) => {
            base.insert("status".into(), json!("failed"));
            base.insert(
                "compilation".into(),
                json!({"status":"failed","diagnostic":diagnostic.as_value()}),
            );
            base.insert(
                "execution".into(),
                json!({"status":"skipped","reason":"compile_failed"}),
            );
            return finish(base);
        }
    };
    let source_map = match build_g_structured_source_map_0_3(source, source_name) {
        Ok(v) => v,
        Err(message) => {
            base.insert("status".into(), json!("failed"));
            base.insert("compilation".into(),json!({"status":"failed","diagnostic":{"schema":"ailig.g-diagnostic/0.3","line":1,"column":1,"code":"compilation_failed","message":message}}));
            base.insert(
                "execution".into(),
                json!({"status":"skipped","reason":"compile_failed"}),
            );
            return finish(base);
        }
    };
    base.insert("compilation".into(),json!({"status":"succeeded","interface":interface,"bodies":bodies,"linked":linked,"source_map":source_map}));
    let execution =
        execute_structured_linked_module_outcome_0_3(&linked, entrypoint, arguments, limits)?;
    base.insert("status".into(), execution["status"].clone());
    base.insert("execution".into(), execution);
    finish(base)
}

pub fn run_g_structured_transactions_0_3(
    source: &str,
    source_name: &str,
    entrypoints: &Value,
    arguments: &Value,
    limits: &Value,
) -> Result<Value> {
    let entrypoints = entrypoints
        .as_array()
        .ok_or_else(|| "structured transaction batch entrypoints must be an array".to_owned())?;
    let (interface, bodies, linked) = match compile_g_structured_0_3(source) {
        Ok(value) => value,
        Err(_) => {
            return entrypoints
                .iter()
                .map(|entrypoint| {
                    run_g_structured_transaction_0_3(
                        source,
                        source_name,
                        entrypoint,
                        arguments,
                        limits,
                    )
                })
                .collect::<Result<Vec<_>>>()
                .map(Value::Array);
        }
    };
    let source_map = match build_g_structured_source_map_0_3(source, source_name) {
        Ok(value) => value,
        Err(_) => {
            return entrypoints
                .iter()
                .map(|entrypoint| {
                    run_g_structured_transaction_0_3(
                        source,
                        source_name,
                        entrypoint,
                        arguments,
                        limits,
                    )
                })
                .collect::<Result<Vec<_>>>()
                .map(Value::Array);
        }
    };
    let source_sha256 = format!("{:x}", Sha256::digest(source.as_bytes()));
    let compilation = json!({
        "status":"succeeded",
        "interface":interface.clone(),
        "bodies":bodies.clone(),
        "linked":linked.clone(),
        "source_map":source_map.clone(),
    });
    entrypoints
        .iter()
        .map(|entrypoint| {
            let mut base = Map::new();
            base.insert("schema".into(), json!("ailig.g-structured-transaction/0.3"));
            base.insert("source_name".into(), json!(source_name));
            base.insert("source_sha256".into(), json!(source_sha256.clone()));
            base.insert("entrypoint".into(), entrypoint.clone());
            base.insert("arguments".into(), arguments.clone());
            base.insert("limits".into(), limits.clone());
            base.insert("read_only".into(), json!(true));
            base.insert("compilation".into(), compilation.clone());
            let execution = execute_structured_linked_module_outcome_0_3(
                &linked, entrypoint, arguments, limits,
            )?;
            base.insert("status".into(), execution["status"].clone());
            base.insert("execution".into(), execution);
            finish(base)
        })
        .collect::<Result<Vec<_>>>()
        .map(Value::Array)
}

pub fn validate_g_structured_transaction_0_3(value: &Value, source: &str) -> Result<()> {
    let expected = run_g_structured_transaction_0_3(
        source,
        value["source_name"].as_str().unwrap_or(""),
        &value["entrypoint"],
        &value["arguments"],
        &value["limits"],
    )?;
    if value != &expected {
        return Err("structured source transaction mismatch".into());
    }
    Ok(())
}
