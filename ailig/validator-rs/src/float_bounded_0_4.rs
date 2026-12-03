use crate::{Result, soft_float_0_4 as fp};
use serde_json::{Value, json};
use std::collections::BTreeMap;
pub(crate) fn unary(suffix: &str) -> bool {
    !matches!(
        suffix,
        "add" | "sub" | "mul" | "div" | "eq" | "ne" | "lt" | "le" | "gt" | "ge"
    )
}
fn integer(name: &str) -> bool {
    matches!(
        name,
        "i8" | "i16" | "i32" | "i64" | "i128" | "u8" | "u16" | "u32" | "u64" | "u128"
    )
}
pub(crate) fn types(op: &str) -> Result<(Value, Value)> {
    let (width, suffix) = parts(op).ok_or("unknown floating operation")?;
    let name = format!("f{width}");
    let incoming = suffix.strip_prefix("from-").unwrap_or(&name);
    let outgoing = if let Some(target) = suffix.strip_prefix("to-") {
        target.strip_suffix("-checked").unwrap_or(target)
    } else if suffix.starts_with("from-")
        || matches!(suffix, "add" | "sub" | "mul" | "div" | "neg" | "abs")
    {
        &name
    } else {
        "bool"
    };
    Ok((
        json!({"kind":"primitive","name":incoming}),
        json!({"kind":"primitive","name":outgoing}),
    ))
}
pub(crate) fn constant(op: &str) -> bool {
    matches!(op, "const.f32" | "const.f64")
}
pub(crate) fn parts(op: &str) -> Option<(u32, &str)> {
    let tail = op.strip_prefix("float.soft.")?;
    let (name, suffix) = tail.split_once('.')?;
    let width = match name {
        "f32" => 32,
        "f64" => 64,
        _ => return None,
    };
    (matches!(
        suffix,
        "add"
            | "sub"
            | "mul"
            | "div"
            | "neg"
            | "abs"
            | "eq"
            | "ne"
            | "lt"
            | "le"
            | "gt"
            | "ge"
            | "is-nan"
            | "is-infinite"
            | "is-finite"
            | "is-normal"
            | "is-subnormal"
            | "is-zero"
            | "is-sign-negative"
            | "to-f32"
            | "to-f64"
    ) || suffix.strip_prefix("from-").is_some_and(integer)
        || suffix
            .strip_prefix("to-")
            .and_then(|s| s.strip_suffix("-checked"))
            .is_some_and(integer))
    .then_some((width, suffix))
}
pub(crate) fn validate_value(value: &Value, node: &Value) -> Result<()> {
    let width = match node["name"].as_str() {
        Some("f32") => 32,
        Some("f64") => 64,
        _ => return Err("expected floating type".into()),
    };
    let object = value.as_object().ok_or("expected bits object")?;
    if object.len() != 1 {
        return Err("floating value members differ".into());
    }
    let bits = value["bits"].as_str().ok_or("expected bits")?;
    fp::validate_bits(width, bits)?;
    if fp::normalize_nan(width, bits)? != bits {
        return Err("noncanonical NaN".into());
    }
    Ok(())
}
pub(crate) fn signature(
    op: &str,
    names: &[String],
    inputs: &[&Value],
    out_names: &[String],
    outputs: &[&Value],
) -> Result<()> {
    let (_, suffix) = parts(op).ok_or("unknown floating operation")?;
    let (node, result) = types(op)?;
    let expected = if unary(suffix) {
        vec!["value"]
    } else {
        vec!["left", "right"]
    };
    if names != expected
        || inputs.len() != expected.len()
        || inputs.iter().any(|v| v["type"] != node)
        || out_names != ["value"]
        || outputs.len() != 1
        || outputs[0]["type"] != result
    {
        return Err("floating signature mismatch".into());
    }
    Ok(())
}
pub(crate) fn execute<K: std::borrow::Borrow<str> + Ord>(
    op: &str,
    inputs: &BTreeMap<K, Value>,
) -> Result<Value> {
    let (width, suffix) = parts(op).ok_or("unknown floating operation")?;
    if suffix.starts_with("from-") {
        let value = inputs.get("value").ok_or("missing integer")?;
        let integer = value
            .as_number()
            .ok_or("expected integer")?
            .to_string()
            .parse::<num_bigint::BigInt>()
            .map_err(|_| "invalid integer")?;
        return Ok(json!({"bits":fp::from_integer(width,&integer)?}));
    }
    let bits = |name: &str| {
        inputs
            .get(name)
            .and_then(|v| v["bits"].as_str())
            .ok_or_else(|| "expected bits input".to_owned())
    };
    if let Some(target) = suffix.strip_prefix("to-f") {
        return Ok(
            json!({"bits":fp::convert_width(width,target.parse().map_err(|_|"invalid float width")?,bits("value")?)?}),
        );
    }
    if let Some(target) = suffix
        .strip_prefix("to-")
        .and_then(|s| s.strip_suffix("-checked"))
    {
        let value = fp::to_integer(
            width,
            bits("value")?,
            target.starts_with('i'),
            target[1..].parse().map_err(|_| "invalid integer width")?,
        )?;
        return serde_json::from_str(&value.to_string()).map_err(|e| e.to_string());
    }
    if unary(suffix) && !matches!(suffix, "neg" | "abs") {
        return Ok(Value::Bool(fp::predicate(width, suffix, bits("value")?)?));
    }
    if matches!(suffix, "neg" | "abs") {
        return Ok(json!({"bits":fp::unary(width,suffix,bits("value")?)?}));
    }
    let (left, right) = (bits("left")?, bits("right")?);
    if matches!(suffix, "add" | "sub" | "mul" | "div") {
        Ok(json!({"bits":fp::binary(width,suffix,left,right)?}))
    } else {
        Ok(Value::Bool(fp::compare(width, suffix, left, right)?))
    }
}
