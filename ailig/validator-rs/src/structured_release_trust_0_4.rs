//! Threshold Ed25519 trust policy for structured package releases 0.4.
use crate::content_store::canonical_bytes;
use crate::{Result, canonical_hash, validate_structured_package_release_0_4};
use ed25519_dalek::{Signature, Verifier, VerifyingKey};
use serde_json::{Value, json};
use std::collections::BTreeSet;
fn bytes(value: &Value, size: usize, label: &str) -> Result<Vec<u8>> {
    let Some(text) = value.as_str() else {
        return Err(format!("invalid {label}"));
    };
    if text.len() != size * 2
        || !text
            .bytes()
            .all(|v| v.is_ascii_hexdigit() && !v.is_ascii_uppercase())
    {
        return Err(format!("invalid {label}"));
    }
    (0..text.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&text[i..i + 2], 16).map_err(|_| format!("invalid {label}")))
        .collect()
}
pub fn build_structured_release_trust_policy_0_4(
    policy_id: &str,
    trusted_public_keys: &Value,
    threshold: u64,
) -> Result<Value> {
    if policy_id.is_empty() {
        return Err("invalid policy id".into());
    }
    let Some(keys) = trusted_public_keys.as_array() else {
        return Err("trusted keys must be array".into());
    };
    let mut names = Vec::new();
    for key in keys {
        bytes(key, 32, "trusted public key")?;
        names.push(key.as_str().unwrap().to_owned())
    }
    let sorted = names
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if names != sorted {
        return Err("trusted keys must be unique and sorted".into());
    }
    if threshold < 1 || threshold as usize > keys.len() {
        return Err("invalid trust threshold".into());
    }
    let mut value = json!({"schema":"ailig.structured-release-trust-policy/0.4","policy_id":policy_id,"trusted_public_keys":keys,"threshold":threshold,"read_only":true});
    value["policy_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_structured_release_trust_policy_0_4(value: &Value) -> Result<()> {
    let expected = build_structured_release_trust_policy_0_4(
        value["policy_id"].as_str().unwrap_or(""),
        &value["trusted_public_keys"],
        value["threshold"].as_u64().unwrap_or(0),
    )?;
    if value != &expected {
        return Err("structured release trust policy mismatch".into());
    }
    Ok(())
}
pub fn build_structured_release_attestation_0_4(
    release: &Value,
    signatures: &Value,
) -> Result<Value> {
    validate_structured_package_release_0_4(release)?;
    let Some(signatures) = signatures.as_array() else {
        return Err("invalid release signatures".into());
    };
    let mut keys = Vec::new();
    for item in signatures {
        let Some(object) = item.as_object() else {
            return Err("invalid release signatures".into());
        };
        if object.keys().map(String::as_str).collect::<BTreeSet<_>>()
            != BTreeSet::from(["public_key", "signature"])
        {
            return Err("invalid release signatures".into());
        }
        bytes(&item["public_key"], 32, "public key")?;
        bytes(&item["signature"], 64, "signature")?;
        keys.push(item["public_key"].as_str().unwrap().to_owned())
    }
    let sorted = keys
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if keys != sorted {
        return Err("signatures must be unique and sorted by public key".into());
    }
    let mut value = json!({"schema":"ailig.structured-release-attestation/0.4","release":release,"signatures":signatures,"read_only":true});
    value["attestation_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn evaluate_structured_release_trust_0_4(attestation: &Value, policy: &Value) -> Result<Value> {
    validate_structured_release_trust_policy_0_4(policy)?;
    let expected = build_structured_release_attestation_0_4(
        &attestation["release"],
        &attestation["signatures"],
    )?;
    if attestation != &expected {
        return Err("structured release attestation mismatch".into());
    }
    let message = canonical_bytes(&attestation["release"]).map_err(|e| e.to_string())?;
    let trusted = policy["trusted_public_keys"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect::<BTreeSet<_>>();
    let mut valid = Vec::new();
    for item in attestation["signatures"].as_array().unwrap() {
        let key_text = item["public_key"].as_str().unwrap();
        if !trusted.contains(key_text) {
            continue;
        }
        let key_bytes: [u8; 32] = bytes(&item["public_key"], 32, "public key")?
            .try_into()
            .unwrap();
        let signature = Signature::from_slice(&bytes(&item["signature"], 64, "signature")?)
            .map_err(|_| "invalid signature")?;
        if VerifyingKey::from_bytes(&key_bytes)
            .is_ok_and(|key| key.verify(&message, &signature).is_ok())
        {
            valid.push(key_text)
        }
    }
    let accepted = valid.len() as u64 >= policy["threshold"].as_u64().unwrap();
    let mut value = json!({"schema":"ailig.structured-release-trust-evaluation/0.4","policy_sha256":policy["policy_sha256"],"attestation_sha256":attestation["attestation_sha256"],"release_sha256":attestation["release"]["release_sha256"],"valid_trusted_keys":valid,"required":policy["threshold"],"accepted":accepted,"read_only":true});
    value["evaluation_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn build_trusted_structured_release_registry_0_4(
    attestations: &Value,
    policy: &Value,
) -> Result<Value> {
    validate_structured_release_trust_policy_0_4(policy)?;
    let Some(attestations) = attestations.as_array() else {
        return Err("attestations must be array".into());
    };
    let mut pairs = Vec::new();
    for attestation in attestations {
        let evaluation = evaluate_structured_release_trust_0_4(attestation, policy)?;
        if evaluation["accepted"] != true {
            return Err(format!(
                "untrusted package release: {}",
                evaluation["release_sha256"].as_str().unwrap_or("")
            ));
        }
        pairs.push((
            attestation["release"].clone(),
            evaluation,
            attestation.clone(),
        ));
    }
    pairs.sort_by(|left, right| {
        let version = |value: &Value| {
            value
                .as_str()
                .unwrap()
                .split('.')
                .map(|part| part.parse::<u64>().unwrap())
                .collect::<Vec<_>>()
        };
        left.0["name"]
            .as_str()
            .cmp(&right.0["name"].as_str())
            .then_with(|| version(&left.0["version"]).cmp(&version(&right.0["version"])))
    });
    let identities = pairs
        .iter()
        .map(|pair| {
            (
                pair.0["name"].as_str().unwrap(),
                pair.0["version"].as_str().unwrap(),
            )
        })
        .collect::<Vec<_>>();
    if identities.iter().collect::<BTreeSet<_>>().len() != identities.len() {
        return Err("duplicate trusted package release".into());
    }
    let releases = pairs.iter().map(|pair| pair.0.clone()).collect::<Vec<_>>();
    let mut evaluations = pairs.iter().map(|pair| pair.1.clone()).collect::<Vec<_>>();
    evaluations.sort_by(|left, right| {
        left["release_sha256"]
            .as_str()
            .cmp(&right["release_sha256"].as_str())
    });
    let mut ordered_attestations = pairs.into_iter().map(|pair| pair.2).collect::<Vec<_>>();
    ordered_attestations.sort_by(|left, right| {
        left["release"]["release_sha256"]
            .as_str()
            .cmp(&right["release"]["release_sha256"].as_str())
    });
    let mut value = json!({"schema":"ailig.trusted-structured-release-registry/0.4","policy_sha256":policy["policy_sha256"],"releases":releases,"attestations":ordered_attestations,"evaluations":evaluations,"read_only":true});
    value["registry_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_trusted_structured_release_registry_0_4(
    value: &Value,
    policy: &Value,
) -> Result<()> {
    let expected = build_trusted_structured_release_registry_0_4(&value["attestations"], policy)?;
    if value != &expected {
        return Err("trusted structured release registry mismatch".into());
    }
    Ok(())
}
pub fn structured_release_trust_transition_statement_0_4(
    previous: &Value,
    next: &Value,
    revoked: &Value,
) -> Result<Value> {
    validate_structured_release_trust_policy_0_4(previous)?;
    validate_structured_release_trust_policy_0_4(next)?;
    if previous["policy_id"] != next["policy_id"] {
        return Err("trust policy id cannot change".into());
    }
    let Some(revoked) = revoked.as_array() else {
        return Err("revoked keys must be array".into());
    };
    let mut keys = Vec::new();
    for key in revoked {
        bytes(key, 32, "revoked public key")?;
        keys.push(key.as_str().unwrap())
    }
    if keys
        .iter()
        .copied()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>()
        != keys
    {
        return Err("revoked keys must be unique and sorted".into());
    }
    let old = previous["trusted_public_keys"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect::<BTreeSet<_>>();
    let new = next["trusted_public_keys"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect::<BTreeSet<_>>();
    if !keys.iter().all(|key| old.contains(key)) {
        return Err("cannot revoke unknown key".into());
    }
    if keys.iter().any(|key| new.contains(key)) {
        return Err("revoked key remains trusted".into());
    }
    Ok(
        json!({"schema":"ailig.structured-release-trust-transition-statement/0.4","previous_policy_sha256":previous["policy_sha256"],"next_policy":next,"revoked_public_keys":revoked,"read_only":true}),
    )
}
pub fn build_structured_release_trust_transition_0_4(
    previous: &Value,
    next: &Value,
    revoked: &Value,
    signatures: &Value,
) -> Result<Value> {
    let statement = structured_release_trust_transition_statement_0_4(previous, next, revoked)?;
    let Some(signatures) = signatures.as_array() else {
        return Err("invalid transition signatures".into());
    };
    let mut keys = Vec::new();
    for item in signatures {
        let Some(object) = item.as_object() else {
            return Err("invalid transition signatures".into());
        };
        if object.keys().map(String::as_str).collect::<BTreeSet<_>>()
            != BTreeSet::from(["public_key", "signature"])
        {
            return Err("invalid transition signatures".into());
        }
        bytes(&item["public_key"], 32, "public key")?;
        bytes(&item["signature"], 64, "signature")?;
        keys.push(item["public_key"].as_str().unwrap())
    }
    if keys
        .iter()
        .copied()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>()
        != keys
    {
        return Err("transition signatures must be unique and sorted".into());
    }
    let message = canonical_bytes(&statement).map_err(|e| e.to_string())?;
    let trusted = previous["trusted_public_keys"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect::<BTreeSet<_>>();
    let mut valid = Vec::new();
    for item in signatures {
        let key_text = item["public_key"].as_str().unwrap();
        if !trusted.contains(key_text) {
            continue;
        }
        let key_bytes: [u8; 32] = bytes(&item["public_key"], 32, "public key")?
            .try_into()
            .unwrap();
        let signature = Signature::from_slice(&bytes(&item["signature"], 64, "signature")?)
            .map_err(|_| "invalid signature")?;
        if VerifyingKey::from_bytes(&key_bytes)
            .is_ok_and(|key| key.verify(&message, &signature).is_ok())
        {
            valid.push(key_text)
        }
    }
    if (valid.len() as u64) < previous["threshold"].as_u64().unwrap() {
        return Err("trust transition lacks previous-policy quorum".into());
    }
    let mut value = json!({"schema":"ailig.structured-release-trust-transition/0.4","statement":statement,"signatures":signatures,"valid_previous_keys":valid,"authorized":true,"read_only":true});
    value["transition_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_structured_release_trust_transition_0_4(
    value: &Value,
    previous: &Value,
) -> Result<()> {
    let expected = build_structured_release_trust_transition_0_4(
        previous,
        &value["statement"]["next_policy"],
        &value["statement"]["revoked_public_keys"],
        &value["signatures"],
    )?;
    if value != &expected {
        return Err("structured release trust transition mismatch".into());
    }
    Ok(())
}
