//! Detect concurrent storage changes around a read-only recovery inventory scan.
use crate::{
    MutationRecoveryScanJournal, canonical_hash, inspect_mutation_recovery_inventory, validate,
};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    fs,
    path::{Path, PathBuf},
};
const DIRECTORIES: [&str; 3] = [
    "mutation-states",
    "mutation-transcripts",
    "mutation-transcript-receipts",
];
fn descendants(directory: &Path, paths: &mut Vec<PathBuf>) -> Result<(), String> {
    for entry in fs::read_dir(directory).map_err(|e| e.to_string())? {
        let path = entry.map_err(|e| e.to_string())?.path();
        paths.push(path.clone());
        if path.is_dir() {
            descendants(&path, paths)?
        }
    }
    Ok(())
}
pub fn recovery_storage_fingerprint(root: impl AsRef<Path>) -> Result<String, String> {
    let base = root.as_ref();
    let mut entries = vec![];
    for name in DIRECTORIES {
        let directory = base.join(name);
        if !directory.exists() {
            continue;
        }
        let mut paths = vec![];
        descendants(&directory, &mut paths)?;
        paths.sort_by_key(|path| {
            path.strip_prefix(base)
                .map(|p| p.to_string_lossy().replace('\\', "/"))
                .unwrap_or_default()
        });
        for path in paths {
            let relative = path
                .strip_prefix(base)
                .map_err(|e| e.to_string())?
                .to_string_lossy()
                .replace('\\', "/");
            if path.is_dir() {
                entries.push(json!({"path":relative,"kind":"directory","sha256":null}))
            } else if path.is_file() {
                let digest = fs::read(&path)
                    .ok()
                    .map(|bytes| format!("{:x}", Sha256::digest(bytes)));
                entries.push(json!({"path":relative,"kind":"file","sha256":digest}))
            } else {
                entries.push(json!({"path":relative,"kind":"other","sha256":null}))
            }
        }
    }
    canonical_hash(&Value::Array(entries))
}
fn scan_with_barrier<F>(base: &Path, after_inventory: F) -> Result<Value, String>
where
    F: FnOnce(&Path) -> Result<(), String>,
{
    let before = recovery_storage_fingerprint(base)?;
    let inventory = inspect_mutation_recovery_inventory(base)?;
    after_inventory(base)?;
    let after = recovery_storage_fingerprint(base)?;
    let stable = before == after;
    let mut scan = json!({"schema":"ailig.mutation-recovery-scan/0.1","status":if stable{"stable"}else{"changed"},"before_sha256":before,"after_sha256":after,"inventory":if stable{inventory}else{Value::Null},"attempts":1,"read_only":true});
    scan["scan_sha256"] = Value::String(canonical_hash(&scan)?);
    validate("mutation-recovery-scan", &scan)?;
    Ok(scan)
}
pub fn scan_mutation_recovery(root: impl AsRef<Path>) -> Result<Value, String> {
    scan_with_barrier(root.as_ref(), |_| Ok(()))
}
fn retry_with_barrier<F>(
    base: &Path,
    max_attempts: u64,
    mut after_inventory: F,
) -> Result<Value, String>
where
    F: FnMut(u64, &Path) -> Result<(), String>,
{
    if !(1..=3).contains(&max_attempts) {
        return Err("max_attempts must be between 1 and 3".into());
    }
    let mut attempts = vec![];
    for number in 1..=max_attempts {
        let scan = scan_with_barrier(base, |path| after_inventory(number, path))?;
        let stable = scan["status"] == "stable";
        attempts.push(scan);
        if stable {
            break;
        }
    }
    let stable = attempts
        .last()
        .is_some_and(|scan| scan["status"] == "stable");
    let inventory = if stable {
        attempts.last().unwrap()["inventory"].clone()
    } else {
        Value::Null
    };
    let mut session = json!({"schema":"ailig.mutation-recovery-scan-session/0.1","result":if stable{"stable"}else{"exhausted"},"attempts":attempts,"max_attempts":max_attempts,"inventory":inventory,"read_only":true});
    session["session_sha256"] = Value::String(canonical_hash(&session)?);
    validate("mutation-recovery-scan-session", &session)?;
    Ok(session)
}
pub fn scan_mutation_recovery_with_retry(
    root: impl AsRef<Path>,
    max_attempts: u64,
) -> Result<Value, String> {
    retry_with_barrier(root.as_ref(), max_attempts, |_, _| Ok(()))
}
pub fn persist_mutation_recovery_scan_session(
    root: impl AsRef<Path>,
    max_attempts: u64,
) -> Result<Value, String> {
    let session = scan_mutation_recovery_with_retry(&root, max_attempts)?;
    MutationRecoveryScanJournal::new(root)?.record(&session)?;
    crate::mutation_recovery_scan_journal::bind_mutation_recovery_scan_session(&session)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};
    fn root(name: &str) -> PathBuf {
        std::env::temp_dir().join(format!(
            "ailig-{name}-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ))
    }
    #[test]
    fn changed_then_stable_is_preserved_without_timing() {
        let root = root("scan-retry-stable");
        let session = retry_with_barrier(&root, 3, |number, base| {
            if number == 1 {
                fs::create_dir_all(base.join("mutation-states/first-change"))
                    .map_err(|e| e.to_string())?
            }
            Ok(())
        })
        .unwrap();
        assert_eq!(session["result"], "stable");
        assert_eq!(
            session["attempts"]
                .as_array()
                .unwrap()
                .iter()
                .map(|item| item["status"].as_str().unwrap())
                .collect::<Vec<_>>(),
            vec!["changed", "stable"]
        );
        fs::remove_dir_all(root).unwrap()
    }
    #[test]
    fn repeated_changes_exhaust_exactly_at_limit() {
        let root = root("scan-retry-exhausted");
        let session = retry_with_barrier(&root, 3, |number, base| {
            fs::create_dir_all(
                base.join("mutation-states")
                    .join(format!("change-{number}")),
            )
            .map_err(|e| e.to_string())
        })
        .unwrap();
        assert_eq!(session["result"], "exhausted");
        assert_eq!(session["attempts"].as_array().unwrap().len(), 3);
        assert!(session["inventory"].is_null());
        fs::remove_dir_all(root).unwrap()
    }
}
