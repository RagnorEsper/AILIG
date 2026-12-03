//! Append-only journal for read-only recovery simulation audit checkpoints.
use crate::validate;
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoverySimulationAuditJournal {
    audits: PathBuf,
}
impl MutationRecoverySimulationAuditJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let audits = root.as_ref().join("mutation-recovery-simulation-audits");
        fs::create_dir_all(&audits).map_err(|e| e.to_string())?;
        Ok(Self { audits })
    }
    pub fn record(&self, audit: &Value) -> Result<bool, String> {
        validate("mutation-recovery-simulation-audit", audit)?;
        let id = audit["audit_sha256"].as_str().unwrap();
        let path = self.audits.join(format!("{id}.json"));
        let temporary = self.audits.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(audit).map_err(|e| e.to_string())?)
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
                        .map_err(|_| "existing recovery simulation audit is unavailable")?,
                )
                .map_err(|_| "existing recovery simulation audit is unavailable")?;
                validate("mutation-recovery-simulation-audit", &existing)
                    .map_err(|_| "existing recovery simulation audit is unavailable")?;
                if existing != *audit {
                    return Err("conflicting recovery simulation audit already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.audits)
            .map_err(|_| "recovery simulation audit journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "recovery simulation audit journal is unavailable")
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
                &fs::read(&path).map_err(|_| "recovery simulation audit journal is corrupt")?,
            )
            .map_err(|_| "recovery simulation audit journal is corrupt")?;
            validate("mutation-recovery-simulation-audit", &item)
                .map_err(|_| "recovery simulation audit journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str()) != item["audit_sha256"].as_str() {
                return Err("recovery simulation audit journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
}
