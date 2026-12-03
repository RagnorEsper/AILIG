//! Append-only journal for immutable audit trust session opening receipts.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryAuditTrustSessionJournal {
    receipts: PathBuf,
}
impl MutationRecoveryAuditTrustSessionJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let receipts = root.as_ref().join("mutation-recovery-audit-trust-sessions");
        fs::create_dir_all(&receipts).map_err(|e| e.to_string())?;
        Ok(Self { receipts })
    }
    pub fn record(&self, receipt: &Value) -> Result<bool, String> {
        validate("mutation-recovery-audit-trust-session-receipt", receipt)?;
        let id = receipt["receipt_sha256"].as_str().unwrap();
        let path = self.receipts.join(format!("{id}.json"));
        let temporary = self.receipts.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(receipt).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        drop(file);
        let publication = fs::hard_link(&temporary, &path);
        let _ = fs::remove_file(&temporary);
        match publication {
            Ok(()) => Ok(true),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value = serde_json::from_slice(
                    &fs::read(path)
                        .map_err(|_| "existing audit trust session receipt is unavailable")?,
                )
                .map_err(|_| "existing audit trust session receipt is unavailable")?;
                validate("mutation-recovery-audit-trust-session-receipt", &existing)
                    .map_err(|_| "existing audit trust session receipt is unavailable")?;
                if existing != *receipt {
                    return Err("conflicting audit trust session receipt already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.receipts)
            .map_err(|_| "audit trust session receipt journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "audit trust session receipt journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.retain(|path| {
            path.extension()
                .is_some_and(|extension| extension == "json")
        });
        paths.sort();
        let mut recovered = vec![];
        for path in paths {
            let item: Value = serde_json::from_slice(
                &fs::read(&path).map_err(|_| "audit trust session receipt journal is corrupt")?,
            )
            .map_err(|_| "audit trust session receipt journal is corrupt")?;
            validate("mutation-recovery-audit-trust-session-receipt", &item)
                .map_err(|_| "audit trust session receipt journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str()) != item["receipt_sha256"].as_str() {
                return Err("audit trust session receipt journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
    pub fn inventory(&self, policy: Option<&str>) -> Result<Value, String> {
        if let Some(value) = policy
            && (value.len() != 64
                || !value
                    .bytes()
                    .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)))
        {
            return Err("invalid audit trust policy filter".into());
        }
        let entries = self
            .recover()?
            .into_iter()
            .filter(|receipt| policy.is_none_or(|value| receipt["policy_sha256"] == value))
            .collect::<Vec<_>>();
        let count = entries.len();
        let mut inventory = json!({"schema":"ailig.mutation-recovery-audit-trust-session-inventory/0.1","policy_sha256":policy,"entries":entries,"count":count,"read_only":true});
        inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
        validate(
            "mutation-recovery-audit-trust-session-inventory",
            &inventory,
        )?;
        Ok(inventory)
    }
}
