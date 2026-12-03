//! Read-only ticket verification boundary for a future effect broker.

use serde_json::Value;
use std::{
    fs,
    path::{Path, PathBuf},
};

use crate::validate;

pub struct TicketVerifier {
    records: PathBuf,
}

impl TicketVerifier {
    pub fn new(root: impl AsRef<Path>) -> Self {
        Self {
            records: root.as_ref().join("authorization-records"),
        }
    }

    pub fn verify(
        &self,
        ticket: &Value,
        now: u64,
        principal: &str,
        namespace: &str,
        capability: &str,
    ) -> Result<Value, String> {
        validate("authorization-ticket", ticket)?;
        if ticket["principal"] != principal
            || ticket["namespace"] != namespace
            || ticket["capability"] != capability
        {
            return Err("ticket scope mismatch".into());
        }
        let issued = ticket["issued_at"].as_u64().expect("validated time");
        let expires = ticket["expires_at"].as_u64().expect("validated time");
        if now < issued || now >= expires {
            return Err("ticket is not active".into());
        }
        let identity = ticket["decision_sha256"].as_str().expect("validated hash");
        let bytes = fs::read(self.records.join(format!("{identity}.json")))
            .map_err(|_| "authorization record is unavailable".to_owned())?;
        let record: Value = serde_json::from_slice(&bytes)
            .map_err(|_| "authorization record is unavailable".to_owned())?;
        validate("authorization-record", &record)?;
        if record["ticket"] != *ticket {
            return Err("ticket does not match durable authorization record".into());
        }
        Ok(ticket.clone())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::AuthorizationJournal;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn requires_record_scope_and_active_time() {
        let root = std::env::temp_dir().join(format!(
            "ailig-ticket-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let decision: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/allowed.authorization-decision.json"
        ))
        .unwrap();
        let record = AuthorizationJournal::new(&root)
            .unwrap()
            .record(&decision, 1_700_000_110, 60)
            .unwrap();
        let ticket = &record["ticket"];
        let verifier = TicketVerifier::new(&root);
        assert!(
            verifier
                .verify(
                    ticket,
                    1_700_000_120,
                    ticket["principal"].as_str().unwrap(),
                    "games.pokemon",
                    "namespace.read"
                )
                .is_ok()
        );
        assert!(
            verifier
                .verify(
                    ticket,
                    1_700_000_170,
                    ticket["principal"].as_str().unwrap(),
                    "games.pokemon",
                    "namespace.read"
                )
                .unwrap_err()
                .contains("not active")
        );
        fs::remove_dir_all(root).unwrap();
    }
}
