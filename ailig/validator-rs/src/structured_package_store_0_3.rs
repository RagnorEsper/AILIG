//! Offline content-addressed package store and lock for structured AILIG 0.3.
use crate::content_store::{StoreError, atomic_write, canonical_bytes};
use crate::{Result, canonical_hash, validate_structured_runtime_artifact_0_3};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::{Path, PathBuf},
};
pub struct StructuredPackageStore03 {
    objects: PathBuf,
    max_object_bytes: usize,
}
impl StructuredPackageStore03 {
    pub fn new(root: impl AsRef<Path>) -> std::result::Result<Self, StoreError> {
        Self::with_limit(root, 32 * 1024 * 1024)
    }
    pub fn with_limit(
        root: impl AsRef<Path>,
        max_object_bytes: usize,
    ) -> std::result::Result<Self, StoreError> {
        if max_object_bytes == 0 {
            return Err(StoreError::new("store limit must be positive"));
        }
        let objects = root.as_ref().join("objects");
        fs::create_dir_all(&objects)?;
        Ok(Self {
            objects,
            max_object_bytes,
        })
    }
    pub fn publish(&self, artifact: &Value) -> std::result::Result<String, StoreError> {
        validate_structured_runtime_artifact_0_3(artifact).map_err(StoreError::new)?;
        let identity = artifact["artifact_sha256"]
            .as_str()
            .ok_or_else(|| StoreError::new("artifact identity missing"))?
            .to_owned();
        let bytes = canonical_bytes(artifact)?;
        if bytes.len() > self.max_object_bytes {
            return Err(StoreError::new("object exceeds store byte limit"));
        }
        let path = self.objects.join(format!("{identity}.json"));
        if path.exists() {
            if fs::read(&path)? != bytes {
                return Err(StoreError::new("object collision or corruption"));
            }
        } else {
            atomic_write(&path, &bytes)?
        }
        Ok(identity)
    }
    pub fn load(&self, identity: &str) -> std::result::Result<Value, StoreError> {
        if identity.len() != 64
            || !identity
                .bytes()
                .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        {
            return Err(StoreError::new("invalid content identity"));
        }
        let path = self.objects.join(format!("{identity}.json"));
        let bytes = fs::read(path)
            .map_err(|_| StoreError::new(format!("cannot load object {identity}")))?;
        let value: Value = serde_json::from_slice(&bytes).map_err(StoreError::from)?;
        validate_structured_runtime_artifact_0_3(&value)
            .map_err(|_| StoreError::new("stored artifact validation failed"))?;
        if value["artifact_sha256"] != identity {
            return Err(StoreError::new("stored artifact identity mismatch"));
        }
        Ok(value)
    }
}
pub fn build_structured_package_lock_0_3(
    root_manifest_sha256: &str,
    dependencies: &Value,
) -> Result<Value> {
    if root_manifest_sha256.len() != 64 {
        return Err("invalid root manifest identity".into());
    }
    let Some(dependencies) = dependencies.as_array() else {
        return Err("invalid locked dependencies".into());
    };
    let mut names = Vec::new();
    for dependency in dependencies {
        let Some(object) = dependency.as_object() else {
            return Err("invalid locked dependencies".into());
        };
        if object.keys().map(String::as_str).collect::<BTreeSet<_>>()
            != BTreeSet::from(["artifact_sha256", "name"])
        {
            return Err("invalid locked dependencies".into());
        }
        let Some(name) = dependency["name"].as_str() else {
            return Err("invalid locked dependencies".into());
        };
        if dependency["artifact_sha256"]
            .as_str()
            .is_none_or(|v| v.len() != 64)
        {
            return Err("dependencies must be unique, sorted and content addressed".into());
        }
        names.push(name.to_owned());
    }
    let canonical = names
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if names != canonical {
        return Err("dependencies must be unique, sorted and content addressed".into());
    }
    let mut value = json!({"schema":"ailig.structured-package-lock/0.3","root_manifest_sha256":root_manifest_sha256,"dependencies":dependencies,"offline":true,"read_only":true});
    value["lock_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_structured_package_lock_0_3(value: &Value) -> Result<()> {
    let expected = build_structured_package_lock_0_3(
        value["root_manifest_sha256"].as_str().unwrap_or(""),
        &value["dependencies"],
    )?;
    if value != &expected {
        return Err("structured package lock mismatch".into());
    }
    Ok(())
}
pub fn resolve_structured_package_lock_0_3(
    lock: &Value,
    store: &StructuredPackageStore03,
) -> Result<BTreeMap<String, Value>> {
    validate_structured_package_lock_0_3(lock)?;
    lock["dependencies"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| {
            Ok((
                v["name"].as_str().unwrap().to_owned(),
                store
                    .load(v["artifact_sha256"].as_str().unwrap())
                    .map_err(|e| e.to_string())?,
            ))
        })
        .collect()
}
