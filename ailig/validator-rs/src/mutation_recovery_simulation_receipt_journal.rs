//! Append-only journal for self-contained recovery simulation receipts.
use crate::validate;
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoverySimulationReceiptJournal {
    receipts: PathBuf,
}
impl MutationRecoverySimulationReceiptJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let receipts = root.as_ref().join("mutation-recovery-simulation-receipts");
        fs::create_dir_all(&receipts).map_err(|e| e.to_string())?;
        Ok(Self { receipts })
    }
    pub fn record(&self, receipt: &Value) -> Result<bool, String> {
        validate("mutation-recovery-simulation-receipt", receipt)?;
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
                        .map_err(|_| "existing recovery simulation receipt is unavailable")?,
                )
                .map_err(|_| "existing recovery simulation receipt is unavailable")?;
                validate("mutation-recovery-simulation-receipt", &existing)
                    .map_err(|_| "existing recovery simulation receipt is unavailable")?;
                if existing != *receipt {
                    return Err("conflicting recovery simulation receipt already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.receipts)
            .map_err(|_| "recovery simulation receipt journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "recovery simulation receipt journal is unavailable")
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
                &fs::read(&path).map_err(|_| "recovery simulation receipt journal is corrupt")?,
            )
            .map_err(|_| "recovery simulation receipt journal is corrupt")?;
            validate("mutation-recovery-simulation-receipt", &item)
                .map_err(|_| "recovery simulation receipt journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str()) != item["receipt_sha256"].as_str() {
                return Err("recovery simulation receipt journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
}
