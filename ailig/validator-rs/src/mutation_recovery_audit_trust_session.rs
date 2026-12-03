//! Immutable, hash-pinned session for a bounded local audit trust policy.
use crate::{canonical_hash, evaluate_mutation_recovery_audit_trust, validate};
use serde_json::{Value, json};
use std::{
    fs::{self, File},
    io::Read,
    path::Path,
};
const MAX_POLICY_BYTES: u64 = 65536;
pub struct MutationRecoveryAuditTrustSession {
    policy: Value,
}
impl MutationRecoveryAuditTrustSession {
    pub fn load(path: impl AsRef<Path>, expected: &str) -> Result<Self, String> {
        if expected.len() != 64
            || !expected
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return Err("invalid expected audit trust policy identity".into());
        }
        let target = path.as_ref();
        let metadata =
            fs::symlink_metadata(target).map_err(|_| "audit trust policy is unavailable")?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err("audit trust policy must be a regular non-symlink file".into());
        }
        let file = File::open(target).map_err(|_| "audit trust policy is unavailable")?;
        let opened = file
            .metadata()
            .map_err(|_| "audit trust policy is unavailable")?;
        if !opened.is_file() || opened.len() > MAX_POLICY_BYTES {
            return Err("audit trust policy is unavailable or too large".into());
        }
        let mut data = vec![];
        file.take(MAX_POLICY_BYTES + 1)
            .read_to_end(&mut data)
            .map_err(|_| "audit trust policy is unavailable")?;
        if data.len() as u64 > MAX_POLICY_BYTES {
            return Err("audit trust policy is unavailable or too large".into());
        }
        let policy: Value =
            serde_json::from_slice(&data).map_err(|_| "audit trust policy is unavailable")?;
        validate("mutation-recovery-audit-trust-policy", &policy)
            .map_err(|_| "audit trust policy is unavailable")?;
        if policy["policy_sha256"] != expected {
            return Err("audit trust policy identity mismatch".into());
        }
        Ok(Self { policy })
    }
    pub fn policy(&self) -> Value {
        self.policy.clone()
    }
    pub fn receipt(&self) -> Result<Value, String> {
        let mut receipt = json!({"schema":"ailig.mutation-recovery-audit-trust-session-receipt/0.1","policy_sha256":self.policy["policy_sha256"],"max_policy_bytes":MAX_POLICY_BYTES,"regular_file":true,"symlink_allowed":false,"immutable_snapshot":true,"read_only":true});
        receipt["receipt_sha256"] = Value::String(canonical_hash(&receipt)?);
        validate("mutation-recovery-audit-trust-session-receipt", &receipt)?;
        Ok(receipt)
    }
    pub fn evaluate(&self, attestation: &Value) -> Result<Value, String> {
        evaluate_mutation_recovery_audit_trust(&self.policy, attestation)
    }
    pub fn evaluate_bound(&self, attestation: &Value) -> Result<Value, String> {
        let mut binding = json!({"schema":"ailig.mutation-recovery-audit-trust-session-evaluation/0.1","session_receipt":self.receipt()?,"evaluation":self.evaluate(attestation)?,"read_only":true});
        binding["binding_sha256"] = Value::String(canonical_hash(&binding)?);
        validate("mutation-recovery-audit-trust-session-evaluation", &binding)?;
        Ok(binding)
    }
}
