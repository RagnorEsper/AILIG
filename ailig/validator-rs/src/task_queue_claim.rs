//! Chained, durable, non-executing queued-to-claimed transition.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub fn build_task_queue_claim(
    entry: &Value,
    selection: &Value,
    capacity: &Value,
    sequence: u64,
    previous_claim_sha256: Option<&str>,
    claimed_elapsed_ms: u64,
    lease_duration_ms: u64,
) -> Result<Value, String> {
    validate("task-queue-entry", entry)?;
    validate("task-queue-selection", selection)?;
    validate("executor-capacity", capacity)?;
    if selection["found"] != true || selection["selected_entry_sha256"] != entry["entry_sha256"] {
        return Err("task queue claim selection binding mismatch".into());
    }
    if capacity["observed_epoch_sha256"] != entry["observed_epoch_sha256"]
        || selection["observed_epoch_sha256"] != entry["observed_epoch_sha256"]
    {
        return Err("task queue claim epoch mismatch".into());
    }
    if sequence > u32::MAX as u64 || (sequence == 0) != (previous_claim_sha256.is_none()) {
        return Err("task queue claim predecessor mismatch".into());
    }
    if claimed_elapsed_ms
        < entry["queued_elapsed_ms"]
            .as_u64()
            .unwrap()
            .max(selection["observed_elapsed_ms"].as_u64().unwrap())
        || claimed_elapsed_ms > 604_800_000
    {
        return Err("task queue claim time out of range".into());
    }
    if !(1..=86_400_000).contains(&lease_duration_ms)
        || claimed_elapsed_ms + lease_duration_ms > 604_800_000
    {
        return Err("task queue claim lease out of range".into());
    }
    let mut claim = json!({"schema":"ailig.task-queue-claim/0.1","sequence":sequence,"previous_claim_sha256":previous_claim_sha256,"queue_entry_sha256":entry["entry_sha256"],"selection_sha256":selection["selection_sha256"],"executor_id":capacity["executor_id"],"capacity_sha256":capacity["capacity_sha256"],"observed_epoch_sha256":entry["observed_epoch_sha256"],"claimed_elapsed_ms":claimed_elapsed_ms,"lease_deadline_ms":claimed_elapsed_ms+lease_duration_ms,"fairness_before":selection["consecutive_priority_picks"],"fairness_after":selection["next_consecutive_priority_picks"],"state":"claimed","start":false,"authorize":false,"apply":false,"read_only":true});
    claim["claim_sha256"] = Value::String(canonical_hash(&claim)?);
    validate("task-queue-claim", &claim)?;
    Ok(claim)
}
pub struct TaskQueueClaimJournal {
    claims: PathBuf,
}
impl TaskQueueClaimJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let claims = root.as_ref().join("task-queue-claims");
        fs::create_dir_all(&claims).map_err(|e| e.to_string())?;
        Ok(Self { claims })
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.claims)
            .map_err(|_| "task queue claim journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "task queue claim journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.retain(|path| {
            path.extension()
                .is_some_and(|extension| extension == "json")
        });
        paths.sort();
        let mut result: Vec<Value> = vec![];
        for path in paths {
            let item: Value = serde_json::from_slice(
                &fs::read(&path).map_err(|_| "task queue claim journal is corrupt")?,
            )
            .map_err(|_| "task queue claim journal is corrupt")?;
            validate("task-queue-claim", &item)
                .map_err(|_| "task queue claim journal is corrupt")?;
            let expected = format!("{:010}.json", result.len());
            let predecessor = result
                .last()
                .map(|value| value["claim_sha256"].clone())
                .unwrap_or(Value::Null);
            if path.file_name().and_then(|name| name.to_str()) != Some(&expected)
                || item["sequence"].as_u64() != Some(result.len() as u64)
                || item["previous_claim_sha256"] != predecessor
                || result
                    .iter()
                    .any(|value| value["queue_entry_sha256"] == item["queue_entry_sha256"])
            {
                return Err("task queue claim journal is corrupt".into());
            }
            result.push(item)
        }
        Ok(result)
    }
    pub fn record(&self, claim: &Value) -> Result<bool, String> {
        validate("task-queue-claim", claim)?;
        let recovered = self.recover()?;
        if recovered.iter().any(|value| value == claim) {
            return Ok(false);
        }
        if recovered
            .iter()
            .any(|value| value["queue_entry_sha256"] == claim["queue_entry_sha256"])
        {
            return Err("task queue entry already claimed".into());
        }
        let predecessor = recovered
            .last()
            .map(|value| value["claim_sha256"].clone())
            .unwrap_or(Value::Null);
        if claim["sequence"].as_u64() != Some(recovered.len() as u64)
            || claim["previous_claim_sha256"] != predecessor
        {
            return Err("task queue claim chain mismatch".into());
        }
        let path = self.claims.join(format!("{:010}.json", recovered.len()));
        let temporary = self.claims.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(claim).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        drop(file);
        let publication = fs::hard_link(&temporary, &path);
        let _ = fs::remove_file(&temporary);
        match publication {
            Ok(()) => Ok(true),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                Err("conflicting task queue claim sequence".into())
            }
            Err(error) => Err(error.to_string()),
        }
    }
}
