//! Append-only journal for compact checkpoint chain receipts.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal {
    receipts: PathBuf,
}
impl MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let receipts = root
            .as_ref()
            .join("mutation-recovery-audit-trust-evaluation-chain-receipts");
        fs::create_dir_all(&receipts).map_err(|e| e.to_string())?;
        Ok(Self { receipts })
    }
    pub fn record(&self, receipt: &Value) -> Result<bool, String> {
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt",
            receipt,
        )?;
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
                        .map_err(|_| "existing checkpoint chain receipt is unavailable")?,
                )
                .map_err(|_| "existing checkpoint chain receipt is unavailable")?;
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt",
                    &existing,
                )
                .map_err(|_| "existing checkpoint chain receipt is unavailable")?;
                if existing != *receipt {
                    return Err("conflicting checkpoint chain receipt already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.receipts)
            .map_err(|_| "checkpoint chain receipt journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "checkpoint chain receipt journal is unavailable")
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
                &fs::read(&path).map_err(|_| "checkpoint chain receipt journal is corrupt")?,
            )
            .map_err(|_| "checkpoint chain receipt journal is corrupt")?;
            validate(
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt",
                &item,
            )
            .map_err(|_| "checkpoint chain receipt journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str()) != item["receipt_sha256"].as_str() {
                return Err("checkpoint chain receipt journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
    pub fn inventory(&self, genesis: Option<&str>, target: Option<&str>) -> Result<Value, String> {
        for (name, value) in [("genesis", genesis), ("target", target)] {
            if let Some(value) = value
                && (value.len() != 64
                    || !value
                        .bytes()
                        .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)))
            {
                return Err(format!("invalid checkpoint chain {name} filter"));
            }
        }
        let entries = self
            .recover()?
            .into_iter()
            .filter(|receipt| {
                genesis.is_none_or(|value| receipt["genesis_checkpoint_sha256"] == value)
                    && target.is_none_or(|value| receipt["target_checkpoint_sha256"] == value)
            })
            .collect::<Vec<_>>();
        let count = entries.len();
        let mut inventory = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory/0.1","genesis_checkpoint_sha256":genesis,"target_checkpoint_sha256":target,"entries":entries,"count":count,"read_only":true});
        inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory",
            &inventory,
        )?;
        Ok(inventory)
    }
    pub fn select(&self, receipt_sha256: &str) -> Result<Value, String> {
        if receipt_sha256.len() != 64
            || !receipt_sha256
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return Err("invalid checkpoint chain receipt selection identity".into());
        }
        let receipt = self
            .recover()?
            .into_iter()
            .find(|item| item["receipt_sha256"] == receipt_sha256);
        let found = receipt.is_some();
        let mut selection = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection/0.1","requested_receipt_sha256":receipt_sha256,"found":found,"receipt":receipt,"read_only":true});
        selection["selection_sha256"] = Value::String(canonical_hash(&selection)?);
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection",
            &selection,
        )?;
        Ok(selection)
    }
}
