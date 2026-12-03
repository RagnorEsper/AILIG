use serde_json::{Value, json};

use crate::project_manifest_0_2::{valid_identifier, valid_name, valid_semver, valid_source};
use crate::{Result, canonical_hash};

fn valid_requirement(value: &str) -> bool {
    value.strip_prefix(['=', '^']).is_some_and(valid_semver) && !value.contains(['-', '+'])
}

pub fn build_project_manifest_0_3(
    name: &str,
    version: &str,
    sources: &[String],
    entry_module: &str,
    entrypoint: &str,
    dependencies: &[Value],
) -> Result<Value> {
    let mut manifest = json!({
        "schema":"ailig.project/0.3", "name":name, "version":version,
        "language":"0.2", "profile":"pure", "sources":sources,
        "entry_module":entry_module, "entrypoint":entrypoint,
        "dependencies":dependencies, "read_only":true,
    });
    let hash = canonical_hash(&manifest)?;
    manifest
        .as_object_mut()
        .expect("manifest")
        .insert("project_sha256".into(), Value::String(hash));
    validate_project_manifest_0_3(&manifest)?;
    Ok(manifest)
}

pub fn validate_project_manifest_0_3(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let fields = [
        "dependencies",
        "entry_module",
        "entrypoint",
        "language",
        "name",
        "profile",
        "project_sha256",
        "read_only",
        "schema",
        "sources",
        "version",
    ];
    if object.len() != fields.len() || fields.iter().any(|field| !object.contains_key(*field)) {
        return Err("$: unexpected or missing project 0.3 fields".into());
    }
    if value["schema"] != "ailig.project/0.3"
        || value["language"] != "0.2"
        || value["profile"] != "pure"
        || value["read_only"] != true
    {
        return Err("$.schema: unsupported project 0.3 contract".into());
    }
    let name = value["name"].as_str().ok_or("$.name: invalid")?;
    if !valid_name(name)
        || !value["version"].as_str().is_some_and(valid_semver)
        || !value["entry_module"]
            .as_str()
            .is_some_and(|item| valid_identifier(item, 96, true))
        || !value["entrypoint"]
            .as_str()
            .is_some_and(|item| valid_identifier(item, 64, false))
    {
        return Err("$: invalid project identity or entrypoint".into());
    }
    let sources = value["sources"].as_array().ok_or("$.sources: invalid")?;
    let paths = sources
        .iter()
        .map(|item| item.as_str().ok_or_else(|| "$.sources: invalid".to_owned()))
        .collect::<Result<Vec<_>>>()?;
    let mut ordered = paths.clone();
    ordered.sort_unstable();
    ordered.dedup();
    if paths.is_empty()
        || paths.len() > 1024
        || paths != ordered
        || paths.iter().any(|path| !valid_source(path))
    {
        return Err("$.sources: sources must be safe, sorted and unique".into());
    }
    let dependencies = value["dependencies"]
        .as_array()
        .ok_or("$.dependencies: invalid")?;
    if dependencies.len() > 256 {
        return Err("$.dependencies: too many dependencies".into());
    }
    let mut names = Vec::new();
    for dependency in dependencies {
        let item = dependency
            .as_object()
            .ok_or("$.dependencies: invalid dependency")?;
        if item.len() != 2 || !item.contains_key("name") || !item.contains_key("requirement") {
            return Err("$.dependencies: invalid dependency fields".into());
        }
        let dependency_name = dependency["name"]
            .as_str()
            .ok_or("$.dependencies.name: invalid")?;
        if !valid_name(dependency_name)
            || dependency_name == name
            || !dependency["requirement"]
                .as_str()
                .is_some_and(valid_requirement)
        {
            return Err("$.dependencies: invalid dependency".into());
        }
        names.push(dependency_name);
    }
    let mut canonical = names.clone();
    canonical.sort_unstable();
    canonical.dedup();
    if names != canonical {
        return Err("$.dependencies: dependencies must be unique and sorted".into());
    }
    let identity = value["project_sha256"]
        .as_str()
        .ok_or("$.project_sha256: invalid")?;
    if identity.len() != 64
        || !identity
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err("$.project_sha256: invalid".into());
    }
    let mut unsigned = object.clone();
    unsigned.remove("project_sha256");
    if identity != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.project_sha256: project identity mismatch".into());
    }
    Ok(())
}
