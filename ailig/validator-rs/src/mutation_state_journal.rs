//! Durable append-only mutation state chains; no mutation is applied here.
use crate::validate;
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};

pub struct MutationStateJournal {
    states: PathBuf,
}
impl MutationStateJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let states = root.as_ref().join("mutation-states");
        fs::create_dir_all(&states).map_err(|e| e.to_string())?;
        Ok(Self { states })
    }
    fn directory(&self, plan: &str) -> PathBuf {
        self.states.join(plan)
    }
    pub fn load(&self, plan: &str) -> Result<Vec<Value>, String> {
        let directory = self.directory(plan);
        if !directory.exists() {
            return Ok(vec![]);
        }
        let mut paths = fs::read_dir(&directory)
            .map_err(|_| "mutation state journal is unavailable")?
            .map(|e| {
                e.map(|x| x.path())
                    .map_err(|_| "mutation state journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.retain(|p| p.extension().is_some_and(|e| e == "json"));
        paths.sort();
        let mut chain: Vec<Value> = vec![];
        for (index, path) in paths.iter().enumerate() {
            let item: Value = serde_json::from_slice(
                &fs::read(path).map_err(|_| "mutation state journal is corrupt")?,
            )
            .map_err(|_| "mutation state journal is corrupt")?;
            validate("mutation-state", &item).map_err(|_| "mutation state journal is corrupt")?;
            let expected = format!("{index:020}.json");
            if path.file_name().and_then(|n| n.to_str()) != Some(&expected)
                || item["plan_sha256"] != plan
                || item["sequence"] != index as u64
            {
                return Err("mutation state journal is corrupt".into());
            }
            if index == 0 {
                if item["state"] != "planned" {
                    return Err("mutation state journal is corrupt".into());
                }
            } else if item["predecessor_sha256"] != chain[index - 1]["state_sha256"]
                || item["previous_state"] != chain[index - 1]["state"]
            {
                return Err("mutation state journal is corrupt".into());
            }
            chain.push(item)
        }
        Ok(chain)
    }
    pub fn append(&self, item: &Value) -> Result<(), String> {
        validate("mutation-state", item)?;
        let plan = item["plan_sha256"].as_str().expect("hash");
        let chain = self.load(plan)?;
        let expected = chain.len();
        if item["sequence"] != expected as u64 {
            return Err("mutation state sequence mismatch".into());
        }
        if expected == 0 {
            if item["state"] != "planned" {
                return Err("first mutation state must be planned".into());
            }
        } else if item["predecessor_sha256"] != chain[expected - 1]["state_sha256"]
            || item["previous_state"] != chain[expected - 1]["state"]
        {
            return Err("mutation state predecessor mismatch".into());
        }
        let directory = self.directory(plan);
        fs::create_dir_all(&directory).map_err(|e| e.to_string())?;
        let path = directory.join(format!("{expected:020}.json"));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .map_err(|e| {
                if e.kind() == std::io::ErrorKind::AlreadyExists {
                    "mutation state was already appended".into()
                } else {
                    e.to_string()
                }
            })?;
        file.write_all(&serde_json::to_vec(item).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        #[cfg(unix)]
        fs::File::open(directory)
            .and_then(|d| d.sync_all())
            .map_err(|e| e.to_string())?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        IdempotencyJournal, advance_mutation_state, derive_idempotency_key, initial_mutation_state,
        plan_namespace_bind,
    };
    use serde_json::json;
    use std::time::{SystemTime, UNIX_EPOCH};
    #[test]
    fn recovers_and_rejects_gaps() {
        let root = std::env::temp_dir().join(format!(
            "ailig-mutation-journal-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let request = json!({"generation":"5".repeat(64)});
        let key =
            derive_idempotency_key(&"4".repeat(64), "namespace.bind", "games.pokemon", &request)
                .unwrap();
        let (reservation, _) = IdempotencyJournal::new(&root)
            .unwrap()
            .reserve(&key, 100)
            .unwrap();
        let planned =
            initial_mutation_state(&plan_namespace_bind(&reservation, None, &request).unwrap())
                .unwrap();
        let approved = advance_mutation_state(&planned, "approved", Some(&"6".repeat(64))).unwrap();
        let journal = MutationStateJournal::new(&root).unwrap();
        assert!(journal.append(&approved).is_err());
        journal.append(&planned).unwrap();
        journal.append(&approved).unwrap();
        assert_eq!(
            journal
                .load(planned["plan_sha256"].as_str().unwrap())
                .unwrap(),
            vec![planned, approved]
        );
        fs::remove_dir_all(root).unwrap();
    }
}
