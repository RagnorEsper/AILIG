//! Total source-to-outcome transaction for bounded AILIG-G 0.3.
use crate::g_bounded_source_map_0_3::build_g_bounded_source_map_0_3;
use crate::{
    Result, canonical_hash, compile_g_bounded_0_3, execute_typed_function_body_outcome_0_3,
};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
fn finish(mut value: Map<String, Value>) -> Result<Value> {
    let identity = canonical_hash(&Value::Object(value.clone()))?;
    value.insert("transaction_sha256".into(), json!(identity));
    Ok(Value::Object(value))
}
pub fn run_g_bounded_transaction_0_3(
    source: &str,
    source_name: &str,
    entrypoint: &str,
    arguments: &Value,
    limit: &Value,
) -> Result<Value> {
    let mut base = Map::new();
    base.insert("schema".into(), json!("ailig.g-bounded-transaction/0.3"));
    base.insert("source_name".into(), json!(source_name));
    base.insert(
        "source_sha256".into(),
        json!(format!("{:x}", Sha256::digest(source.as_bytes()))),
    );
    base.insert("entrypoint".into(), json!(entrypoint));
    base.insert("arguments".into(), arguments.clone());
    base.insert("max_live_capacity_bytes".into(), limit.clone());
    base.insert("read_only".into(), json!(true));
    let (interface, bodies) = match compile_g_bounded_0_3(source) {
        Ok(value) => value,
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
    let source_map = match build_g_bounded_source_map_0_3(
        source,
        source_name,
        Some(&interface),
        Some(&bodies),
    ) {
        Ok(value) => value,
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
    base.insert(
        "compilation".into(),
        json!({"status":"succeeded","interface":interface,"bodies":bodies,"source_map":source_map}),
    );
    let (status, execution) = if let Some(body) = bodies.get(entrypoint) {
        let outcome = execute_typed_function_body_outcome_0_3(body, arguments, limit)?;
        (outcome["status"].clone(), outcome)
    } else {
        (
            json!("failed"),
            json!({"status":"skipped","reason":"unknown_entrypoint"}),
        )
    };
    base.insert("status".into(), status);
    base.insert("execution".into(), execution);
    finish(base)
}
pub fn validate_g_bounded_transaction_0_3(value: &Value, source: &str) -> Result<()> {
    let expected = run_g_bounded_transaction_0_3(
        source,
        value["source_name"].as_str().unwrap_or(""),
        value["entrypoint"].as_str().unwrap_or(""),
        &value["arguments"],
        &value["max_live_capacity_bytes"],
    )?;
    if value != &expected {
        return Err("bounded source transaction mismatch".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn transaction_is_total_and_hash_bound() {
        let source = "ailig 0.3\nmodule demo.transaction\nprofile pure\nexport fn main(left:string<8>, right:string<8>) -> string<16>\n  let joined:string<16> = string.concat left right\n  return joined\nend\n";
        let value = run_g_bounded_transaction_0_3(
            source,
            "demo.ailig",
            "main",
            &json!(["ok", "!"]),
            &json!(64),
        )
        .unwrap();
        assert_eq!(value["status"], "succeeded");
        assert_eq!(value["execution"]["receipt"]["result"]["value"], "ok!");
        validate_g_bounded_transaction_0_3(&value, source).unwrap();
        let failed =
            run_g_bounded_transaction_0_3("invalid", "bad.ailig", "main", &json!([]), &json!(1))
                .unwrap();
        assert_eq!(failed["execution"]["reason"], "compile_failed");
    }
}
