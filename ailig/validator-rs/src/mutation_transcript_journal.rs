//! Append-only durable journal for complete mutation transcripts.
use crate::validate;
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);

pub struct MutationTranscriptJournal {
    transcripts: PathBuf,
}
impl MutationTranscriptJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let transcripts = root.as_ref().join("mutation-transcripts");
        fs::create_dir_all(&transcripts).map_err(|e| e.to_string())?;
        Ok(Self { transcripts })
    }
    pub fn record(&self, transcript: &Value) -> Result<bool, String> {
        validate("mutation-transcript", transcript)?;
        let id = transcript["plan_sha256"].as_str().expect("hash");
        let path = self.transcripts.join(format!("{id}.json"));
        let temporary = self.transcripts.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(transcript).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        drop(file);
        let publication = fs::hard_link(&temporary, &path);
        let _ = fs::remove_file(&temporary);
        match publication {
            Ok(()) => Ok(true),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value = serde_json::from_slice(
                    &fs::read(self.transcripts.join(format!("{id}.json")))
                        .map_err(|_| "existing mutation transcript is unavailable")?,
                )
                .map_err(|_| "existing mutation transcript is unavailable")?;
                validate("mutation-transcript", &existing)
                    .map_err(|_| "existing mutation transcript is unavailable")?;
                if existing != *transcript {
                    return Err("conflicting mutation transcript already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.transcripts)
            .map_err(|_| "mutation transcript journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|e| e.path())
                    .map_err(|_| "mutation transcript journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.retain(|path| path.extension().is_some_and(|e| e == "json"));
        paths.sort();
        let mut recovered = vec![];
        for path in paths {
            let item: Value = serde_json::from_slice(
                &fs::read(&path).map_err(|_| "mutation transcript journal is corrupt")?,
            )
            .map_err(|_| "mutation transcript journal is corrupt")?;
            validate("mutation-transcript", &item)
                .map_err(|_| "mutation transcript journal is corrupt")?;
            if path.file_stem().and_then(|s| s.to_str()) != item["plan_sha256"].as_str() {
                return Err("mutation transcript journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;
    use std::time::{SystemTime, UNIX_EPOCH};
    #[test]
    fn replay_and_partial_write_fail_closed() {
        let root = std::env::temp_dir().join(format!(
            "ailig-transcript-journal-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let transcript: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/complete.mutation-transcript.json"
        ))
        .unwrap();
        let journal = MutationTranscriptJournal::new(&root).unwrap();
        assert!(journal.record(&transcript).unwrap());
        assert!(!journal.record(&transcript).unwrap());
        assert_eq!(journal.recover().unwrap(), vec![transcript.clone()]);
        fs::write(journal.transcripts.join("0".repeat(64) + ".json"), b"{").unwrap();
        assert!(journal.recover().is_err());
        fs::remove_dir_all(root).unwrap()
    }
}
