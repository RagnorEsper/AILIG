//! Append-only journal for compact selected-chain verifications.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal {
    verifications: PathBuf,
}
impl MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let verifications = root
            .as_ref()
            .join("mutation-recovery-audit-trust-evaluation-chain-verifications");
        fs::create_dir_all(&verifications).map_err(|e| e.to_string())?;
        Ok(Self { verifications })
    }
    pub fn record(&self, verification: &Value) -> Result<bool, String> {
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification",
            verification,
        )?;
        let id = verification["verification_sha256"].as_str().unwrap();
        let path = self.verifications.join(format!("{id}.json"));
        let temporary = self.verifications.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(verification).map_err(|e| e.to_string())?)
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
                        .map_err(|_| "existing checkpoint chain verification is unavailable")?,
                )
                .map_err(|_| "existing checkpoint chain verification is unavailable")?;
                validate("mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification",&existing).map_err(|_|"existing checkpoint chain verification is unavailable")?;
                if existing != *verification {
                    return Err("conflicting checkpoint chain verification already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.verifications)
            .map_err(|_| "checkpoint chain verification journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "checkpoint chain verification journal is unavailable")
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
                &fs::read(&path).map_err(|_| "checkpoint chain verification journal is corrupt")?,
            )
            .map_err(|_| "checkpoint chain verification journal is corrupt")?;
            validate(
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification",
                &item,
            )
            .map_err(|_| "checkpoint chain verification journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str())
                != item["verification_sha256"].as_str()
            {
                return Err("checkpoint chain verification journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
    pub fn inventory(&self, chain: Option<&str>, receipt: Option<&str>) -> Result<Value, String> {
        for (name, value) in [("chain", chain), ("receipt", receipt)] {
            if let Some(value) = value
                && (value.len() != 64
                    || !value
                        .bytes()
                        .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)))
            {
                return Err(format!(
                    "invalid checkpoint chain verification {name} filter"
                ));
            }
        }
        let entries = self
            .recover()?
            .into_iter()
            .filter(|item| {
                chain.is_none_or(|value| item["supplied_chain_sha256"] == value)
                    && receipt
                        .is_none_or(|value| item["selection"]["requested_receipt_sha256"] == value)
            })
            .collect::<Vec<_>>();
        let count = entries.len();
        let mut inventory = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory/0.1","supplied_chain_sha256":chain,"requested_receipt_sha256":receipt,"entries":entries,"count":count,"read_only":true});
        inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory",
            &inventory,
        )?;
        Ok(inventory)
    }
    pub fn select(&self, verification_sha256: &str) -> Result<Value, String> {
        if verification_sha256.len() != 64
            || !verification_sha256
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return Err("invalid checkpoint chain verification selection hash".into());
        }
        let verification = self
            .recover()?
            .into_iter()
            .find(|item| item["verification_sha256"] == verification_sha256);
        let found = verification.is_some();
        let mut selection = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection/0.1","requested_verification_sha256":verification_sha256,"found":found,"verification":verification,"read_only":true});
        selection["selection_sha256"] = Value::String(canonical_hash(&selection)?);
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection",
            &selection,
        )?;
        Ok(selection)
    }
}
