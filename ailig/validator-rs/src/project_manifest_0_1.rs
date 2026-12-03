use crate::{Result, canonical_hash};
use serde_json::{Value, json};

fn valid_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 64
        && !name.starts_with('-')
        && !name.ends_with('-')
        && name
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}
fn valid_entrypoint(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 64
        && name.as_bytes()[0].is_ascii_lowercase()
        && name
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-' || b == b'_')
}
fn valid_entry(entry: &str) -> bool {
    !entry.starts_with('/')
        && !entry.contains('\\')
        && entry.ends_with(".ailig")
        && entry
            .split('/')
            .all(|part| !part.is_empty() && part != "." && part != "..")
}

pub fn build_project_manifest_0_1(name: &str, entry: &str, entrypoint: &str) -> Result<Value> {
    let mut manifest = json!({"schema":"ailig.project/0.1","name":name,"language":"0.2","profile":"pure","entry":entry,"entrypoint":entrypoint,"read_only":true});
    let identity = canonical_hash(&manifest)?;
    manifest
        .as_object_mut()
        .expect("project object")
        .insert("project_sha256".into(), Value::String(identity));
    validate_project_manifest_0_1(&manifest)?;
    Ok(manifest)
}

pub fn validate_project_manifest_0_1(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let expected = [
        "entry",
        "entrypoint",
        "language",
        "name",
        "profile",
        "project_sha256",
        "read_only",
        "schema",
    ];
    if object.len() != expected.len() || expected.iter().any(|key| !object.contains_key(*key)) {
        return Err("$: unexpected or missing project manifest fields".into());
    }
    if value["schema"] != "ailig.project/0.1"
        || value["language"] != "0.2"
        || value["profile"] != "pure"
        || value["read_only"] != true
    {
        return Err("$.schema: unsupported project contract".into());
    }
    let name = value["name"]
        .as_str()
        .ok_or("$.name: invalid project name")?;
    let entry = value["entry"]
        .as_str()
        .ok_or("$.entry: invalid project entry")?;
    let entrypoint = value["entrypoint"]
        .as_str()
        .ok_or("$.entrypoint: invalid entrypoint")?;
    if !valid_name(name) || !valid_entry(entry) || !valid_entrypoint(entrypoint) {
        return Err("$: invalid project name, entry, or entrypoint".into());
    }
    let identity = value["project_sha256"]
        .as_str()
        .ok_or("$.project_sha256: invalid identity")?;
    if identity.len() != 64
        || !identity
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
    {
        return Err("$.project_sha256: invalid project identity".into());
    }
    let mut unsigned = object.clone();
    unsigned.remove("project_sha256");
    if identity != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.project_sha256: project identity mismatch".into());
    }
    Ok(())
}
