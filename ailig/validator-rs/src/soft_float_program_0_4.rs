//! Experimental closed numerical program IR, not legacy CIR admission.
use crate::{Result, canonical_hash, soft_float_0_4 as fp};
use serde_json::{Value, json};
use std::collections::BTreeMap;
fn keys(value: &Value, expected: &[&str]) -> Result<()> {
    let object = value.as_object().ok_or("expected object")?;
    if object.len() != expected.len() || expected.iter().any(|k| !object.contains_key(*k)) {
        return Err("program members differ".into());
    }
    Ok(())
}
fn name(value: &Value) -> Result<&str> {
    let s = value.as_str().ok_or("invalid value identity")?;
    if s.is_empty()
        || s.len() > 64
        || !s.as_bytes()[0].is_ascii_alphabetic()
        || !s.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'_')
    {
        return Err("invalid value identity".into());
    }
    Ok(s)
}
pub fn execute(program: &Value) -> Result<Value> {
    keys(
        program,
        &[
            "schema",
            "mode",
            "width",
            "arguments",
            "operations",
            "result",
        ],
    )?;
    if program["schema"] != "ailig.soft-float-program/0.4" || program["mode"] != "reproducible-soft"
    {
        return Err("unsupported numerical mode".into());
    }
    let width = program["width"]
        .as_u64()
        .filter(|n| matches!(n, 32 | 64))
        .ok_or("invalid width")? as u32;
    let arguments = program["arguments"]
        .as_object()
        .ok_or("expected arguments")?;
    let operations = program["operations"]
        .as_array()
        .ok_or("expected operations")?;
    if arguments.len() > 64 || operations.is_empty() || operations.len() > 128 {
        return Err("program limit exceeded".into());
    }
    let mut values = BTreeMap::new();
    for (id, value) in arguments {
        name(&Value::String(id.clone()))?;
        keys(value, &["bits"])?;
        let bits = value["bits"].as_str().ok_or("expected bits")?;
        fp::validate_bits(width, bits)?;
        if fp::normalize_nan(width, bits)? != bits {
            return Err("noncanonical NaN".into());
        }
        values.insert(id.clone(), bits.to_owned());
    }
    let mut trace = Vec::new();
    for operation in operations {
        keys(operation, &["id", "op", "inputs"])?;
        let id = name(&operation["id"])?;
        if values.contains_key(id) {
            return Err("duplicate value identity".into());
        }
        let opcode = operation["op"].as_str().ok_or("invalid opcode")?;
        let suffix = opcode
            .strip_prefix("float.soft.")
            .ok_or("unsupported operation mode")?;
        let arity = match suffix {
            "neg" | "abs" => 1,
            "add" | "sub" | "mul" | "div" => 2,
            _ => return Err("unsupported operation".into()),
        };
        let refs = operation["inputs"].as_array().ok_or("invalid inputs")?;
        if refs.len() != arity {
            return Err("invalid arity".into());
        }
        let resolved = refs
            .iter()
            .map(|r| {
                values
                    .get(name(r)?)
                    .cloned()
                    .ok_or("unknown or forward reference".into())
            })
            .collect::<Result<Vec<String>>>()?;
        let result = if arity == 1 {
            fp::unary(width, suffix, &resolved[0])?
        } else {
            fp::binary(width, suffix, &resolved[0], &resolved[1])?
        };
        trace.push(json!({"id":id,"op":opcode,"value":{"bits":result}}));
        values.insert(id.to_owned(), result);
    }
    let result = values
        .get(name(&program["result"])?)
        .ok_or("unknown result")?;
    let mut receipt = json!({"schema":"ailig.soft-float-receipt/0.4","program_sha256":canonical_hash(program)?,"mode":"reproducible-soft","width":width,"trace":trace,"result":{"bits":result},"operations":operations.len(),"peak_value_bytes":values.len()*(width as usize/8)});
    receipt["receipt_sha256"] = Value::String(canonical_hash(&receipt)?);
    Ok(receipt)
}
