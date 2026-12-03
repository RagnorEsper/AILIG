//! Durable idempotent journal for non-applying commit intents and outcomes.
use crate::{canonical_hash, resolve_commit_intent, validate};
use serde_json::Value;
use std::{
    collections::BTreeMap,
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};
pub struct MutationCommitJournal {
    intents: PathBuf,
    outcomes: PathBuf,
    actions: PathBuf,
}
impl MutationCommitJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let intents = root.as_ref().join("mutation-commit-intents");
        let outcomes = root.as_ref().join("mutation-commit-outcomes");
        let actions = root.as_ref().join("mutation-pending-actions");
        fs::create_dir_all(&intents).map_err(|e| e.to_string())?;
        fs::create_dir_all(&outcomes).map_err(|e| e.to_string())?;
        fs::create_dir_all(&actions).map_err(|e| e.to_string())?;
        Ok(Self {
            intents,
            outcomes,
            actions,
        })
    }
    fn persist_once(path: &Path, value: &Value, kind: &str) -> Result<bool, String> {
        match OpenOptions::new().write(true).create_new(true).open(path) {
            Ok(mut file) => {
                file.write_all(&serde_json::to_vec(value).map_err(|e| e.to_string())?)
                    .map_err(|e| e.to_string())?;
                file.sync_all().map_err(|e| e.to_string())?;
                Ok(true)
            }
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value = serde_json::from_slice(
                    &fs::read(path).map_err(|_| format!("existing {kind} is unavailable"))?,
                )
                .map_err(|_| format!("existing {kind} is unavailable"))?;
                if existing != *value {
                    return Err(format!("conflicting {kind} already exists"));
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn record_intent(&self, intent: &Value) -> Result<bool, String> {
        validate("mutation-commit-intent", intent)?;
        Self::persist_once(
            &self.intents.join(format!(
                "{}.json",
                intent["intent_sha256"].as_str().expect("hash")
            )),
            intent,
            "commit intent",
        )
    }
    pub fn record_outcome(&self, intent: &Value, outcome: &Value) -> Result<bool, String> {
        validate("mutation-commit-intent", intent)?;
        validate("mutation-commit-outcome", outcome)?;
        let id = intent["intent_sha256"].as_str().expect("hash");
        let durable: Value = serde_json::from_slice(
            &fs::read(self.intents.join(format!("{id}.json")))
                .map_err(|_| "durable commit intent is unavailable")?,
        )
        .map_err(|_| "durable commit intent is unavailable")?;
        if durable != *intent || outcome["intent_sha256"] != id {
            return Err("commit outcome does not match durable intent".into());
        }
        Self::persist_once(
            &self.outcomes.join(format!("{id}.json")),
            outcome,
            "commit outcome",
        )
    }
    pub fn record_simulated_abort(&self, intent: &Value, action: &Value) -> Result<bool, String> {
        validate("mutation-commit-intent", intent)?;
        validate("mutation-pending-action", action)?;
        if action["intent_sha256"] != intent["intent_sha256"]
            || action["requested_action"] != "abort-simulated"
            || action["intent_status"] != "expired"
            || action["allowed"] != true
            || action["apply"] != false
        {
            return Err("pending action does not authorize simulated abort".into());
        }
        let id = intent["intent_sha256"].as_str().expect("hash");
        let durable: Value = serde_json::from_slice(
            &fs::read(self.intents.join(format!("{id}.json")))
                .map_err(|_| "durable commit intent is unavailable")?,
        )
        .map_err(|_| "durable commit intent is unavailable")?;
        if durable != *intent {
            return Err("commit intent does not match durable record".into());
        }
        Self::persist_once(
            &self.actions.join(format!("{id}.json")),
            action,
            "pending action",
        )?;
        let outcome = resolve_commit_intent(
            intent,
            intent["expected_generation"].as_str(),
            action["observed_at"].as_u64().expect("time"),
        )?;
        self.record_outcome(intent, &outcome)
    }
    pub fn recover(&self) -> Result<Value, String> {
        let mut intents = BTreeMap::new();
        for entry in fs::read_dir(&self.intents).map_err(|_| "commit journal is unavailable")? {
            let path = entry.map_err(|_| "commit journal is unavailable")?.path();
            if path.extension().is_none_or(|e| e != "json") {
                continue;
            }
            let item: Value =
                serde_json::from_slice(&fs::read(&path).map_err(|_| "commit journal is corrupt")?)
                    .map_err(|_| "commit journal is corrupt")?;
            validate("mutation-commit-intent", &item).map_err(|_| "commit journal is corrupt")?;
            let id = item["intent_sha256"].as_str().expect("hash");
            if path.file_stem().and_then(|s| s.to_str()) != Some(id) {
                return Err("commit journal is corrupt".into());
            }
            intents.insert(id.to_owned(), item);
        }
        let mut resolved = 0;
        for entry in fs::read_dir(&self.actions).map_err(|_| "commit journal is unavailable")? {
            let path = entry.map_err(|_| "commit journal is unavailable")?.path();
            if path.extension().is_none_or(|e| e != "json") {
                continue;
            }
            let item: Value =
                serde_json::from_slice(&fs::read(&path).map_err(|_| "commit journal is corrupt")?)
                    .map_err(|_| "commit journal is corrupt")?;
            validate("mutation-pending-action", &item).map_err(|_| "commit journal is corrupt")?;
            let id = item["intent_sha256"].as_str().expect("hash");
            if path.file_stem().and_then(|s| s.to_str()) != Some(id)
                || !intents.contains_key(id)
                || item["requested_action"] != "abort-simulated"
                || item["allowed"] != true
            {
                return Err("commit journal contains invalid pending action".into());
            }
        }
        for entry in fs::read_dir(&self.outcomes).map_err(|_| "commit journal is unavailable")? {
            let path = entry.map_err(|_| "commit journal is unavailable")?.path();
            if path.extension().is_none_or(|e| e != "json") {
                continue;
            }
            let item: Value =
                serde_json::from_slice(&fs::read(&path).map_err(|_| "commit journal is corrupt")?)
                    .map_err(|_| "commit journal is corrupt")?;
            validate("mutation-commit-outcome", &item).map_err(|_| "commit journal is corrupt")?;
            let id = item["intent_sha256"].as_str().expect("hash");
            if path.file_stem().and_then(|s| s.to_str()) != Some(id) || !intents.contains_key(id) {
                return Err("commit journal contains orphan outcome".into());
            }
            resolved += 1;
        }
        Ok(
            serde_json::json!({"intents":intents.len(),"resolved":resolved,"pending":intents.len()-resolved}),
        )
    }
    pub fn resolved_for_plan(&self, plan_sha256: &str) -> Result<(Value, Value), String> {
        self.recover()?;
        let mut matching = vec![];
        for entry in fs::read_dir(&self.intents).map_err(|_| "commit journal is unavailable")? {
            let path = entry.map_err(|_| "commit journal is unavailable")?.path();
            if path.extension().is_none_or(|e| e != "json") {
                continue;
            }
            let intent: Value =
                serde_json::from_slice(&fs::read(path).map_err(|_| "commit journal is corrupt")?)
                    .map_err(|_| "commit journal is corrupt")?;
            if intent["plan_sha256"] == plan_sha256 {
                matching.push(intent);
            }
        }
        if matching.len() != 1 {
            return Err("mutation transcript requires one durable intent for its plan".into());
        }
        let intent = matching.remove(0);
        let id = intent["intent_sha256"].as_str().expect("hash");
        let outcome: Value = serde_json::from_slice(
            &fs::read(self.outcomes.join(format!("{id}.json")))
                .map_err(|_| "mutation transcript durable commit artifacts unavailable")?,
        )
        .map_err(|_| "mutation transcript durable commit artifacts unavailable")?;
        Ok((intent, outcome))
    }
    pub fn inspect_pending(&self, observed_at: u64, status_filter: &str) -> Result<Value, String> {
        if !matches!(status_filter, "all" | "pending" | "expired") {
            return Err("invalid pending inventory filter".into());
        }
        self.recover()?;
        let mut entries = vec![];
        let mut paths = fs::read_dir(&self.intents)
            .map_err(|_| "commit journal is unavailable")?
            .map(|e| {
                e.map(|x| x.path())
                    .map_err(|_| "commit journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.sort();
        for path in paths {
            if path.extension().is_none_or(|e| e != "json") {
                continue;
            }
            let intent: Value =
                serde_json::from_slice(&fs::read(path).map_err(|_| "commit journal is corrupt")?)
                    .map_err(|_| "commit journal is corrupt")?;
            let id = intent["intent_sha256"].as_str().expect("hash");
            if self.outcomes.join(format!("{id}.json")).exists() {
                continue;
            }
            let action_path = self.actions.join(format!("{id}.json"));
            let action_sha256 = if action_path.exists() {
                let action: Value = serde_json::from_slice(
                    &fs::read(action_path).map_err(|_| "commit journal is corrupt")?,
                )
                .map_err(|_| "commit journal is corrupt")?;
                action["action_sha256"].clone()
            } else {
                Value::Null
            };
            let status = if observed_at > intent["expires_at"].as_u64().expect("time") {
                "expired"
            } else {
                "pending"
            };
            if status_filter != "all" && status != status_filter {
                continue;
            }
            entries.push(serde_json::json!({"intent_sha256":id,"status":status,"expires_at":intent["expires_at"],"action_sha256":action_sha256}));
        }
        let mut inventory = serde_json::json!({"schema":"ailig.mutation-pending-inventory/0.1","observed_at":observed_at,"filter":status_filter,"entries":entries,"read_only":true});
        inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
        validate("mutation-pending-inventory", &inventory)?;
        Ok(inventory)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::plan_pending_action;
    use std::time::{SystemTime, UNIX_EPOCH};
    #[test]
    fn replay_and_recovery_are_stable() {
        let root = std::env::temp_dir().join(format!(
            "ailig-commit-journal-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let intent: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/prepared.mutation-commit-intent.json"
        ))
        .unwrap();
        let outcome: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/simulated.mutation-commit-outcome.json"
        ))
        .unwrap();
        let journal = MutationCommitJournal::new(&root).unwrap();
        assert!(journal.record_intent(&intent).unwrap());
        assert!(!journal.record_intent(&intent).unwrap());
        assert!(journal.record_outcome(&intent, &outcome).unwrap());
        assert!(!journal.record_outcome(&intent, &outcome).unwrap());
        assert_eq!(
            journal.recover().unwrap(),
            serde_json::json!({"intents":1,"resolved":1,"pending":0})
        );
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn interruption_boundaries_never_complete_pending_intents() {
        let root = std::env::temp_dir().join(format!(
            "ailig-commit-boundaries-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let intent: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/prepared.mutation-commit-intent.json"
        ))
        .unwrap();
        let journal = MutationCommitJournal::new(&root).unwrap();
        assert_eq!(
            journal.recover().unwrap(),
            serde_json::json!({"intents":0,"resolved":0,"pending":0})
        );
        journal.record_intent(&intent).unwrap();
        assert_eq!(
            journal.recover().unwrap(),
            serde_json::json!({"intents":1,"resolved":0,"pending":1})
        );
        assert_eq!(
            fs::read_dir(root.join("mutation-commit-outcomes"))
                .unwrap()
                .count(),
            0
        );
        fs::write(
            root.join("mutation-commit-outcomes").join(format!(
                "{}.json",
                intent["intent_sha256"].as_str().unwrap()
            )),
            b"{",
        )
        .unwrap();
        assert!(journal.recover().unwrap_err().contains("corrupt"));
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn simulated_abort_requires_explicit_expired_action() {
        let root = std::env::temp_dir().join(format!(
            "ailig-commit-abort-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let intent: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/prepared.mutation-commit-intent.json"
        ))
        .unwrap();
        let journal = MutationCommitJournal::new(&root).unwrap();
        journal.record_intent(&intent).unwrap();
        let early = plan_pending_action(&intent, "abort-simulated", 216).unwrap();
        assert!(journal.record_simulated_abort(&intent, &early).is_err());
        let expired = plan_pending_action(&intent, "abort-simulated", 217).unwrap();
        assert!(journal.record_simulated_abort(&intent, &expired).unwrap());
        assert_eq!(
            journal.recover().unwrap(),
            serde_json::json!({"intents":1,"resolved":1,"pending":0})
        );
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn action_without_outcome_remains_visible_and_pending() {
        let root = std::env::temp_dir().join(format!(
            "ailig-action-boundary-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let intent: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/prepared.mutation-commit-intent.json"
        ))
        .unwrap();
        let journal = MutationCommitJournal::new(&root).unwrap();
        journal.record_intent(&intent).unwrap();
        let action = plan_pending_action(&intent, "abort-simulated", 217).unwrap();
        let id = intent["intent_sha256"].as_str().unwrap();
        MutationCommitJournal::persist_once(
            &journal.actions.join(format!("{id}.json")),
            &action,
            "pending action",
        )
        .unwrap();
        let inventory = journal.inspect_pending(218, "all").unwrap();
        assert_eq!(
            inventory["entries"][0]["action_sha256"],
            action["action_sha256"]
        );
        assert_eq!(
            journal.recover().unwrap(),
            serde_json::json!({"intents":1,"resolved":0,"pending":1})
        );
        assert_eq!(fs::read_dir(&journal.outcomes).unwrap().count(), 0);
        fs::remove_dir_all(root).unwrap();
    }
}
