//! Append-only journal for complete audit trust evaluation checkpoints.
use crate::validate;
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryAuditTrustEvaluationCheckpointJournal {
    checkpoints: PathBuf,
}
impl MutationRecoveryAuditTrustEvaluationCheckpointJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let checkpoints = root
            .as_ref()
            .join("mutation-recovery-audit-trust-evaluation-checkpoints");
        fs::create_dir_all(&checkpoints).map_err(|e| e.to_string())?;
        Ok(Self { checkpoints })
    }
    pub fn record(&self, checkpoint: &Value) -> Result<bool, String> {
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint",
            checkpoint,
        )?;
        let id = checkpoint["checkpoint_sha256"].as_str().unwrap();
        let path = self.checkpoints.join(format!("{id}.json"));
        let temporary = self.checkpoints.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(checkpoint).map_err(|e| e.to_string())?)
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
                        .map_err(|_| "existing audit trust evaluation checkpoint is unavailable")?,
                )
                .map_err(|_| "existing audit trust evaluation checkpoint is unavailable")?;
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint",
                    &existing,
                )
                .map_err(|_| "existing audit trust evaluation checkpoint is unavailable")?;
                if existing != *checkpoint {
                    return Err(
                        "conflicting audit trust evaluation checkpoint already exists".into(),
                    );
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.checkpoints)
            .map_err(|_| "audit trust evaluation checkpoint journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "audit trust evaluation checkpoint journal is unavailable")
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
                &fs::read(&path)
                    .map_err(|_| "audit trust evaluation checkpoint journal is corrupt")?,
            )
            .map_err(|_| "audit trust evaluation checkpoint journal is corrupt")?;
            validate("mutation-recovery-audit-trust-evaluation-checkpoint", &item)
                .map_err(|_| "audit trust evaluation checkpoint journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str()) != item["checkpoint_sha256"].as_str()
            {
                return Err("audit trust evaluation checkpoint journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
}
