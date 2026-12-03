//! Immutable bootstrap session for host effects.
use crate::{RootResolver, canonical_hash, read_namespace_with_context, validate};
use serde_json::Value;
use serde_json::json;
use std::{
    fs,
    path::{Path, PathBuf},
};

pub struct EffectSession {
    context: Value,
    resolver: RootResolver,
}

impl EffectSession {
    pub fn bootstrap(
        context_path: impl AsRef<Path>,
        operator_config_path: impl AsRef<Path>,
    ) -> Result<Self, String> {
        let context_path = context_path.as_ref();
        let metadata =
            fs::symlink_metadata(context_path).map_err(|_| "effect context is unavailable")?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err("effect context must be a regular file".into());
        }
        if metadata.len() > 64 * 1024 {
            return Err("effect context is too large".into());
        }
        let context: Value = serde_json::from_slice(
            &fs::read(context_path).map_err(|_| "effect context is unavailable")?,
        )
        .map_err(|_| "effect context is unavailable")?;
        validate("effect-context", &context)?;
        let resolver = RootResolver::load(operator_config_path, &context)?;
        resolver.resolve(&context)?;
        Ok(Self { context, resolver })
    }

    pub fn context(&self) -> &Value {
        &self.context
    }

    pub fn root_paths(&self) -> Result<(PathBuf, PathBuf), String> {
        self.resolver.resolve(&self.context)
    }

    pub fn opening_receipt(&self) -> Result<Value, String> {
        let mut receipt = json!({
            "schema": "ailig.effect-session-receipt/0.1",
            "context_sha256": self.context["context_sha256"],
            "operator_config_sha256": self.resolver.configuration_sha256()?,
            "authorization_root": self.context["authorization_root"],
            "store_root": self.context["store_root"]
        });
        receipt["receipt_sha256"] = Value::String(canonical_hash(&receipt)?);
        Ok(receipt)
    }

    pub fn read_namespace(&self, consumption: &Value) -> Result<Value, String> {
        read_namespace_with_context(&self.context, &self.resolver, consumption)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::canonical_hash;
    use serde_json::json;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn bootstrap_fixes_context_and_roots_for_session() {
        let base = std::env::temp_dir().join(format!(
            "ailig-session-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir_all(&base).unwrap();
        let context: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/basic.effect-context.json"
        ))
        .unwrap();
        let context_path = base.join("context.json");
        fs::write(&context_path, serde_json::to_vec(&context).unwrap()).unwrap();
        let mut config = json!({
            "schema": "ailig.operator-roots/0.1",
            "context_sha256": context["context_sha256"],
            "roots": {
                "auth.main": base.join("auth").to_string_lossy(),
                "store.main": base.join("store").to_string_lossy()
            }
        });
        config["config_sha256"] = Value::String(canonical_hash(&config).unwrap());
        let config_path = base.join("operator.json");
        fs::write(&config_path, serde_json::to_vec(&config).unwrap()).unwrap();
        let session = EffectSession::bootstrap(&context_path, &config_path).unwrap();
        let expected_context = session.context().clone();
        let expected_roots = session.root_paths().unwrap();
        let receipt = session.opening_receipt().unwrap();
        assert_eq!(receipt["context_sha256"], context["context_sha256"]);
        assert!(
            !serde_json::to_string(&receipt)
                .unwrap()
                .contains(base.to_string_lossy().as_ref())
        );
        let mut unsigned = receipt.clone();
        unsigned.as_object_mut().unwrap().remove("receipt_sha256");
        assert_eq!(
            receipt["receipt_sha256"],
            canonical_hash(&unsigned).unwrap()
        );

        fs::write(&context_path, b"{}").unwrap();
        fs::write(&config_path, b"{}").unwrap();
        assert_eq!(session.context(), &expected_context);
        assert_eq!(session.root_paths().unwrap(), expected_roots);
        fs::remove_dir_all(base).unwrap();
    }
}
