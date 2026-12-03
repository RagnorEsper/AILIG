//! Atomic generation store for replay-verifiable trusted release registries 0.4.
use crate::content_store::{atomic_write, canonical_bytes};
use crate::{Result, validate_trusted_structured_release_registry_0_4};
use serde_json::Value;
use std::{
    fs,
    path::{Path, PathBuf},
};
pub struct TrustedReleaseRegistryStore04 {
    generations: PathBuf,
    refs: PathBuf,
}
impl TrustedReleaseRegistryStore04 {
    pub fn new(root: impl AsRef<Path>) -> Result<Self> {
        let generations = root.as_ref().join("generations");
        let refs = root.as_ref().join("refs");
        fs::create_dir_all(&generations).map_err(|e| e.to_string())?;
        fs::create_dir_all(&refs).map_err(|e| e.to_string())?;
        Ok(Self { generations, refs })
    }
    pub fn publish(&self, registry: &Value, policy: &Value) -> Result<String> {
        validate_trusted_structured_release_registry_0_4(registry, policy)?;
        let identity = registry["registry_sha256"]
            .as_str()
            .ok_or("registry identity missing")?
            .to_owned();
        let data = canonical_bytes(registry).map_err(|e| e.to_string())?;
        let path = self.generations.join(format!("{identity}.json"));
        if path.exists() {
            if fs::read(&path).map_err(|e| e.to_string())? != data {
                return Err("registry generation collision or corruption".into());
            }
        } else {
            atomic_write(&path, &data).map_err(|e| e.to_string())?
        }
        atomic_write(
            &self.refs.join("current"),
            format!("{identity}\n").as_bytes(),
        )
        .map_err(|e| e.to_string())?;
        Ok(identity)
    }
    pub fn load(&self, identity: &str, policy: &Value) -> Result<Value> {
        if identity.len() != 64
            || !identity
                .bytes()
                .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        {
            return Err("invalid registry identity".into());
        }
        let bytes = fs::read(self.generations.join(format!("{identity}.json")))
            .map_err(|_| format!("cannot load registry generation {identity}"))?;
        let value: Value = serde_json::from_slice(&bytes)
            .map_err(|_| "stored trusted registry validation failed")?;
        validate_trusted_structured_release_registry_0_4(&value, policy)
            .map_err(|_| "stored trusted registry validation failed".to_string())?;
        if value["registry_sha256"] != identity {
            return Err("stored registry identity mismatch".into());
        }
        Ok(value)
    }
    pub fn current(&self, policy: &Value) -> Result<Value> {
        let identity = fs::read_to_string(self.refs.join("current"))
            .map_err(|_| "trusted registry has no current generation")?;
        self.load(identity.trim(), policy)
    }
    pub fn rollback(&self, identity: &str, policy: &Value) -> Result<Value> {
        let value = self.load(identity, policy)?;
        atomic_write(
            &self.refs.join("current"),
            format!("{identity}\n").as_bytes(),
        )
        .map_err(|e| e.to_string())?;
        Ok(value)
    }
}
