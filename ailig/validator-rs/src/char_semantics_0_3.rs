//! Normative Unicode scalar semantics for AILIG char 0.3.

use serde_json::{Value, json};

use crate::Result;

pub const SURROGATE_MIN: u32 = 0xD800;
pub const SURROGATE_MAX: u32 = 0xDFFF;
pub const UNICODE_MAX: u32 = 0x10FFFF;

pub fn is_unicode_scalar_0_3(code_point: u32) -> bool {
    code_point <= UNICODE_MAX && !(SURROGATE_MIN..=SURROGATE_MAX).contains(&code_point)
}

pub fn validate_char_value_0_3(value: &Value, path: &str) -> Result<char> {
    let text = value
        .as_str()
        .ok_or_else(|| format!("{path}: char value must contain exactly one Unicode scalar"))?;
    let mut chars = text.chars();
    let scalar = chars
        .next()
        .ok_or_else(|| format!("{path}: char value must contain exactly one Unicode scalar"))?;
    if chars.next().is_some() {
        return Err(format!(
            "{path}: char value must contain exactly one Unicode scalar"
        ));
    }
    Ok(scalar)
}

pub fn char_to_u32_0_3(value: &Value, path: &str) -> Result<u32> {
    Ok(validate_char_value_0_3(value, path)? as u32)
}

pub fn char_from_u32_0_3(code_point: &Value, path: &str) -> Result<Value> {
    let number = code_point
        .as_u64()
        .and_then(|value| u32::try_from(value).ok())
        .ok_or_else(|| format!("{path}: char.from-u32 requires a u32 value"))?;
    Ok(match char::from_u32(number) {
        Some(value) => json!({"case":"some","value":value.to_string()}),
        None => json!({"case":"none"}),
    })
}

pub fn compare_char_0_3(opcode: &str, left: &Value, right: &Value, path: &str) -> Result<bool> {
    let left = char_to_u32_0_3(left, &format!("{path}.left"))?;
    let right = char_to_u32_0_3(right, &format!("{path}.right"))?;
    match opcode {
        "char.eq" => Ok(left == right),
        "char.lt" => Ok(left < right),
        "char.le" => Ok(left <= right),
        "char.gt" => Ok(left > right),
        "char.ge" => Ok(left >= right),
        _ => Err(format!("{path}: unsupported char comparison {opcode}")),
    }
}

pub fn validate_char_conformance_vectors_0_3(value: &Value) -> Result<()> {
    let object = value
        .as_object()
        .ok_or_else(|| "$: char conformance vectors must be an object".to_string())?;
    let expected = [
        "schema",
        "valid",
        "invalid_code_points",
        "comparisons",
        "vectors_sha256",
    ]
    .into_iter()
    .collect::<std::collections::BTreeSet<_>>();
    let actual = object
        .keys()
        .map(String::as_str)
        .collect::<std::collections::BTreeSet<_>>();
    if actual != expected {
        return Err("$: char conformance vector members differ".into());
    }
    if value["schema"] != "ailig.char-conformance/0.3" {
        return Err("$.schema: unsupported char conformance vectors".into());
    }

    let mut unsigned = value.clone();
    unsigned
        .as_object_mut()
        .expect("already checked object")
        .remove("vectors_sha256");
    let expected_hash = crate::canonical_hash(&unsigned)?;
    if value["vectors_sha256"].as_str() != Some(expected_hash.as_str()) {
        return Err("$.vectors_sha256: char conformance canonical hash mismatch".into());
    }

    for (index, vector) in value["valid"]
        .as_array()
        .ok_or("$.valid: expected array")?
        .iter()
        .enumerate()
    {
        let scalar = char_to_u32_0_3(&vector["value"], &format!("$.valid[{index}].value"))?;
        let expected = vector["code_point"]
            .as_u64()
            .and_then(|item| u32::try_from(item).ok())
            .ok_or_else(|| format!("$.valid[{index}].code_point: expected u32"))?;
        if scalar != expected {
            return Err(format!("$.valid[{index}]: char/code-point pair mismatch"));
        }
    }

    for (index, code_point) in value["invalid_code_points"]
        .as_array()
        .ok_or("$.invalid_code_points: expected array")?
        .iter()
        .enumerate()
    {
        let scalar = code_point
            .as_u64()
            .and_then(|item| u32::try_from(item).ok())
            .ok_or_else(|| format!("$.invalid_code_points[{index}]: expected u32"))?;
        if is_unicode_scalar_0_3(scalar) {
            return Err(format!(
                "$.invalid_code_points[{index}]: expected invalid scalar"
            ));
        }
    }

    for (index, vector) in value["comparisons"]
        .as_array()
        .ok_or("$.comparisons: expected array")?
        .iter()
        .enumerate()
    {
        for suffix in ["eq", "lt", "le", "gt", "ge"] {
            let observed = compare_char_0_3(
                &format!("char.{suffix}"),
                &vector["left"],
                &vector["right"],
                &format!("$.comparisons[{index}]"),
            )?;
            if vector[suffix].as_bool() != Some(observed) {
                return Err(format!(
                    "$.comparisons[{index}].{suffix}: comparison expectation mismatch"
                ));
            }
        }
    }
    Ok(())
}
