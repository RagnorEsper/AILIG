//! Append-only, fork-detecting journal for checkpoint transitions.
use crate::validate;
use serde_json::Value;
use std::{
    collections::BTreeMap,
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal {
    transitions: PathBuf,
    predecessors: PathBuf,
}
impl MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let base = root
            .as_ref()
            .join("mutation-recovery-audit-trust-evaluation-transitions");
        let transitions = base.join("transitions");
        let predecessors = base.join("by-previous");
        fs::create_dir_all(&transitions).map_err(|e| e.to_string())?;
        fs::create_dir_all(&predecessors).map_err(|e| e.to_string())?;
        Ok(Self {
            transitions,
            predecessors,
        })
    }
    fn read(path: &Path, message: &str) -> Result<Value, String> {
        let item: Value = serde_json::from_slice(&fs::read(path).map_err(|_| message.to_string())?)
            .map_err(|_| message.to_string())?;
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-transition",
            &item,
        )
        .map_err(|_| message.to_string())?;
        Ok(item)
    }
    pub fn record(&self, transition: &Value) -> Result<bool, String> {
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-transition",
            transition,
        )?;
        let id = transition["transition_sha256"].as_str().unwrap();
        let previous = transition["previous_checkpoint"]["checkpoint_sha256"]
            .as_str()
            .unwrap();
        let path = self.transitions.join(format!("{id}.json"));
        let claim = self.predecessors.join(format!("{previous}.json"));
        let temporary = self.transitions.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(transition).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        drop(file);
        let publication = fs::hard_link(&temporary, &path);
        let _ = fs::remove_file(&temporary);
        let created = match publication {
            Ok(()) => true,
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                if Self::read(&path, "existing checkpoint transition is unavailable")?
                    != *transition
                {
                    return Err("conflicting checkpoint transition identity already exists".into());
                }
                false
            }
            Err(error) => return Err(error.to_string()),
        };
        match fs::hard_link(&path, &claim) {
            Ok(()) => Ok(created),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing =
                    Self::read(&claim, "checkpoint transition predecessor claim is corrupt")?;
                if existing["transition_sha256"] != id {
                    if created {
                        let _ = fs::remove_file(&path);
                    }
                    return Err("checkpoint transition fork detected".into());
                }
                Ok(created)
            }
            Err(_) => {
                if created {
                    let _ = fs::remove_file(&path);
                }
                Err("checkpoint transition predecessor claim failed".into())
            }
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut transition_paths = fs::read_dir(&self.transitions)
            .map_err(|_| "checkpoint transition journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "checkpoint transition journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        transition_paths.retain(|path| {
            path.extension()
                .is_some_and(|extension| extension == "json")
        });
        transition_paths.sort();
        let mut recovered = vec![];
        let mut by_previous = BTreeMap::new();
        for path in transition_paths {
            let item = Self::read(&path, "checkpoint transition journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str()) != item["transition_sha256"].as_str()
            {
                return Err("checkpoint transition journal is corrupt".into());
            }
            let previous = item["previous_checkpoint"]["checkpoint_sha256"]
                .as_str()
                .unwrap()
                .to_string();
            if by_previous.insert(previous, item.clone()).is_some() {
                return Err("checkpoint transition fork detected".into());
            }
            recovered.push(item)
        }
        let mut claim_paths = fs::read_dir(&self.predecessors)
            .map_err(|_| "checkpoint transition predecessor claims are unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "checkpoint transition predecessor claims are unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        claim_paths.retain(|path| {
            path.extension()
                .is_some_and(|extension| extension == "json")
        });
        claim_paths.sort();
        let mut claims = BTreeMap::new();
        for path in claim_paths {
            let item = Self::read(&path, "checkpoint transition predecessor claim is corrupt")?;
            let previous = item["previous_checkpoint"]["checkpoint_sha256"]
                .as_str()
                .unwrap()
                .to_string();
            if path.file_stem().and_then(|stem| stem.to_str()) != Some(previous.as_str())
                || claims.insert(previous, item).is_some()
            {
                return Err("checkpoint transition predecessor claim is corrupt".into());
            }
        }
        if claims != by_previous {
            return Err("checkpoint transition journal and predecessor claims diverge".into());
        }
        Ok(recovered)
    }
}
