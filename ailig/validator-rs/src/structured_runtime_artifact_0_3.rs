//! Source-free, store-free structured AILIG runtime artifact 0.3.
use crate::{
    Result, canonical_hash, execute_structured_linked_module_outcome_0_3,
    validate_structured_linked_execution_limits_0_3, validate_structured_linked_module_0_3,
};
use serde_json::{Value, json};
use std::collections::BTreeSet;
fn exact(value: &Value, names: &[&str]) -> bool {
    value
        .as_object()
        .is_some_and(|v| v.len() == names.len() && names.iter().all(|name| v.contains_key(*name)))
}
fn hash(value: &Value) -> bool {
    value.as_str().is_some_and(|v| {
        v.len() == 64
            && v.bytes()
                .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
    })
}
pub fn build_structured_runtime_artifact_0_3(build: &Value) -> Result<Value> {
    if build["schema"] != "ailig.structured-project-build/0.3" {
        return Err("invalid structured project build".into());
    }
    let mut value = json!({"schema":"ailig.structured-runtime-artifact/0.3","manifest_sha256":build["manifest_sha256"],"source_name":build["source_map"]["source_name"],"source_sha256":build["source_sha256"],"entrypoint":build["entrypoint"],"limits":build["limits"],"linked":build["linked"],"source_map":build["source_map"],"read_only":true});
    value["artifact_sha256"] = json!(canonical_hash(&value)?);
    validate_structured_runtime_artifact_0_3(&value)?;
    Ok(value)
}
pub fn validate_structured_runtime_artifact_0_3(value: &Value) -> Result<()> {
    if !exact(
        value,
        &[
            "schema",
            "manifest_sha256",
            "source_name",
            "source_sha256",
            "entrypoint",
            "limits",
            "linked",
            "source_map",
            "read_only",
            "artifact_sha256",
        ],
    ) || value["schema"] != "ailig.structured-runtime-artifact/0.3"
        || value["read_only"] != true
    {
        return Err("invalid structured runtime artifact fields".into());
    }
    if !hash(&value["manifest_sha256"]) || !hash(&value["source_sha256"]) {
        return Err("invalid runtime provenance".into());
    }
    validate_structured_linked_module_0_3(&value["linked"])?;
    validate_structured_linked_execution_limits_0_3(&value["limits"])?;
    if !value["linked"]["entrypoints"]
        .as_array()
        .unwrap()
        .contains(&value["entrypoint"])
    {
        return Err("entrypoint is not exported".into());
    }
    let map = &value["source_map"];
    if !exact(
        map,
        &[
            "schema",
            "source_name",
            "source_sha256",
            "module_sha256",
            "linked_sha256",
            "entries",
            "read_only",
            "source_map_sha256",
        ],
    ) || map["schema"] != "ailig.g-structured-source-map/0.3"
    {
        return Err("invalid structured source map".into());
    }
    if map["read_only"] != true
        || !map["source_name"]
            .as_str()
            .is_some_and(|name| !name.is_empty() && name.len() <= 4096 && !name.contains('\\'))
    {
        return Err("invalid source map metadata".into());
    }
    let mut map_unsigned = map.as_object().unwrap().clone();
    let map_identity = map_unsigned
        .remove("source_map_sha256")
        .ok_or("missing source map identity")?;
    if map_identity != canonical_hash(&Value::Object(map_unsigned))?
        || map["source_name"] != value["source_name"]
        || map["source_sha256"] != value["source_sha256"]
        || map["module_sha256"] != value["linked"]["interface"]["module_sha256"]
        || map["linked_sha256"] != value["linked"]["linked_sha256"]
    {
        return Err("source map provenance mismatch".into());
    }
    let mut expected = BTreeSet::new();
    for body in value["linked"]["bodies"].as_array().unwrap() {
        for block in body["blocks"].as_array().unwrap() {
            let function = body["function"].as_str().unwrap().to_owned();
            let name = block["name"].as_str().unwrap().to_owned();
            expected.insert((
                function.clone(),
                name.clone(),
                "block".to_owned(),
                name.clone(),
            ));
            for operation in block["operations"].as_array().unwrap() {
                expected.insert((
                    function.clone(),
                    name.clone(),
                    "operation".to_owned(),
                    operation["id"].as_str().unwrap().to_owned(),
                ));
            }
            expected.insert((
                function,
                name,
                "terminator".to_owned(),
                block["terminator"]["kind"].as_str().unwrap().to_owned(),
            ));
        }
    }
    let entries = map["entries"]
        .as_array()
        .ok_or("invalid source map entries")?;
    if entries.len() != expected.len() {
        return Err("source map coverage mismatch".into());
    }
    let observed = entries
        .iter()
        .map(|v| {
            if !exact(
                v,
                &[
                    "function",
                    "block",
                    "kind",
                    "identity",
                    "line",
                    "column",
                    "end_column",
                ],
            ) || ["line", "column", "end_column"]
                .iter()
                .any(|k| v[*k].as_u64().unwrap_or(0) == 0)
                || v["end_column"].as_u64() <= v["column"].as_u64()
            {
                return Err("invalid source map entry".into());
            }
            Ok((
                v["function"].as_str().ok_or("invalid function")?.to_owned(),
                v["block"].as_str().ok_or("invalid block")?.to_owned(),
                v["kind"].as_str().ok_or("invalid kind")?.to_owned(),
                v["identity"].as_str().ok_or("invalid identity")?.to_owned(),
            ))
        })
        .collect::<Result<BTreeSet<_>>>()?;
    if observed != expected || entries.len() != observed.len() {
        return Err("source map coverage mismatch".into());
    }
    let mut unsigned = value.as_object().unwrap().clone();
    let identity = unsigned
        .remove("artifact_sha256")
        .ok_or("missing artifact identity")?;
    if identity != canonical_hash(&Value::Object(unsigned))? {
        return Err("runtime artifact identity mismatch".into());
    }
    Ok(())
}
pub fn execute_structured_runtime_artifact_0_3(
    artifact: &Value,
    arguments: &Value,
) -> Result<Value> {
    validate_structured_runtime_artifact_0_3(artifact)?;
    execute_structured_linked_module_outcome_0_3(
        &artifact["linked"],
        &artifact["entrypoint"],
        arguments,
        &artifact["limits"],
    )
}
