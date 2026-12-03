//! Canonical bounded-value type descriptors for AILIG 0.3.

use serde_json::{Value, json};

use crate::{Result, canonical_hash};

pub fn validate_language_type_descriptor_0_3(value: &Value) -> Result<()> {
    crate::type_system_0_2::validate_language_type_descriptor_0_3(value)
}

pub fn build_language_type_descriptor_0_3(profile: &str, type_node: Value) -> Result<Value> {
    crate::type_system_0_2::validate_type_node(&type_node, profile, "$.type", 0, 3)?;
    let mut unsigned = json!({
        "schema": "ailig.language-type-descriptor/0.3",
        "profile": profile,
        "type": type_node,
        "read_only": true
    });
    let identity = canonical_hash(&unsigned)?;
    unsigned
        .as_object_mut()
        .ok_or("descriptor must be an object")?
        .insert("type_sha256".into(), Value::String(identity));
    validate_language_type_descriptor_0_3(&unsigned)?;
    Ok(unsigned)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bounded_values_are_versioned_and_nested() {
        let descriptor = build_language_type_descriptor_0_3(
            "pure",
            json!({
                "kind": "result",
                "ok": {"kind": "string", "max_utf8_bytes": 64, "normalization": "none"},
                "error": {"kind": "bytes", "max_bytes": 16}
            }),
        )
        .unwrap();
        validate_language_type_descriptor_0_3(&descriptor).unwrap();
        assert!(crate::type_system_0_2::validate_language_type_descriptor(&descriptor).is_err());
    }
}
