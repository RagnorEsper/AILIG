//! Pure canonical identities for future mutable requests.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};

pub fn derive_idempotency_key(
    principal_sha256: &str,
    operation: &str,
    target: &str,
    request: &Value,
) -> Result<Value, String> {
    let mut key = json!({"schema":"ailig.idempotency-key/0.1","principal_sha256":principal_sha256,"operation":operation,"target":target,"request_sha256":canonical_hash(request)?});
    key["key_sha256"] = Value::String(canonical_hash(&key)?);
    validate("idempotency-key", &key)?;
    Ok(key)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn identity_is_stable_and_sensitive() {
        let request = json!({"generation":"5555555555555555555555555555555555555555555555555555555555555555"});
        let first =
            derive_idempotency_key(&"4".repeat(64), "namespace.bind", "games.pokemon", &request)
                .unwrap();
        let same =
            derive_idempotency_key(&"4".repeat(64), "namespace.bind", "games.pokemon", &request)
                .unwrap();
        let changed =
            derive_idempotency_key(&"4".repeat(64), "namespace.bind", "games.other", &request)
                .unwrap();
        assert_eq!(first, same);
        assert_ne!(first["key_sha256"], changed["key_sha256"]);
    }
}
