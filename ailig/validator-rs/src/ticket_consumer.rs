//! Atomic single-use ticket consumption; no effects are executed.

use crate::{TicketVerifier, canonical_hash};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};

pub struct TicketConsumer {
    consumed: PathBuf,
    verifier: TicketVerifier,
}

impl TicketConsumer {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let consumed = root.as_ref().join("consumed-tickets");
        fs::create_dir_all(&consumed).map_err(|e| e.to_string())?;
        Ok(Self {
            consumed,
            verifier: TicketVerifier::new(root),
        })
    }
    pub fn consume(
        &self,
        ticket: &Value,
        now: u64,
        principal: &str,
        namespace: &str,
        capability: &str,
    ) -> Result<Value, String> {
        self.verifier
            .verify(ticket, now, principal, namespace, capability)?;
        let mut receipt = json!({"schema":"ailig.ticket-consumption/0.1","ticket_sha256":ticket["ticket_sha256"],"decision_sha256":ticket["decision_sha256"],"principal":principal,"namespace":namespace,"capability":capability,"consumed_at":now});
        receipt["consumption_sha256"] = Value::String(canonical_hash(&receipt)?);
        crate::validate("ticket-consumption", &receipt)?;
        let id = ticket["ticket_sha256"].as_str().expect("validated hash");
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(self.consumed.join(format!("{id}.json")))
            .map_err(|e| {
                if e.kind() == std::io::ErrorKind::AlreadyExists {
                    "ticket was already consumed".into()
                } else {
                    e.to_string()
                }
            })?;
        file.write_all(&serde_json::to_vec(&receipt).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        #[cfg(unix)]
        std::fs::File::open(&self.consumed)
            .and_then(|d| d.sync_all())
            .map_err(|e| e.to_string())?;
        Ok(receipt)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::AuthorizationJournal;
    use std::time::{SystemTime, UNIX_EPOCH};
    #[test]
    fn consumes_once() {
        let root = std::env::temp_dir().join(format!(
            "ailig-consume-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let decision: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/allowed.authorization-decision.json"
        ))
        .unwrap();
        let ticket = AuthorizationJournal::new(&root)
            .unwrap()
            .record(&decision, 1_700_000_110, 60)
            .unwrap()["ticket"]
            .clone();
        let consumer = TicketConsumer::new(&root).unwrap();
        let p = ticket["principal"].as_str().unwrap();
        assert!(
            consumer
                .consume(&ticket, 1_700_000_120, p, "games.pokemon", "namespace.read")
                .is_ok()
        );
        assert!(
            consumer
                .consume(&ticket, 1_700_000_121, p, "games.pokemon", "namespace.read")
                .unwrap_err()
                .contains("already consumed")
        );
        fs::remove_dir_all(root).unwrap();
    }
}
