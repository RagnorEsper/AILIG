//! Ordered append-only persistence for task running artifacts.
use crate::validate;
use serde_json::{Value, json};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};
static TEMP: AtomicU64 = AtomicU64::new(0);
pub struct TaskRunningJournals {
    requests: PathBuf,
    identities: PathBuf,
    evidence: PathBuf,
    attestations: PathBuf,
    evaluations: PathBuf,
    receipts: PathBuf,
    outcomes: PathBuf,
}
impl TaskRunningJournals {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, String> {
        let root = root.as_ref();
        let value = Self {
            requests: root.join("task-start-requests"),
            identities: root.join("task-process-identities"),
            evidence: root.join("task-backend-start-evidence"),
            attestations: root.join("task-backend-start-attestations"),
            evaluations: root.join("task-backend-trust-evaluations"),
            receipts: root.join("task-running-receipts"),
            outcomes: root.join("task-process-outcomes"),
        };
        for path in [
            &value.requests,
            &value.identities,
            &value.evidence,
            &value.attestations,
            &value.evaluations,
            &value.receipts,
            &value.outcomes,
        ] {
            fs::create_dir_all(path).map_err(|e| e.to_string())?
        }
        Ok(value)
    }
    fn load(path: &Path, kind: &str, message: &str) -> Result<Value, String> {
        let value: Value =
            serde_json::from_slice(&fs::read(path).map_err(|_| message)?).map_err(|_| message)?;
        validate(kind, &value).map_err(|_| message)?;
        Ok(value)
    }
    fn record(path: &Path, value: &Value, kind: &str, conflict: &str) -> Result<bool, String> {
        validate(kind, value)?;
        let temporary = path.parent().unwrap().join(format!(
            ".pending-{}-{}.tmp",
            std::process::id(),
            TEMP.fetch_add(1, Ordering::Relaxed)
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)
            .map_err(|e| e.to_string())?;
        file.write_all(&serde_json::to_vec(value).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
        file.sync_all().map_err(|e| e.to_string())?;
        drop(file);
        let publication = fs::hard_link(&temporary, path);
        let _ = fs::remove_file(&temporary);
        match publication {
            Ok(()) => Ok(true),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                if Self::load(path, kind, conflict)? != *value {
                    return Err(conflict.into());
                }
                Ok(false)
            }
            Err(error) => Err(error.to_string()),
        }
    }
    pub fn record_request(&self, value: &Value) -> Result<bool, String> {
        Self::record(
            &self.requests.join(format!(
                "{}.json",
                value["request_sha256"].as_str().unwrap()
            )),
            value,
            "task-start-request",
            "conflicting task start request",
        )
    }
    pub fn record_identity(&self, request_sha256: &str, value: &Value) -> Result<bool, String> {
        validate("task-process-identity", value)?;
        let request = Self::load(
            &self.requests.join(format!("{request_sha256}.json")),
            "task-start-request",
            "task start request is unavailable",
        )?;
        Self::record(
            &self.identities.join(format!(
                "{}.json",
                request["request_sha256"].as_str().unwrap()
            )),
            value,
            "task-process-identity",
            "conflicting task process identity",
        )
    }
    pub fn record_evidence(&self, value: &Value) -> Result<bool, String> {
        validate("task-backend-start-evidence", value)?;
        let id = value["request_sha256"].as_str().unwrap();
        let request = Self::load(
            &self.requests.join(format!("{id}.json")),
            "task-start-request",
            "task start request is unavailable",
        )?;
        if request["claim_sha256"] != value["claim_sha256"]
            || request["executor_id"] != value["executor_id"]
        {
            return Err("backend evidence does not match durable request".into());
        }
        let identity_path = self.identities.join(format!("{id}.json"));
        if identity_path.exists() {
            let identity = Self::load(
                &identity_path,
                "task-process-identity",
                "task process identity is corrupt",
            )?;
            if identity["identity_sha256"] != value["process_identity_sha256"] {
                return Err("backend evidence does not match durable process identity".into());
            }
        }
        Self::record(
            &self.evidence.join(format!("{id}.json")),
            value,
            "task-backend-start-evidence",
            "conflicting backend start evidence",
        )
    }
    pub fn record_receipt(&self, value: &Value) -> Result<bool, String> {
        validate("task-running-receipt", value)?;
        let id = value["request_sha256"].as_str().unwrap();
        let request = Self::load(
            &self.requests.join(format!("{id}.json")),
            "task-start-request",
            "task start request is unavailable",
        )?;
        let evidence = Self::load(
            &self.evidence.join(format!("{id}.json")),
            "task-backend-start-evidence",
            "backend start evidence is unavailable",
        )?;
        if value["claim_sha256"] != request["claim_sha256"]
            || value["evidence_sha256"] != evidence["evidence_sha256"]
            || value["executor_id"] != request["executor_id"]
        {
            return Err("running receipt does not match durable inputs".into());
        }
        if value["schema"] == "ailig.task-running-receipt/0.2" {
            let attestation = Self::load(
                &self.attestations.join(format!("{id}.json")),
                "task-backend-start-attestation",
                "backend start attestation is unavailable",
            )?;
            let evaluation = Self::load(
                &self.evaluations.join(format!("{id}.json")),
                "task-backend-trust-evaluation",
                "backend trust evaluation is unavailable",
            )?;
            if value["attestation_sha256"] != attestation["attestation_sha256"]
                || value["trust_evaluation_sha256"] != evaluation["evaluation_sha256"]
                || evaluation["status"] != "trusted"
            {
                return Err("trusted running receipt does not match durable trust chain".into());
            }
        }
        Self::record(
            &self.receipts.join(format!("{id}.json")),
            value,
            "task-running-receipt",
            "conflicting task running receipt",
        )
    }
    pub fn record_attestation(&self, value: &Value) -> Result<bool, String> {
        validate("task-backend-start-attestation", value)?;
        let evidence = &value["evidence"];
        let id = evidence["request_sha256"].as_str().unwrap();
        let durable = Self::load(
            &self.evidence.join(format!("{id}.json")),
            "task-backend-start-evidence",
            "backend start evidence is unavailable",
        )?;
        if durable != *evidence {
            return Err("backend attestation does not match durable evidence".into());
        }
        Self::record(
            &self.attestations.join(format!("{id}.json")),
            value,
            "task-backend-start-attestation",
            "conflicting backend start attestation",
        )
    }
    pub fn record_evaluation(&self, value: &Value) -> Result<bool, String> {
        validate("task-backend-trust-evaluation", value)?;
        let mut found = None;
        for entry in fs::read_dir(&self.attestations).map_err(|e| e.to_string())? {
            let path = entry.map_err(|e| e.to_string())?.path();
            if path
                .extension()
                .is_some_and(|extension| extension == "json")
            {
                let candidate = Self::load(
                    &path,
                    "task-backend-start-attestation",
                    "task running journal is corrupt",
                )?;
                if candidate["attestation_sha256"] == value["attestation_sha256"] {
                    found = Some(candidate);
                    break;
                }
            }
        }
        let attestation = found.ok_or("backend start attestation is unavailable")?;
        let evidence = &attestation["evidence"];
        if value["public_key"] != attestation["public_key"]
            || value["executor_id"] != evidence["executor_id"]
        {
            return Err("backend trust evaluation does not match durable attestation".into());
        }
        let id = evidence["request_sha256"].as_str().unwrap();
        Self::record(
            &self.evaluations.join(format!("{id}.json")),
            value,
            "task-backend-trust-evaluation",
            "conflicting backend trust evaluation",
        )
    }
    pub fn record_outcome(&self, value: &Value) -> Result<bool, String> {
        validate("task-process-outcome", value)?;
        let mut found = None;
        for entry in fs::read_dir(&self.receipts).map_err(|e| e.to_string())? {
            let path = entry.map_err(|e| e.to_string())?.path();
            if path
                .extension()
                .is_some_and(|extension| extension == "json")
            {
                let candidate = Self::load(
                    &path,
                    "task-running-receipt",
                    "task running journal is corrupt",
                )?;
                if candidate["receipt_sha256"] == value["running_receipt_sha256"] {
                    found = Some((path, candidate));
                    break;
                }
            }
        }
        let (path, receipt) = found.ok_or("trusted running receipt is unavailable")?;
        if receipt["schema"] != "ailig.task-running-receipt/0.2"
            || value["executor_id"] != receipt["executor_id"]
            || value["process_identity_sha256"] != receipt["process_identity_sha256"]
            || value["control_channel_sha256"] != receipt["control_channel_sha256"]
        {
            return Err("process outcome does not match durable running receipt".into());
        }
        Self::record(
            &self.outcomes.join(path.file_name().unwrap()),
            value,
            "task-process-outcome",
            "conflicting task process outcome",
        )
    }
    pub fn recover(&self) -> Result<Vec<Value>, String> {
        let mut paths = fs::read_dir(&self.requests)
            .map_err(|_| "task running journal is corrupt")?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|_| "task running journal is corrupt")
            })
            .collect::<Result<Vec<_>, _>>()?;
        paths.retain(|path| path.extension().is_some_and(|value| value == "json"));
        paths.sort();
        let mut result = vec![];
        for path in paths {
            let request = Self::load(
                &path,
                "task-start-request",
                "task running journal is corrupt",
            )?;
            let id = request["request_sha256"].as_str().unwrap();
            if path.file_stem().and_then(|value| value.to_str()) != Some(id) {
                return Err("task running journal is corrupt".into());
            }
            let evidence_path = self.evidence.join(format!("{id}.json"));
            let identity_path = self.identities.join(format!("{id}.json"));
            let attestation_path = self.attestations.join(format!("{id}.json"));
            let evaluation_path = self.evaluations.join(format!("{id}.json"));
            let receipt_path = self.receipts.join(format!("{id}.json"));
            let outcome_path = self.outcomes.join(format!("{id}.json"));
            let evidence = if evidence_path.exists() {
                Some(Self::load(
                    &evidence_path,
                    "task-backend-start-evidence",
                    "task running journal is corrupt",
                )?)
            } else {
                None
            };
            let identity = if identity_path.exists() {
                Some(Self::load(
                    &identity_path,
                    "task-process-identity",
                    "task running journal is corrupt",
                )?)
            } else {
                None
            };
            let attestation = if attestation_path.exists() {
                Some(Self::load(
                    &attestation_path,
                    "task-backend-start-attestation",
                    "task running journal is corrupt",
                )?)
            } else {
                None
            };
            let evaluation = if evaluation_path.exists() {
                Some(Self::load(
                    &evaluation_path,
                    "task-backend-trust-evaluation",
                    "task running journal is corrupt",
                )?)
            } else {
                None
            };
            let receipt = if receipt_path.exists() {
                Some(Self::load(
                    &receipt_path,
                    "task-running-receipt",
                    "task running journal is corrupt",
                )?)
            } else {
                None
            };
            let outcome = if outcome_path.exists() {
                Some(Self::load(
                    &outcome_path,
                    "task-process-outcome",
                    "task running journal is corrupt",
                )?)
            } else {
                None
            };
            if receipt.is_some() && evidence.is_none() {
                return Err("task running journal is corrupt".into());
            }
            if identity.as_ref().is_some_and(|stable| {
                evidence.as_ref().is_some_and(|observed| {
                    stable["identity_sha256"] != observed["process_identity_sha256"]
                })
            }) {
                return Err("task running journal is corrupt".into());
            }
            if attestation.as_ref().is_some_and(|item| {
                evidence
                    .as_ref()
                    .is_none_or(|durable| item["evidence"] != *durable)
            }) || evaluation.as_ref().is_some_and(|item| {
                attestation
                    .as_ref()
                    .is_none_or(|proof| item["attestation_sha256"] != proof["attestation_sha256"])
            }) {
                return Err("task running journal is corrupt".into());
            }
            if receipt
                .as_ref()
                .is_some_and(|item| item["schema"] == "ailig.task-running-receipt/0.2")
                && (attestation.is_none()
                    || evaluation
                        .as_ref()
                        .is_none_or(|item| item["status"] != "trusted")
                    || receipt.as_ref().unwrap()["attestation_sha256"]
                        != attestation.as_ref().unwrap()["attestation_sha256"]
                    || receipt.as_ref().unwrap()["trust_evaluation_sha256"]
                        != evaluation.as_ref().unwrap()["evaluation_sha256"])
            {
                return Err("task running journal is corrupt".into());
            }
            if outcome.as_ref().is_some_and(|item| {
                receipt.as_ref().is_none_or(|running| {
                    item["running_receipt_sha256"] != running["receipt_sha256"]
                })
            }) {
                return Err("task running journal is corrupt".into());
            }
            let status = if let Some(terminal) = &outcome {
                terminal["termination"].as_str().unwrap()
            } else if receipt.is_some() {
                "running"
            } else if evaluation
                .as_ref()
                .is_some_and(|item| item["status"] == "trusted")
            {
                "trusted"
            } else if evaluation.is_some() {
                "evaluated"
            } else if attestation.is_some() {
                "attested"
            } else if evidence.is_some() {
                "observed"
            } else {
                "requested"
            };
            result.push(
                json!({"request":request,"identity":identity,"evidence":evidence,"attestation":attestation,"evaluation":evaluation,"receipt":receipt,"outcome":outcome,"status":status}),
            )
        }
        for directory in [
            &self.evidence,
            &self.identities,
            &self.attestations,
            &self.evaluations,
            &self.receipts,
            &self.outcomes,
        ] {
            for entry in fs::read_dir(directory).map_err(|_| "task running journal is corrupt")? {
                let path = entry.map_err(|_| "task running journal is corrupt")?.path();
                if path.extension().is_some_and(|value| value == "json")
                    && path
                        .file_name()
                        .is_none_or(|name| !self.requests.join(name).exists())
                {
                    return Err("task running journal is corrupt".into());
                }
            }
        }
        Ok(result)
    }
    pub fn incomplete(&self) -> Result<Vec<Value>, String> {
        Ok(self
            .recover()?
            .into_iter()
            .filter(|entry| entry["status"] == "running")
            .collect())
    }
}
