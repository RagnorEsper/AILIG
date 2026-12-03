//! Operator-configured resolution of logical effect roots.
use crate::{canonical_hash, validate};
use serde_json::Value;
use std::{
    collections::BTreeMap,
    fs,
    path::{Component, Path, PathBuf},
};

pub struct RootResolver {
    roots: BTreeMap<String, PathBuf>,
    configuration_sha256: Option<String>,
}

impl RootResolver {
    pub fn new(roots: BTreeMap<String, PathBuf>) -> Result<Self, String> {
        if roots.values().any(|path| !path.is_absolute()) {
            return Err("all configured roots must be absolute".into());
        }
        if roots.values().any(|path| {
            path.components()
                .any(|part| matches!(part, Component::CurDir | Component::ParentDir))
        }) {
            return Err("configured roots must be lexically normalized".into());
        }
        Ok(Self {
            roots,
            configuration_sha256: None,
        })
    }

    pub fn resolve(&self, context: &Value) -> Result<(PathBuf, PathBuf), String> {
        validate("effect-context", context)?;
        let authorization = self
            .roots
            .get(context["authorization_root"].as_str().expect("id"))
            .ok_or("effect root identity is not allowlisted")?;
        let store = self
            .roots
            .get(context["store_root"].as_str().expect("id"))
            .ok_or("effect root identity is not allowlisted")?;
        if store == authorization {
            return Err("logical roots resolve to the same physical path".into());
        }
        Ok((store.clone(), authorization.clone()))
    }

    pub fn load(path: impl AsRef<Path>, context: &Value) -> Result<Self, String> {
        validate("effect-context", context)?;
        let path = path.as_ref();
        let metadata =
            fs::symlink_metadata(path).map_err(|_| "operator configuration is unavailable")?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err("operator configuration must be a regular file".into());
        }
        if metadata.len() > 64 * 1024 {
            return Err("operator configuration is too large".into());
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if metadata.permissions().mode() & 0o022 != 0 {
                return Err("operator configuration is writable by others".into());
            }
        }
        let value: Value = serde_json::from_slice(
            &fs::read(path).map_err(|_| "operator configuration is unavailable")?,
        )
        .map_err(|_| "operator configuration is unavailable")?;
        let object = value
            .as_object()
            .ok_or("invalid operator configuration shape")?;
        let expected = ["schema", "context_sha256", "roots", "config_sha256"];
        if object.len() != expected.len() || expected.iter().any(|key| !object.contains_key(*key)) {
            return Err("invalid operator configuration shape".into());
        }
        if value["schema"] != "ailig.operator-roots/0.1" {
            return Err("unsupported operator configuration schema".into());
        }
        if value["context_sha256"] != context["context_sha256"] {
            return Err("operator configuration context mismatch".into());
        }
        let roots = value["roots"]
            .as_object()
            .ok_or("invalid operator root mapping")?;
        if roots.is_empty() || roots.values().any(|root| !root.is_string()) {
            return Err("invalid operator root mapping".into());
        }
        let mut unsigned = value.clone();
        unsigned
            .as_object_mut()
            .expect("object")
            .remove("config_sha256");
        if value["config_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
            return Err("operator configuration identity mismatch".into());
        }
        let mut resolver = Self::new(
            roots
                .iter()
                .map(|(name, root)| {
                    (
                        name.clone(),
                        PathBuf::from(root.as_str().expect("checked string")),
                    )
                })
                .collect(),
        )?;
        resolver.resolve(context)?;
        resolver.configuration_sha256 = Some(value["config_sha256"].as_str().expect("hash").into());
        Ok(resolver)
    }

    pub fn configuration_sha256(&self) -> Result<&str, String> {
        self.configuration_sha256
            .as_deref()
            .ok_or_else(|| "resolver was not loaded from persistent configuration".into())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn context() -> Value {
        serde_json::from_str(include_str!(
            "../../corpus/positive/basic.effect-context.json"
        ))
        .unwrap()
    }

    #[test]
    fn resolves_allowlisted_distinct_roots_and_rejects_aliases() {
        let base = std::env::temp_dir().join("ailig-resolver");
        let roots = BTreeMap::from([
            ("auth.main".into(), base.join("auth")),
            ("store.main".into(), base.join("store")),
        ]);
        let (store, authorization) = RootResolver::new(roots)
            .unwrap()
            .resolve(&context())
            .unwrap();
        assert_ne!(store, authorization);
        let same = BTreeMap::from([
            ("auth.main".into(), base.clone()),
            ("store.main".into(), base),
        ]);
        assert!(
            RootResolver::new(same)
                .unwrap()
                .resolve(&context())
                .is_err()
        );
    }

    #[test]
    fn rejects_unknown_and_relative_roots() {
        let only_auth =
            BTreeMap::from([("auth.main".into(), std::env::temp_dir().join("ailig-auth"))]);
        assert!(
            RootResolver::new(only_auth)
                .unwrap()
                .resolve(&context())
                .is_err()
        );
        assert!(
            RootResolver::new(BTreeMap::from([(
                "auth.main".into(),
                PathBuf::from("relative/auth")
            )]))
            .is_err()
        );
    }

    #[test]
    fn loads_hash_bound_persistent_configuration() {
        let base = std::env::temp_dir().join(format!(
            "ailig-config-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir_all(&base).unwrap();
        let mut value = json!({
            "schema": "ailig.operator-roots/0.1",
            "context_sha256": context()["context_sha256"],
            "roots": {
                "auth.main": base.join("auth").to_string_lossy(),
                "store.main": base.join("store").to_string_lossy()
            }
        });
        value["config_sha256"] = Value::String(canonical_hash(&value).unwrap());
        let path = base.join("operator-roots.json");
        fs::write(&path, serde_json::to_vec(&value).unwrap()).unwrap();
        let (store, authorization) = RootResolver::load(&path, &context())
            .unwrap()
            .resolve(&context())
            .unwrap();
        assert_ne!(store, authorization);
        value["roots"]["store.main"] = Value::String(base.join("other").to_string_lossy().into());
        fs::write(&path, serde_json::to_vec(&value).unwrap()).unwrap();
        assert!(RootResolver::load(&path, &context()).is_err());
        fs::remove_dir_all(base).unwrap();
    }
}
