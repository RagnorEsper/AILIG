//! Append-only receipts bound to already durable mutation transcripts.
use crate::validate;
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationTranscriptReceiptJournal {
    transcripts: PathBuf,
    receipts: PathBuf,
}
impl MutationTranscriptReceiptJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let base = root.as_ref();
        let transcripts = base.join("mutation-transcripts");
        let receipts = base.join("mutation-transcript-receipts");
        fs::create_dir_all(&receipts).map_err(|e| e.to_string())?;
        Ok(Self {
            transcripts,
            receipts,
        })
    }
    fn validate_binding(&self, receipt: &Value) -> Result<(), String> {
        validate("mutation-transcript-receipt", receipt)?;
        let transcript: Value = serde_json::from_slice(
            &fs::read(self.transcripts.join(format!(
                "{}.json",
                receipt["plan_sha256"].as_str().expect("hash")
            )))
            .map_err(|_| "durable mutation transcript is unavailable")?,
        )
        .map_err(|_| "durable mutation transcript is unavailable")?;
        validate("mutation-transcript", &transcript)
            .map_err(|_| "durable mutation transcript is unavailable")?;
        if transcript["transcript_sha256"] != receipt["transcript_sha256"] {
            return Err("receipt does not match durable mutation transcript".into());
        }
        Ok(())
    }
    pub fn record(&self, receipt: &Value) -> Result<bool, String> {
        self.validate_binding(receipt)?;
        let id = receipt["receipt_sha256"].as_str().expect("hash");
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
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value = serde_json::from_slice(
                    &fs::read(self.receipts.join(format!("{id}.json")))
                        .map_err(|_| "existing transcript receipt is unavailable")?,
                )
                .map_err(|_| "existing transcript receipt is unavailable")?;
                self.validate_binding(&existing)
                    .map_err(|_| "existing transcript receipt is unavailable")?;
                if existing != *receipt {
                    return Err("conflicting transcript receipt already exists".into());
                }
                Ok(false)
            }
            Err(e) => Err(e.to_string()),
        }
    }
    pub fn recover(&self, plan: Option<&str>) -> Result<Vec<Value>, String> {
        let mut recovered = vec![];
        for entry in fs::read_dir(&self.receipts)
            .map_err(|_| "mutation transcript receipt journal is unavailable")?
        {
            let path = entry
                .map_err(|_| "mutation transcript receipt journal is unavailable")?
                .path();
            if path.extension().is_none_or(|e| e != "json") {
                continue;
            }
            let item: Value = serde_json::from_slice(
                &fs::read(&path).map_err(|_| "mutation transcript receipt journal is corrupt")?,
            )
            .map_err(|_| "mutation transcript receipt journal is corrupt")?;
            self.validate_binding(&item)
                .map_err(|_| "mutation transcript receipt journal is corrupt")?;
            if path.file_stem().and_then(|s| s.to_str()) != item["receipt_sha256"].as_str() {
                return Err("mutation transcript receipt journal is corrupt".into());
            }
            if plan.is_none_or(|p| item["plan_sha256"] == p) {
                recovered.push(item)
            }
        }
        recovered.sort_by(|a, b| {
            (a["recorded_at"].as_u64(), a["receipt_sha256"].as_str())
                .cmp(&(b["recorded_at"].as_u64(), b["receipt_sha256"].as_str()))
        });
        Ok(recovered)
    }
}
