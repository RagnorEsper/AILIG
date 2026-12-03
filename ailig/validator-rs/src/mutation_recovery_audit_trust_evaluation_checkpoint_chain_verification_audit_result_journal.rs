//! Append-only one-result-per-request journal for verification audits.
use crate::{
    MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal,
    canonical_hash, validate,
};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal {
    root: PathBuf,
    results: PathBuf,
}
impl MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let root = root.as_ref().to_path_buf();
        let results =
            root.join("mutation-recovery-audit-trust-evaluation-chain-verification-audit-results");
        fs::create_dir_all(&results).map_err(|e| e.to_string())?;
        Ok(Self { root, results })
    }
    fn exact_request(&self, result: &Value) -> Result<(), String> {
        let requests=MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal::new(&self.root)?.recover()?;
        let request = requests
            .iter()
            .find(|item| item["request_sha256"] == result["request_sha256"])
            .ok_or("verification audit result has no exact persisted request")?;
        if request["selection"]["requested_verification_sha256"] != result["verification_sha256"] {
            return Err("verification audit result has no exact persisted request".into());
        }
        Ok(())
    }
    pub fn record(&self, result: &Value) -> Result<bool, String> {
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result",
            result,
        )?;
        self.exact_request(result)?;
        let id = result["request_sha256"].as_str().unwrap();
        let path = self.results.join(format!("{id}.json"));
        let temporary = self.results.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(result).map_err(|e| e.to_string())?)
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
                        .map_err(|_| "existing verification audit result is unavailable")?,
                )
                .map_err(|_| "existing verification audit result is unavailable")?;
                validate("mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result",&existing).map_err(|_|"existing verification audit result is unavailable")?;
                if existing != *result {
                    return Err("conflicting verification audit result already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.results)
            .map_err(|_| "verification audit result journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "verification audit result journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.retain(|path| path.extension().is_some_and(|value| value == "json"));
        paths.sort();
        let mut recovered = vec![];
        for path in paths {
            let item: Value = serde_json::from_slice(
                &fs::read(&path).map_err(|_| "verification audit result journal is corrupt")?,
            )
            .map_err(|_| "verification audit result journal is corrupt")?;
            validate("mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result",&item).map_err(|_|"verification audit result journal is corrupt")?;
            if path.file_stem().and_then(|v| v.to_str()) != item["request_sha256"].as_str()
                || self.exact_request(&item).is_err()
            {
                return Err("verification audit result journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
    pub fn inventory(&self) -> Result<Value, String> {
        let requests = MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal::new(&self.root)?.recover()?;
        let results = self.recover()?;
        let mut entries = vec![];
        let mut pending = 0usize;
        for request in requests {
            let result = results
                .iter()
                .find(|item| item["request_sha256"] == request["request_sha256"])
                .cloned();
            let status = if result.is_some() {
                "complete"
            } else {
                pending += 1;
                "pending"
            };
            entries.push(json!({"request":request,"result":result,"status":status}));
        }
        let count = entries.len();
        let mut inventory = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory/0.1","entries":entries,"pending_count":pending,"complete_count":count-pending,"count":count,"read_only":true});
        inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory",
            &inventory,
        )?;
        Ok(inventory)
    }
    pub fn select(&self, request_sha256: &str) -> Result<Value, String> {
        if request_sha256.len() != 64
            || !request_sha256
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return Err("invalid verification audit selection hash".into());
        }
        let inventory = self.inventory()?;
        let entry = inventory["entries"]
            .as_array()
            .unwrap()
            .iter()
            .find(|item| item["request"]["request_sha256"] == request_sha256)
            .cloned();
        let found = entry.is_some();
        let mut selection = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection/0.1","requested_request_sha256":request_sha256,"found":found,"entry":entry,"read_only":true});
        selection["selection_sha256"] = Value::String(canonical_hash(&selection)?);
        validate(
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection",
            &selection,
        )?;
        Ok(selection)
    }
}
