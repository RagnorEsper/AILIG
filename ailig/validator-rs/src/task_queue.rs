//! Pure queued-state transition and append-only idempotent queue journal.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub fn build_task_queue_entry(
    task: &Value,
    admission: &Value,
    schedule: &Value,
    queue_id: &str,
    queued_elapsed_ms: u64,
) -> Result<Value, String> {
    validate("async-task", task)?;
    validate("task-admission", admission)?;
    validate("task-schedule", schedule)?;
    if admission["schema"] != "ailig.task-admission/0.2" || admission["decision"] != "accepted" {
        return Err("queue entry requires accepted scheduled admission".into());
    }
    if admission["task_sha256"] != task["task_sha256"]
        || admission["resource_budget_sha256"] != task["resource_budget_sha256"]
        || admission["schedule_sha256"] != schedule["schedule_sha256"]
    {
        return Err("queue entry input binding mismatch".into());
    }
    if queued_elapsed_ms < admission["observed_elapsed_ms"].as_u64().unwrap()
        || queued_elapsed_ms >= schedule["deadline_ms"].as_u64().unwrap()
    {
        return Err("queue transition time outside accepted schedule".into());
    }
    let mut entry = json!({"schema":"ailig.task-queue-entry/0.1","queue_id":queue_id,"task_sha256":task["task_sha256"],"admission_sha256":admission["admission_sha256"],"schedule_sha256":schedule["schedule_sha256"],"idempotency_key_sha256":task["idempotency_key_sha256"],"observed_epoch_sha256":schedule["observed_epoch_sha256"],"queued_elapsed_ms":queued_elapsed_ms,"state":"queued","authorize":false,"apply":false,"read_only":true});
    entry["entry_sha256"] = Value::String(canonical_hash(&entry)?);
    validate("task-queue-entry", &entry)?;
    Ok(entry)
}
pub struct TaskQueueJournal {
    entries: PathBuf,
}
impl TaskQueueJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let entries = root.as_ref().join("task-queue-entries");
        fs::create_dir_all(&entries).map_err(|e| e.to_string())?;
        Ok(Self { entries })
    }
    pub fn record(&self, entry: &Value) -> Result<bool, String> {
        validate("task-queue-entry", entry)?;
        let id = entry["idempotency_key_sha256"].as_str().unwrap();
        let path = self.entries.join(format!("{id}.json"));
        let temporary = self.entries.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(entry).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        drop(file);
        let publication = fs::hard_link(&temporary, &path);
        let _ = fs::remove_file(&temporary);
        match publication {
            Ok(()) => Ok(true),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value = serde_json::from_slice(
                    &fs::read(path).map_err(|_| "existing task queue entry is unavailable")?,
                )
                .map_err(|_| "existing task queue entry is unavailable")?;
                validate("task-queue-entry", &existing)
                    .map_err(|_| "existing task queue entry is unavailable")?;
                if existing != *entry {
                    return Err("conflicting task queue entry already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.entries)
            .map_err(|_| "task queue journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "task queue journal is unavailable")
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
                &fs::read(&path).map_err(|_| "task queue journal is corrupt")?,
            )
            .map_err(|_| "task queue journal is corrupt")?;
            validate("task-queue-entry", &item).map_err(|_| "task queue journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str())
                != item["idempotency_key_sha256"].as_str()
            {
                return Err("task queue journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
}
