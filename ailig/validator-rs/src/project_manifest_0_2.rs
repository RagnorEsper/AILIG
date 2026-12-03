use serde_json::{Value, json};

use crate::{Result, canonical_hash};

pub(crate) fn valid_name(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 64
        && !value.starts_with('-')
        && !value.ends_with('-')
        && value
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
}

pub(crate) fn valid_identifier(value: &str, maximum: usize, allow_dot: bool) -> bool {
    !value.is_empty()
        && value.len() <= maximum
        && value.as_bytes()[0].is_ascii_lowercase()
        && value.bytes().all(|byte| {
            byte.is_ascii_lowercase()
                || byte.is_ascii_digit()
                || byte == b'-'
                || byte == b'_'
                || (allow_dot && byte == b'.')
        })
}

pub(crate) fn valid_semver(value: &str) -> bool {
    if value.is_empty() || value.len() > 128 || !value.is_ascii() {
        return false;
    }
    let without_build = value.split_once('+').map_or(value, |(version, build)| {
        if build.is_empty()
            || build.split('.').any(|part| {
                part.is_empty() || !part.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
            })
        {
            ""
        } else {
            version
        }
    });
    if without_build.is_empty() {
        return false;
    }
    let (core, prerelease) = without_build
        .split_once('-')
        .map_or((without_build, None), |(core, pre)| (core, Some(pre)));
    let parts = core.split('.').collect::<Vec<_>>();
    if parts.len() != 3
        || parts.iter().any(|part| {
            part.is_empty()
                || !part.bytes().all(|byte| byte.is_ascii_digit())
                || (part.len() > 1 && part.starts_with('0'))
        })
    {
        return false;
    }
    prerelease.is_none_or(|pre| {
        !pre.is_empty()
            && pre.split('.').all(|part| {
                !part.is_empty()
                    && part.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
                    && !(part.bytes().all(|b| b.is_ascii_digit())
                        && part.len() > 1
                        && part.starts_with('0'))
            })
    })
}

pub(crate) fn valid_source(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 512
        && value.ends_with(".ailig")
        && !value.starts_with('/')
        && !value.contains('\\')
        && value
            .split('/')
            .all(|part| !part.is_empty() && part != "." && part != "..")
}

pub fn build_project_manifest_0_2(
    name: &str,
    version: &str,
    sources: &[String],
    entry_module: &str,
    entrypoint: &str,
) -> Result<Value> {
    let mut manifest = json!({
        "schema": "ailig.project/0.2", "name": name, "version": version,
        "language": "0.2", "profile": "pure", "sources": sources,
        "entry_module": entry_module, "entrypoint": entrypoint, "read_only": true,
    });
    let identity = canonical_hash(&manifest)?;
    manifest
        .as_object_mut()
        .expect("project object")
        .insert("project_sha256".into(), Value::String(identity));
    validate_project_manifest_0_2(&manifest)?;
    Ok(manifest)
}

pub fn validate_project_manifest_0_2(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let fields = [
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
        return Err("$: unexpected or missing project 0.2 fields".into());
    }
    if value["schema"] != "ailig.project/0.2"
        || value["language"] != "0.2"
        || value["profile"] != "pure"
        || value["read_only"] != true
    {
        return Err("$.schema: unsupported project 0.2 contract".into());
    }
    let name = value["name"]
        .as_str()
        .ok_or("$.name: invalid project name")?;
    let version = value["version"]
        .as_str()
        .ok_or("$.version: invalid semantic version")?;
    let entry_module = value["entry_module"]
        .as_str()
        .ok_or("$.entry_module: invalid entry module")?;
    let entrypoint = value["entrypoint"]
        .as_str()
        .ok_or("$.entrypoint: invalid entrypoint")?;
    if !valid_name(name)
        || !valid_semver(version)
        || !valid_identifier(entry_module, 96, true)
        || !valid_identifier(entrypoint, 64, false)
    {
        return Err("$: invalid project name, version, entry module, or entrypoint".into());
    }
    let sources = value["sources"]
        .as_array()
        .ok_or("$.sources: must be an array")?;
    if sources.is_empty() || sources.len() > 1024 {
        return Err("$.sources: invalid source count".into());
    }
    let paths = sources
        .iter()
        .map(|source| {
            source
                .as_str()
                .ok_or_else(|| "$.sources: source path must be a string".to_owned())
        })
        .collect::<Result<Vec<&str>>>()?;
    let mut canonical = paths.clone();
    canonical.sort_unstable();
    canonical.dedup();
    if paths != canonical || paths.iter().any(|path| !valid_source(path)) {
        return Err("$.sources: sources must be safe, sorted and unique".into());
    }
    let identity = value["project_sha256"]
        .as_str()
        .ok_or("$.project_sha256: invalid identity")?;
    if identity.len() != 64
        || !identity
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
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
