//! Append-only durable journal for canonical recovery scan sessions.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryScanJournal {
    sessions: PathBuf,
}
pub fn bind_mutation_recovery_scan_session(session: &Value) -> Result<Value, String> {
    validate("mutation-recovery-scan-session", session)?;
    let context = canonical_hash(
        &json!({"schema":"ailig.mutation-recovery-context/0.1","directories":["mutation-states","mutation-transcripts","mutation-transcript-receipts"]}),
    )?;
    let mut record = json!({"schema":"ailig.mutation-recovery-scan-record/0.1","context_sha256":context,"storage_epoch_sha256":session["attempts"].as_array().unwrap().last().unwrap()["after_sha256"],"session":session});
    record["record_sha256"] = Value::String(canonical_hash(&record)?);
    validate("mutation-recovery-scan-record", &record)?;
    Ok(record)
}
impl MutationRecoveryScanJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let sessions = root.as_ref().join("mutation-recovery-scan-sessions");
        fs::create_dir_all(&sessions).map_err(|e| e.to_string())?;
        Ok(Self { sessions })
    }
    pub fn record(&self, session: &Value) -> Result<bool, String> {
        let record = bind_mutation_recovery_scan_session(session)?;
        let id = record["record_sha256"].as_str().expect("hash");
        let path = self.sessions.join(format!("{id}.json"));
        let temporary = self.sessions.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(&record).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        drop(file);
        let publication = fs::hard_link(&temporary, &path);
        let _ = fs::remove_file(&temporary);
        match publication {
            Ok(()) => Ok(true),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value = serde_json::from_slice(
                    &fs::read(path).map_err(|_| "existing recovery scan session is unavailable")?,
                )
                .map_err(|_| "existing recovery scan session is unavailable")?;
                validate("mutation-recovery-scan-record", &existing)
                    .map_err(|_| "existing recovery scan session is unavailable")?;
                if existing != record {
                    return Err("conflicting recovery scan session already exists".into());
                }
                Ok(false)
            }
            Err(e) => Err(e.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.sessions)
            .map_err(|_| "recovery scan session journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|e| e.path())
                    .map_err(|_| "recovery scan session journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.retain(|path| path.extension().is_some_and(|e| e == "json"));
        paths.sort();
        let mut recovered = vec![];
        for path in paths {
            let item: Value = serde_json::from_slice(
                &fs::read(&path).map_err(|_| "recovery scan session journal is corrupt")?,
            )
            .map_err(|_| "recovery scan session journal is corrupt")?;
            validate("mutation-recovery-scan-record", &item)
                .map_err(|_| "recovery scan session journal is corrupt")?;
            if path.file_stem().and_then(|s| s.to_str()) != item["record_sha256"].as_str() {
                return Err("recovery scan session journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
    pub fn select(&self, context: &str, epoch: &str) -> Result<Value, String> {
        let valid_hash = |value: &str| {
            value.len() == 64
                && value
                    .bytes()
                    .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        };
        if !valid_hash(context) {
            return Err("invalid recovery scan context".into());
        }
        if !valid_hash(epoch) {
            return Err("invalid recovery scan storage epoch".into());
        }
        let mut records = self
            .recover()?
            .into_iter()
            .filter(|record| {
                record["context_sha256"] == context && record["storage_epoch_sha256"] == epoch
            })
            .collect::<Vec<_>>();
        records.sort_by_key(|record| record["record_sha256"].as_str().unwrap().to_owned());
        let mut selection = json!({"schema":"ailig.mutation-recovery-scan-selection/0.1","context_sha256":context,"storage_epoch_sha256":epoch,"matched":!records.is_empty(),"records":records});
        selection["selection_sha256"] = Value::String(canonical_hash(&selection)?);
        validate("mutation-recovery-scan-selection", &selection)?;
        Ok(selection)
    }
}
