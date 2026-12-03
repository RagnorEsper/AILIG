//! Hash-bound source maps for structured AILIG-G 0.3.
use crate::{Result, canonical_hash, compile_g_structured_0_3};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeSet;
pub fn build_g_structured_source_map_0_3(source: &str, source_name: &str) -> Result<Value> {
    if source_name.is_empty() || source_name.len() > 4096 || source_name.contains('\\') {
        return Err("source_name must be a normalized UTF-8 path".into());
    }
    let (interface, bodies, linked) =
        compile_g_structured_0_3(source).map_err(|v| v.to_string())?;
    let mut entries = Vec::new();
    let mut function: Option<String> = None;
    let mut block: Option<String> = None;
    for (offset, raw) in source.lines().enumerate() {
        let text = raw.trim();
        if let Some(declaration) = text
            .strip_prefix("export fn ")
            .or_else(|| text.strip_prefix("fn "))
        {
            function = declaration.split_once('(').map(|v| v.0.to_owned());
            block = None;
            continue;
        }
        if text == "end" {
            function = None;
            block = None;
            continue;
        }
        let Some(name) = function.as_ref() else {
            continue;
        };
        let (kind, identity) = if let Some(value) = text
            .strip_prefix("block ")
            .and_then(|v| v.split_once('(').map(|v| v.0))
        {
            block = Some(value.into());
            ("block", value)
        } else if let Some(value) = text
            .strip_prefix("let ")
            .and_then(|v| v.split_once(':').map(|v| v.0))
        {
            ("operation", value)
        } else if text.starts_with("return ") {
            ("terminator", "return")
        } else if text.starts_with("jump ") {
            ("terminator", "jump")
        } else if text.starts_with("branch ") {
            ("terminator", "branch")
        } else {
            continue;
        };
        let Some(block_name) = block.as_ref() else {
            return Err("structured source map operation outside block".into());
        };
        entries.push(json!({"function":name,"block":block_name,"kind":kind,"identity":identity,"line":offset+1,"column":raw.chars().count()-raw.trim_start().chars().count()+1,"end_column":raw.chars().count()+1}));
    }
    let mut expected = BTreeSet::new();
    for (name, body) in &bodies {
        for block in body["blocks"].as_array().unwrap() {
            let block_name = block["name"].as_str().unwrap();
            expected.insert((
                name.clone(),
                block_name.to_owned(),
                "block".to_owned(),
                block_name.to_owned(),
            ));
            for operation in block["operations"].as_array().unwrap() {
                expected.insert((
                    name.clone(),
                    block_name.to_owned(),
                    "operation".to_owned(),
                    operation["id"].as_str().unwrap().to_owned(),
                ));
            }
            expected.insert((
                name.clone(),
                block_name.to_owned(),
                "terminator".to_owned(),
                block["terminator"]["kind"].as_str().unwrap().to_owned(),
            ));
        }
    }
    let observed = entries
        .iter()
        .map(|v| {
            (
                v["function"].as_str().unwrap().to_owned(),
                v["block"].as_str().unwrap().to_owned(),
                v["kind"].as_str().unwrap().to_owned(),
                v["identity"].as_str().unwrap().to_owned(),
            )
        })
        .collect::<BTreeSet<_>>();
    if observed != expected || entries.len() != observed.len() {
        return Err("structured source map coverage mismatch".into());
    }
    let mut unsigned = Map::new();
    unsigned.insert("schema".into(), json!("ailig.g-structured-source-map/0.3"));
    unsigned.insert("source_name".into(), json!(source_name));
    unsigned.insert(
        "source_sha256".into(),
        json!(format!("{:x}", Sha256::digest(source.as_bytes()))),
    );
    unsigned.insert("module_sha256".into(), interface["module_sha256"].clone());
    unsigned.insert("linked_sha256".into(), linked["linked_sha256"].clone());
    unsigned.insert("entries".into(), json!(entries));
    unsigned.insert("read_only".into(), json!(true));
    let identity = canonical_hash(&Value::Object(unsigned.clone()))?;
    unsigned.insert("source_map_sha256".into(), json!(identity));
    Ok(Value::Object(unsigned))
}
pub fn validate_g_structured_source_map_0_3(value: &Value, source: &str) -> Result<()> {
    let expected =
        build_g_structured_source_map_0_3(source, value["source_name"].as_str().unwrap_or(""))?;
    if value != &expected {
        return Err("structured source map mismatch".into());
    }
    Ok(())
}
