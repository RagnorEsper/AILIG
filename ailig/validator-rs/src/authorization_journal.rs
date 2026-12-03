//! Durable authorization journal; a ticket is returned only after persistence.

use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};

use crate::{canonical_hash, validate};

pub struct AuthorizationJournal {
    records: PathBuf,
}

impl AuthorizationJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let records = root.as_ref().join("authorization-records");
        fs::create_dir_all(&records).map_err(|error| error.to_string())?;
        Ok(Self { records })
    }

    pub fn record(&self, decision: &Value, now: u64, ttl: u64) -> Result<Value, String> {
        validate("authorization-decision", decision)?;
        if !(1..=300).contains(&ttl) {
            return Err("ticket ttl must be between 1 and 300 seconds".into());
        }
        let ticket = if decision["allowed"] == true {
            let mut value = json!({
                "schema": "ailig.authorization-ticket/0.1",
                "decision_sha256": decision["decision_sha256"],
                "principal": decision["acceptance"]["principal"],
                "namespace": decision["policy"]["namespace"],
                "capability": decision["capability"],
                "issued_at": now,
                "expires_at": now.checked_add(ttl).ok_or("ticket expiry overflow")?,
            });
            value["ticket_sha256"] = Value::String(canonical_hash(&value)?);
            value
        } else {
            Value::Null
        };
        let mut record = json!({
            "schema": "ailig.authorization-record/0.1",
            "decision": decision,
            "recorded_at": now,
            "ticket": ticket,
        });
        record["record_sha256"] = Value::String(canonical_hash(&record)?);
        validate("authorization-record", &record)?;
        let identity = decision["decision_sha256"]
            .as_str()
            .expect("validated hash");
        let path = self.records.join(format!("{identity}.json"));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .map_err(|error| {
                if error.kind() == std::io::ErrorKind::AlreadyExists {
                    "authorization decision was already recorded".into()
                } else {
                    error.to_string()
                }
            })?;
        file.write_all(&serde_json::to_vec(&record).map_err(|error| error.to_string())?)
            .map_err(|error| error.to_string())?;
        file.sync_all().map_err(|error| error.to_string())?;
        #[cfg(unix)]
        std::fs::File::open(&self.records)
            .and_then(|directory| directory.sync_all())
            .map_err(|error| error.to_string())?;
        Ok(record)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn persists_before_ticket_and_rejects_duplicate() {
        let root = std::env::temp_dir().join(format!(
            "ailig-authz-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let journal = AuthorizationJournal::new(&root).unwrap();
        let decision: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/allowed.authorization-decision.json"
        ))
        .unwrap();
        let record = journal.record(&decision, 1_700_000_110, 60).unwrap();
        assert_eq!(record["ticket"]["expires_at"], 1_700_000_170_u64);
        assert!(
            journal
                .record(&decision, 1_700_000_111, 60)
                .unwrap_err()
                .contains("already recorded")
        );
        fs::remove_dir_all(root).unwrap();
    }
}
