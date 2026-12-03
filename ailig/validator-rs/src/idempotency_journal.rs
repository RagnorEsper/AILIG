//! Exclusive durable reservations for canonical idempotency keys.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};
pub struct IdempotencyJournal {
    reservations: PathBuf,
    results: PathBuf,
}
impl IdempotencyJournal {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let reservations = root.as_ref().join("idempotency-reservations");
        let results = root.as_ref().join("idempotency-results");
        fs::create_dir_all(&reservations).map_err(|e| e.to_string())?;
        fs::create_dir_all(&results).map_err(|e| e.to_string())?;
        Ok(Self {
            reservations,
            results,
        })
    }
    pub fn reserve(&self, key: &Value, now: u64) -> Result<(Value, bool), String> {
        validate("idempotency-key", key)?;
        let mut receipt = json!({"schema":"ailig.idempotency-reservation/0.1","key":key,"reserved_at":now,"state":"reserved"});
        receipt["reservation_sha256"] = Value::String(canonical_hash(&receipt)?);
        validate("idempotency-reservation", &receipt)?;
        let path = self.reservations.join(format!(
            "{}.json",
            key["key_sha256"].as_str().expect("validated hash")
        ));
        match OpenOptions::new().write(true).create_new(true).open(&path) {
            Ok(mut file) => {
                file.write_all(&serde_json::to_vec(&receipt).map_err(|e| e.to_string())?)
                    .map_err(|e| e.to_string())?;
                file.sync_all().map_err(|e| e.to_string())?;
                Ok((receipt, true))
            }
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value = serde_json::from_slice(
                    &fs::read(path).map_err(|_| "existing reservation is unavailable")?,
                )
                .map_err(|_| "existing reservation is unavailable")?;
                if validate("idempotency-reservation", &existing).is_err()
                    || existing["key"] != *key
                {
                    return Err("existing reservation is invalid".into());
                }
                Ok((existing, false))
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn complete_simulated(
        &self,
        reservation: &Value,
        now: u64,
    ) -> Result<(Value, bool), String> {
        validate("idempotency-reservation", reservation)?;
        let durable: Value = serde_json::from_slice(
            &fs::read(self.reservations.join(format!(
                "{}.json",
                reservation["key"]["key_sha256"].as_str().expect("hash")
            )))
            .map_err(|_| "durable reservation is unavailable")?,
        )
        .map_err(|_| "durable reservation is unavailable")?;
        if durable != *reservation {
            return Err("reservation does not match durable receipt".into());
        }
        let mut result = json!({"schema":"ailig.idempotency-result/0.1","reservation_sha256":reservation["reservation_sha256"],"completed_at":now,"status":"simulated","changed":false});
        result["result_sha256"] = Value::String(canonical_hash(&result)?);
        validate("idempotency-result", &result)?;
        let path = self.results.join(format!(
            "{}.json",
            reservation["reservation_sha256"].as_str().expect("hash")
        ));
        match OpenOptions::new().write(true).create_new(true).open(&path) {
            Ok(mut file) => {
                file.write_all(&serde_json::to_vec(&result).map_err(|e| e.to_string())?)
                    .map_err(|e| e.to_string())?;
                file.sync_all().map_err(|e| e.to_string())?;
                Ok((result, true))
            }
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing: Value = serde_json::from_slice(
                    &fs::read(path).map_err(|_| "existing result is invalid")?,
                )
                .map_err(|_| "existing result is invalid")?;
                validate("idempotency-result", &existing)
                    .map_err(|_| "existing result is invalid")?;
                Ok((existing, false))
            }
            Err(e) => Err(e.to_string()),
        }
    }
    pub fn pending(&self) -> Result<Vec<String>, String> {
        let mut paths = fs::read_dir(&self.reservations)
            .map_err(|_| "reservation journal is unavailable")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "reservation journal is unavailable")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.sort();
        let mut pending = Vec::new();
        for path in paths
            .into_iter()
            .filter(|path| path.extension().is_some_and(|ext| ext == "json"))
        {
            let reservation: Value = serde_json::from_slice(
                &fs::read(&path).map_err(|_| "reservation journal is corrupt")?,
            )
            .map_err(|_| "reservation journal is corrupt")?;
            validate("idempotency-reservation", &reservation)
                .map_err(|_| "reservation journal is corrupt")?;
            if path.file_stem().and_then(|name| name.to_str())
                != reservation["key"]["key_sha256"].as_str()
            {
                return Err("reservation journal is corrupt".into());
            }
            let identity = reservation["reservation_sha256"]
                .as_str()
                .expect("validated hash");
            let result_path = self.results.join(format!("{identity}.json"));
            if result_path.exists() {
                let result: Value = serde_json::from_slice(
                    &fs::read(result_path).map_err(|_| "result journal is corrupt")?,
                )
                .map_err(|_| "result journal is corrupt")?;
                validate("idempotency-result", &result).map_err(|_| "result journal is corrupt")?;
                if result["reservation_sha256"] != reservation["reservation_sha256"] {
                    return Err("result journal is corrupt".into());
                }
            } else {
                pending.push(identity.to_owned())
            }
        }
        Ok(pending)
    }
}
