//! Append-only durable journal for non-applying recovery simulation plans.
use crate::validate;
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);
pub struct MutationRecoverySimulationPlanJournal {
    plans: PathBuf,
}
impl MutationRecoverySimulationPlanJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let plans = root.as_ref().join("mutation-recovery-simulation-plans");
        fs::create_dir_all(&plans).map_err(|e| e.to_string())?;
        Ok(Self { plans })
    }
    pub fn record(&self, plan: &Value) -> Result<bool, String> {
        validate("mutation-recovery-simulation-plan", plan)?;
        let id = plan["plan_sha256"].as_str().unwrap();
        let path = self.plans.join(format!("{id}.json"));
        let temporary = self.plans.join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(plan).map_err(|e| e.to_string())?)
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
                        .map_err(|_| "existing recovery simulation plan is unavailable")?,
                )
                .map_err(|_| "existing recovery simulation plan is unavailable")?;
                validate("mutation-recovery-simulation-plan", &existing)
                    .map_err(|_| "existing recovery simulation plan is unavailable")?;
                if existing != *plan {
                    return Err("conflicting recovery simulation plan already exists".into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.plans)
            .map_err(|_| "recovery simulation plan journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "recovery simulation plan journal is unavailable")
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
                &fs::read(&path).map_err(|_| "recovery simulation plan journal is corrupt")?,
            )
            .map_err(|_| "recovery simulation plan journal is corrupt")?;
            validate("mutation-recovery-simulation-plan", &item)
                .map_err(|_| "recovery simulation plan journal is corrupt")?;
            if path.file_stem().and_then(|stem| stem.to_str()) != item["plan_sha256"].as_str() {
                return Err("recovery simulation plan journal is corrupt".into());
            }
            recovered.push(item)
        }
        Ok(recovered)
    }
}
