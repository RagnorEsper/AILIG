//! Append-only journal for immutable verification audit requests.
use crate::validate;
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal {
    requests: PathBuf,
}
impl MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let requests = root
            .as_ref()
            .join("mutation-recovery-audit-trust-evaluation-chain-verification-audit-requests");
        fs::create_dir_all(&requests).map_err(|e| e.to_string())?;
        Ok(Self { requests })
    }
    pub fn record(&self, request: &Value) -> Result<bool, String> {
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request",
            request,
        )?;
        let id = request["request_sha256"].as_str().unwrap();
        let path = self.requests.join(format!("{id}.json"));
        let temporary = self.requests.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(request).map_err(|e| e.to_string())?)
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
                        .map_err(|_| "existing verification audit request is unavailable")?,
                )
                .map_err(|_| "existing verification audit request is unavailable")?;
                validate("mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request",&existing).map_err(|_|"existing verification audit request is unavailable")?;
                if existing != *request {
                    return Err("conflicting verification audit request already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.requests)
            .map_err(|_| "verification audit request journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "verification audit request journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.retain(|path| path.extension().is_some_and(|value| value == "json"));
        paths.sort();
        let mut recovered = vec![];
        for path in paths {
            let item: Value = serde_json::from_slice(
                &fs::read(&path).map_err(|_| "verification audit request journal is corrupt")?,
            )
            .map_err(|_| "verification audit request journal is corrupt")?;
            validate("mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request",&item).map_err(|_|"verification audit request journal is corrupt")?;
            if path.file_stem().and_then(|v| v.to_str()) != item["request_sha256"].as_str() {
                return Err("verification audit request journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
}
