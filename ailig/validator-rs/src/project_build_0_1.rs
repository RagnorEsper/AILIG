use serde_json::{Value, json};

use crate::{
    Result, build_linked_execution_limits_0_2, build_linked_execution_requirements_0_2,
    build_linked_module_0_2, canonical_hash, compile_g_function_with_source_map_0_2,
    execute_linked_module_outcome_0_2, validate_project_manifest_0_1,
};

pub fn build_project_build_0_1(project: &Value, source: &str) -> Result<Value> {
    validate_project_manifest_0_1(project)?;
    let path = project["entry"].as_str().ok_or("project entry missing")?;
    let (interface, bodies, source_map) = compile_g_function_with_source_map_0_2(source, path)
        .map_err(|diagnostic| diagnostic.as_value().to_string())?;
    let mut build = json!({
        "schema": "ailig.project-build/0.1",
        "project": project,
        "source": {"path": path, "text": source, "source_sha256": source_map["source_sha256"]},
        "interface": interface,
        "bodies": bodies,
        "source_map": source_map,
        "read_only": true,
    });
    let identity = canonical_hash(&build)?;
    build
        .as_object_mut()
        .expect("build object")
        .insert("build_sha256".to_owned(), Value::String(identity));
    validate_project_build_0_1(&build)?;
    Ok(build)
}

pub fn validate_project_build_0_1(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let keys = [
        "bodies",
        "build_sha256",
        "interface",
        "project",
        "read_only",
        "schema",
        "source",
        "source_map",
    ];
    if object.len() != keys.len() || keys.iter().any(|key| !object.contains_key(*key)) {
        return Err("$: invalid project build fields".into());
    }
    if value["schema"] != "ailig.project-build/0.1" || value["read_only"] != true {
        return Err("$.schema: unsupported or mutating project build".into());
    }
    validate_project_manifest_0_1(&value["project"])?;
    let source = value["source"]
        .as_object()
        .ok_or("$.source: must be an object")?;
    let source_keys = ["path", "source_sha256", "text"];
    if source.len() != source_keys.len() || source_keys.iter().any(|key| !source.contains_key(*key))
    {
        return Err("$.source: invalid build source".into());
    }
    let path = value["source"]["path"]
        .as_str()
        .ok_or("$.source.path: invalid")?;
    let text = value["source"]["text"]
        .as_str()
        .ok_or("$.source.text: invalid")?;
    if value["project"]["entry"] != path {
        return Err("$.source.path: differs from project entry".into());
    }
    let (interface, bodies, source_map) = compile_g_function_with_source_map_0_2(text, path)
        .map_err(|diagnostic| format!("$.source.text: {}", diagnostic.as_value()))?;
    if value["interface"] != interface
        || value["bodies"] != json!(bodies)
        || value["source_map"] != source_map
    {
        return Err("$.interface: build compilation members mismatch".into());
    }
    if value["source"]["source_sha256"] != source_map["source_sha256"] {
        return Err("$.source.source_sha256: source identity mismatch".into());
    }
    let identity = value["build_sha256"]
        .as_str()
        .ok_or("$.build_sha256: invalid")?;
    if identity.len() != 64
        || !identity
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err("$.build_sha256: invalid build identity".into());
    }
    let mut unsigned = object.clone();
    unsigned.remove("build_sha256");
    if identity != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.build_sha256: build identity mismatch".into());
    }
    Ok(())
}

pub fn execute_project_build_values_0_1(build: &Value, values: &[Value]) -> Result<Value> {
    validate_project_build_0_1(build)?;
    let entrypoint = build["project"]["entrypoint"]
        .as_str()
        .ok_or("entrypoint missing")?;
    let body = build["bodies"]
        .get(entrypoint)
        .ok_or("entrypoint body is absent")?;
    let parameters = body["parameters"]
        .as_array()
        .ok_or("body parameters invalid")?;
    let arguments = values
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
            json!({"name":name,"type_sha256":identity,"value":value})
        })
        .collect::<Vec<_>>();
    let bodies = build["bodies"]
        .as_object()
        .ok_or("build bodies invalid")?
        .iter()
        .map(|(name, body)| (name.clone(), body.clone()))
        .collect();
    let linked = build_linked_module_0_2(&build["interface"], &bodies, None)?;
    let requirements = build_linked_execution_requirements_0_2(&linked)?;
    let requirement = requirements["entrypoints"]
        .as_array()
        .and_then(|items| items.iter().find(|item| item["name"] == entrypoint))
        .ok_or("entrypoint requirement absent")?;
    let number = |name: &str| {
        requirement[name]
            .as_u64()
            .ok_or_else(|| format!("invalid requirement {name}"))
    };
    let limits = build_linked_execution_limits_0_2(
        number("call_depth")?,
        number("operations")?,
        number("trace_entries")?,
        number("argument_bytes")?,
        number("peak_live_value_bytes")?,
    )?;
    execute_linked_module_outcome_0_2(&linked, entrypoint, &arguments, &limits)
}
