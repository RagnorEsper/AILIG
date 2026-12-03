//! Stateful, fail-closed acceptance of cryptographic principal proofs.

use serde_json::{Value, json};
use std::{
    error::Error,
    fmt::{Display, Formatter},
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};

use crate::{canonical_hash, validate};

#[derive(Debug)]
pub struct AcceptanceError(String);

impl AcceptanceError {
    fn new(message: impl Into<String>) -> Self {
        Self(message.into())
    }
}

impl Display for AcceptanceError {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl Error for AcceptanceError {}

impl From<std::io::Error> for AcceptanceError {
    fn from(error: std::io::Error) -> Self {
        Self::new(error.to_string())
    }
}

pub struct PrincipalAcceptor {
    accepted: PathBuf,
}

impl PrincipalAcceptor {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, AcceptanceError> {
        let accepted = root.as_ref().join("accepted");
        fs::create_dir_all(&accepted)?;
        Ok(Self { accepted })
    }

    pub fn accept(
        &self,
        proof: &Value,
        now: u64,
        audience: &str,
        action: &str,
    ) -> Result<Value, AcceptanceError> {
        validate("principal-proof", proof).map_err(AcceptanceError::new)?;
        if proof["audience"] != audience || proof["action"] != action {
            return Err(AcceptanceError::new("proof audience or action mismatch"));
        }
        let issued = proof["issued_at"].as_u64().expect("validated timestamp");
        let expires = proof["expires_at"].as_u64().expect("validated timestamp");
        if now < issued || now >= expires {
            return Err(AcceptanceError::new(
                "proof is not active at the supplied time",
            ));
        }
        let mut receipt = json!({
            "schema": "ailig.principal-acceptance/0.1",
            "proof_sha256": proof["proof_sha256"],
            "principal": proof["principal"],
            "audience": audience,
            "action": action,
            "nonce": proof["nonce"],
            "accepted_at": now,
        });
        let identity = canonical_hash(&receipt).map_err(AcceptanceError::new)?;
        receipt["acceptance_sha256"] = Value::String(identity);
        let nonce = proof["nonce"].as_str().expect("validated nonce");
        let path = self.accepted.join(format!("{nonce}.json"));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .map_err(|error| {
                if error.kind() == std::io::ErrorKind::AlreadyExists {
                    AcceptanceError::new("nonce was already consumed")
                } else {
                    AcceptanceError::from(error)
                }
            })?;
        let bytes = serde_json::to_vec(&receipt)
            .map_err(|error| AcceptanceError::new(error.to_string()))?;
        file.write_all(&bytes)?;
        file.sync_all()?;
        #[cfg(unix)]
        std::fs::File::open(&self.accepted)?.sync_all()?;
        Ok(receipt)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn temporary_root() -> PathBuf {
        std::env::temp_dir().join(format!(
            "ailig-principal-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ))
    }

    #[test]
    fn accepts_exactly_once_and_rejects_expiry() {
        let root = temporary_root();
        let acceptor = PrincipalAcceptor::new(&root).unwrap();
        let proof: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/valid.principal-proof.json"
        ))
        .unwrap();
        assert!(
            acceptor
                .accept(&proof, 1_700_000_300, "cdbos.runtime", "namespace.read")
                .is_err()
        );
        let receipt = acceptor
            .accept(&proof, 1_700_000_100, "cdbos.runtime", "namespace.read")
            .unwrap();
        assert_eq!(receipt["schema"], "ailig.principal-acceptance/0.1");
        assert!(
            acceptor
                .accept(&proof, 1_700_000_101, "cdbos.runtime", "namespace.read")
                .unwrap_err()
                .to_string()
                .contains("already consumed")
        );
        fs::remove_dir_all(root).unwrap();
    }
}
