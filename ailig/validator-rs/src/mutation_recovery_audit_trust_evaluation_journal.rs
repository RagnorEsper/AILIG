//! Append-only journal for session-bound audit trust evaluations.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryAuditTrustEvaluationJournal {
    evaluations: PathBuf,
}
impl MutationRecoveryAuditTrustEvaluationJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let evaluations = root
            .as_ref()
            .join("mutation-recovery-audit-trust-evaluations");
        fs::create_dir_all(&evaluations).map_err(|e| e.to_string())?;
        Ok(Self { evaluations })
    }
    pub fn record(&self, evaluation: &Value) -> Result<bool, String> {
        validate(
            "mutation-recovery-audit-trust-session-evaluation",
            evaluation,
        )?;
        let id = evaluation["binding_sha256"].as_str().unwrap();
        let path = self.evaluations.join(format!("{id}.json"));
        let temporary = self.evaluations.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(evaluation).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        drop(file);
        let publication = fs::hard_link(&temporary, &path);
        let _ = fs::remove_file(&temporary);
        match publication {
            Ok(()) => Ok(true),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value =
                    serde_json::from_slice(&fs::read(path).map_err(
                        |_| "existing session-bound audit trust evaluation is unavailable",
                    )?)
                    .map_err(|_| "existing session-bound audit trust evaluation is unavailable")?;
                validate(
                    "mutation-recovery-audit-trust-session-evaluation",
                    &existing,
                )
                .map_err(|_| "existing session-bound audit trust evaluation is unavailable")?;
                if existing != *evaluation {
                    return Err(
                        "conflicting session-bound audit trust evaluation already exists".into(),
                    );
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.evaluations)
            .map_err(|_| "session-bound audit trust evaluation journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "session-bound audit trust evaluation journal is unavailable")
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
                    .map_err(|_| "session-bound audit trust evaluation journal is corrupt")?,
            )
            .map_err(|_| "session-bound audit trust evaluation journal is corrupt")?;
            validate("mutation-recovery-audit-trust-session-evaluation", &item)
                .map_err(|_| "session-bound audit trust evaluation journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str()) != item["binding_sha256"].as_str() {
                return Err("session-bound audit trust evaluation journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
    pub fn inventory(&self, policy: Option<&str>, status: Option<&str>) -> Result<Value, String> {
        if let Some(value) = policy
            && (value.len() != 64
                || !value
                    .bytes()
                    .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)))
        {
            return Err("invalid audit trust policy filter".into());
        }
        if status.is_some_and(|value| !matches!(value, "trusted" | "untrusted")) {
            return Err("invalid audit trust status filter".into());
        }
        let entries = self
            .recover()?
            .into_iter()
            .filter(|item| {
                policy.is_none_or(|value| item["session_receipt"]["policy_sha256"] == value)
                    && status.is_none_or(|value| item["evaluation"]["status"] == value)
            })
            .collect::<Vec<_>>();
        let count = entries.len();
        let mut inventory = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-inventory/0.1","policy_sha256":policy,"status":status,"entries":entries,"count":count,"read_only":true});
        inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
        validate(
            "mutation-recovery-audit-trust-evaluation-inventory",
            &inventory,
        )?;
        Ok(inventory)
    }
}
