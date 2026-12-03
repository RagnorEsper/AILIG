//! Source-free, store-free bounded AILIG runtime artifact 0.3.
use crate::{
    Result, canonical_hash, execute_typed_function_body_outcome_0_3,
    validate_bounded_project_build_0_3, validate_typed_function_body_0_3,
    validate_typed_module_interface_0_3,
};
use serde_json::{Map, Value, json};
use std::collections::BTreeSet;
fn object(value: &Value) -> Result<&Map<String, Value>> {
    value.as_object().ok_or_else(|| "must be object".into())
}
fn exact(value: &Value, names: &[&str]) -> bool {
    value.as_object().is_some_and(|item| {
        item.len() == names.len() && names.iter().all(|name| item.contains_key(*name))
    })
}
pub fn build_bounded_runtime_artifact_0_3(build: &Value) -> Result<Value> {
    validate_bounded_project_build_0_3(build)?;
    let project = &build["project"];
    let mut unsigned = Map::new();
    unsigned.insert("schema".into(), json!("ailig.bounded-runtime-artifact/0.3"));
    unsigned.insert("project".into(),json!({"name":project["name"],"version":project["version"],"project_sha256":project["project_sha256"]}));
    unsigned.insert("source_name".into(), build["source"]["path"].clone());
    unsigned.insert(
        "source_sha256".into(),
        build["source"]["source_sha256"].clone(),
    );
    unsigned.insert("entrypoint".into(), project["entrypoint"].clone());
    unsigned.insert(
        "max_live_capacity_bytes".into(),
        project["max_live_capacity_bytes"].clone(),
    );
    unsigned.insert("interface".into(), build["interface"].clone());
    unsigned.insert("bodies".into(), build["bodies"].clone());
    unsigned.insert("source_map".into(), build["source_map"].clone());
    unsigned.insert("read_only".into(), json!(true));
    let identity = canonical_hash(&Value::Object(unsigned.clone()))?;
    unsigned.insert("artifact_sha256".into(), json!(identity));
    let artifact = Value::Object(unsigned);
    validate_bounded_runtime_artifact_0_3(&artifact)?;
    Ok(artifact)
}
pub fn validate_bounded_runtime_artifact_0_3(value: &Value) -> Result<()> {
    let fields = [
        "schema",
        "project",
        "source_name",
        "source_sha256",
        "entrypoint",
        "max_live_capacity_bytes",
        "interface",
        "bodies",
        "source_map",
        "read_only",
        "artifact_sha256",
    ];
    if !exact(value, &fields)
        || value["schema"] != "ailig.bounded-runtime-artifact/0.3"
        || value["read_only"] != true
    {
        return Err("invalid bounded runtime artifact fields".into());
    }
    let project = &value["project"];
    if !exact(project, &["name", "version", "project_sha256"])
        || !project.as_object().unwrap().values().all(Value::is_string)
    {
        return Err("invalid project provenance".into());
    }
    if !value["source_name"]
        .as_str()
        .is_some_and(|item| !item.is_empty() && !item.contains('\\'))
        || !value["source_sha256"].as_str().is_some_and(|item| {
            item.len() == 64
                && item
                    .bytes()
                    .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        })
    {
        return Err("invalid source provenance".into());
    }
    let entry = value["entrypoint"]
        .as_str()
        .filter(|item| !item.is_empty())
        .ok_or("invalid entrypoint")?;
    if !value["max_live_capacity_bytes"]
        .as_u64()
        .is_some_and(|limit| limit > 0 && limit <= i64::MAX as u64)
    {
        return Err("invalid runtime limit".into());
    }
    validate_typed_module_interface_0_3(&value["interface"])?;
    let bodies = object(&value["bodies"])?;
    if bodies.is_empty() || !bodies.contains_key(entry) {
        return Err("missing runtime bodies or entrypoint".into());
    }
    let declared: BTreeSet<String> = value["interface"]["functions"]
        .as_array()
        .ok_or("invalid interface functions")?
        .iter()
        .filter_map(|item| item["name"].as_str().map(str::to_owned))
        .collect();
    let observed: BTreeSet<String> = bodies.keys().cloned().collect();
    if declared != observed {
        return Err("runtime body inventory differs from interface".into());
    }
    for (name, body) in bodies {
        validate_typed_function_body_0_3(body)?;
        if body["function"] != *name || body["interface"] != value["interface"] {
            return Err("body does not belong to runtime interface".into());
        }
    }
    let map = &value["source_map"];
    let map_fields = [
        "schema",
        "source_name",
        "source_sha256",
        "module_sha256",
        "entries",
        "read_only",
        "source_map_sha256",
    ];
    if !exact(map, &map_fields)
        || map["schema"] != "ailig.g-bounded-source-map/0.3"
        || map["read_only"] != true
    {
        return Err("invalid source map".into());
    }
    let mut map_unsigned = object(map)?.clone();
    let map_identity = map_unsigned
        .remove("source_map_sha256")
        .ok_or("invalid source map identity")?;
    if map_identity != canonical_hash(&Value::Object(map_unsigned))?
        || map["source_name"] != value["source_name"]
        || map["source_sha256"] != value["source_sha256"]
        || map["module_sha256"] != value["interface"]["module_sha256"]
    {
        return Err("source map provenance mismatch".into());
    }
    let entries = map["entries"]
        .as_array()
        .ok_or("invalid source map entries")?;
    let expected: BTreeSet<(String, String)> = bodies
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
    let mut mapped = BTreeSet::new();
    for item in entries {
        if !exact(
            item,
            &["function", "operation", "line", "column", "end_column"],
        ) || !["line", "column", "end_column"]
            .iter()
            .all(|field| item[*field].as_u64().is_some_and(|number| number > 0))
        {
            return Err("invalid source map entries".into());
        }
        mapped.insert((
            item["function"]
                .as_str()
                .ok_or("invalid function")?
                .to_owned(),
            item["operation"]
                .as_str()
                .ok_or("invalid operation")?
                .to_owned(),
        ));
    }
    if mapped != expected || mapped.len() != entries.len() {
        return Err("source map coverage mismatch".into());
    }
    let mut unsigned = object(value)?.clone();
    let identity = unsigned
        .remove("artifact_sha256")
        .ok_or("missing artifact identity")?;
    if identity != canonical_hash(&Value::Object(unsigned))? {
        return Err("runtime artifact identity mismatch".into());
    }
    Ok(())
}
pub fn execute_bounded_runtime_artifact_0_3(artifact: &Value, arguments: &Value) -> Result<Value> {
    validate_bounded_runtime_artifact_0_3(artifact)?;
    let entry = artifact["entrypoint"].as_str().unwrap();
    execute_typed_function_body_outcome_0_3(
        &artifact["bodies"][entry],
        arguments,
        &artifact["max_live_capacity_bytes"],
    )
}
