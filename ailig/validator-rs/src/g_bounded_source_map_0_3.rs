//! Hash-bound source maps for human bounded AILIG-G 0.3.
use crate::{Result, canonical_hash, compile_g_bounded_0_3};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

pub fn build_g_bounded_source_map_0_3(
    source: &str,
    source_name: &str,
    interface: Option<&Value>,
    bodies: Option<&BTreeMap<String, Value>>,
) -> Result<Value> {
    if source_name.is_empty() || source_name.len() > 4096 || source_name.contains('\\') {
        return Err("source_name must be a non-empty normalized UTF-8 path".into());
    }
    let (compiled_interface, compiled_bodies) =
        compile_g_bounded_0_3(source).map_err(|value| value.to_string())?;
    if interface.is_some_and(|value| value != &compiled_interface) {
        return Err("interface differs from source compilation".into());
    }
    if bodies.is_some_and(|value| value != &compiled_bodies) {
        return Err("bodies differ from source compilation".into());
    }
    let mut entries = Vec::new();
    let mut function: Option<String> = None;
    for (offset, raw) in source.lines().enumerate() {
        let text = raw.trim();
        if let Some(declaration) = text
            .strip_prefix("export fn ")
            .or_else(|| text.strip_prefix("fn "))
        {
            function = declaration.split_once('(').map(|(name, _)| name.to_owned());
            continue;
        }
        if text == "end" {
            function = None;
            continue;
        }
        let Some(name) = function.as_ref() else {
            continue;
        };
        if text.is_empty() || text.starts_with('#') {
            continue;
        }
        let operation = text
            .strip_prefix("let ")
            .and_then(|value| value.split_once(':').map(|(id, _)| id))
            .or_else(|| text.starts_with("return ").then_some("return"));
        if let Some(operation) = operation {
            entries.push(json!({"function":name,"operation":operation,"line":offset+1,"column":raw.chars().count()-raw.trim_start().chars().count()+1,"end_column":raw.chars().count()+1}));
        }
    }
    let expected: BTreeSet<(String, String)> = compiled_bodies
        .iter()
        .flat_map(|(name, body)| {
            body["operations"]
                .as_array()
                .into_iter()
                .flatten()
                .filter_map(move |operation| {
                    operation["id"]
                        .as_str()
                        .map(|id| (name.clone(), id.to_owned()))
                })
        })
        .collect();
    let observed: BTreeSet<(String, String)> = entries
        .iter()
        .filter_map(|entry| {
            Some((
                entry["function"].as_str()?.to_owned(),
                entry["operation"].as_str()?.to_owned(),
            ))
        })
        .collect();
    if observed != expected || entries.len() != observed.len() {
        return Err("source map does not cover each operation exactly once".into());
    }
    let mut unsigned = Map::new();
    unsigned.insert("schema".into(), json!("ailig.g-bounded-source-map/0.3"));
    unsigned.insert("source_name".into(), json!(source_name));
    unsigned.insert(
        "source_sha256".into(),
        json!(format!("{:x}", Sha256::digest(source.as_bytes()))),
    );
    unsigned.insert(
        "module_sha256".into(),
        compiled_interface["module_sha256"].clone(),
    );
    unsigned.insert("entries".into(), Value::Array(entries));
    unsigned.insert("read_only".into(), json!(true));
    let identity = canonical_hash(&Value::Object(unsigned.clone()))?;
    unsigned.insert("source_map_sha256".into(), json!(identity));
    Ok(Value::Object(unsigned))
}
pub fn validate_g_bounded_source_map_0_3(value: &Value, source: &str) -> Result<()> {
    let expected = build_g_bounded_source_map_0_3(
        source,
        value["source_name"].as_str().unwrap_or(""),
        None,
        None,
    )?;
    if value != &expected {
        return Err("bounded source map mismatch".into());
    }
    Ok(())
}
