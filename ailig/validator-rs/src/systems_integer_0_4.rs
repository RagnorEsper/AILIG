//! Experimental fixed-width integer extension; not part of the shared freeze.
use crate::Result;
use num_bigint::BigInt;
use num_traits::{One, ToPrimitive, Zero};
use serde_json::{Value, json};
use std::collections::BTreeMap;

const KINDS: [&str; 10] = [
    "u8", "u16", "u32", "u64", "u128", "i8", "i16", "i32", "i64", "i128",
];

fn bounds(kind: &str) -> Result<(BigInt, BigInt, usize)> {
    if !KINDS.contains(&kind) {
        return Err("unsupported integer type".into());
    }
    let bits: usize = kind[1..].parse().map_err(|_| "unsupported integer type")?;
    let modulus = BigInt::one() << bits;
    if kind.starts_with('i') {
        let half = &modulus >> 1;
        Ok((-&half, half - 1, bits))
    } else {
        Ok((BigInt::zero(), modulus - 1, bits))
    }
}

fn integer(kind: &str, value: &Value) -> Result<BigInt> {
    let (lo, hi, _) = bounds(kind)?;
    let n = value
        .as_number()
        .ok_or("integer outside type")?
        .to_string()
        .parse::<BigInt>()
        .map_err(|_| "integer outside type")?;
    if n < lo || n > hi {
        return Err("integer outside type".into());
    }
    Ok(n)
}

fn narrow(kind: &str, n: BigInt, mode: &str) -> Result<BigInt> {
    let (lo, hi, bits) = bounds(kind)?;
    match mode {
        "checked" => {
            if n < lo || n > hi {
                Err("integer conversion overflow".into())
            } else {
                Ok(n)
            }
        }
        "saturating" => Ok(n.max(lo).min(hi)),
        "wrapping" => {
            let m = BigInt::one() << bits;
            let v = ((n % &m) + &m) % &m;
            Ok(if kind.starts_with('i') && v > hi {
                v - m
            } else {
                v
            })
        }
        _ => Err("unsupported integer operation".into()),
    }
}

pub fn types(op: &str) -> Option<(Vec<&str>, &str)> {
    let (kind, suffix) = op.split_once('.')?;
    if !KINDS.contains(&kind) {
        return None;
    }
    if let Some(cast) = suffix.strip_prefix("to-") {
        let (target, mode) = cast.split_once('.')?;
        return (KINDS.contains(&target) && ["checked", "wrapping", "saturating"].contains(&mode))
            .then_some((vec![kind], target));
    }
    match suffix {
        "not" => Some((vec![kind], kind)),
        "shl" | "shr" => Some((vec![kind, "u32"], kind)),
        "and" | "or" | "xor" | "rem" | "add.wrapping" | "sub.wrapping" | "mul.wrapping"
        | "add.saturating" | "sub.saturating" | "mul.saturating" => Some((vec![kind, kind], kind)),
        _ => None,
    }
}

pub(crate) fn signature(
    op: &str,
    names: &[String],
    inputs: &[&Value],
    out_names: &[String],
    outputs: &[&Value],
) -> Result<()> {
    let (incoming, outgoing) = types(op).ok_or("unsupported integer operation")?;
    let expected = if incoming.len() == 1 {
        vec!["value"]
    } else {
        vec!["left", "right"]
    };
    if names != expected
        || inputs.len() != incoming.len()
        || out_names != ["value"]
        || outputs.len() != 1
        || outputs[0]["type"] != json!({"kind":"primitive","name":outgoing})
        || inputs
            .iter()
            .zip(incoming)
            .any(|(v, k)| v["type"] != json!({"kind":"primitive","name":k}))
    {
        return Err("systems integer signature mismatch".into());
    }
    Ok(())
}

pub fn evaluate(op: &str, left: &Value, right: &Value) -> Result<Value> {
    let (incoming, outgoing) = types(op).ok_or("unsupported integer operation")?;
    let (kind, suffix) = op.split_once('.').ok_or("unsupported integer operation")?;
    let a = integer(kind, left)?;
    let result = if suffix.starts_with("to-") {
        narrow(outgoing, a, suffix.rsplit('.').next().unwrap())?
    } else if suffix == "not" {
        narrow(kind, !a, "wrapping")?
    } else {
        let b = integer(incoming[1], right)?;
        if matches!(suffix, "shl" | "shr") {
            let shift = b.to_usize().ok_or("shift count outside width")?;
            if shift >= bounds(kind)?.2 {
                return Err("shift count outside width".into());
            }
            narrow(
                kind,
                if suffix == "shl" {
                    a << shift
                } else {
                    a >> shift
                },
                "wrapping",
            )?
        } else {
            let value = match suffix {
                "and" => a & b,
                "or" => a | b,
                "xor" => a ^ b,
                "rem" => {
                    if b.is_zero() {
                        return Err("remainder by zero".into());
                    }
                    a % b
                }
                _ => {
                    let (operator, _) = suffix
                        .split_once('.')
                        .ok_or("unsupported integer operation")?;
                    match operator {
                        "add" => a + b,
                        "sub" => a - b,
                        "mul" => a * b,
                        _ => return Err("unsupported integer operation".into()),
                    }
                }
            };
            narrow(
                kind,
                value,
                if suffix.ends_with("saturating") {
                    "saturating"
                } else {
                    "wrapping"
                },
            )?
        }
    };
    serde_json::from_str(&result.to_string()).map_err(|e| e.to_string())
}

pub(crate) fn execute<K: std::borrow::Borrow<str> + Ord>(
    op: &str,
    inputs: &BTreeMap<K, Value>,
) -> Result<Value> {
    let (incoming, _) = types(op).ok_or("unsupported integer operation")?;
    if incoming.len() == 1 {
        evaluate(
            op,
            inputs.get("value").ok_or("missing value")?,
            &Value::Null,
        )
    } else {
        evaluate(
            op,
            inputs.get("left").ok_or("missing left")?,
            inputs.get("right").ok_or("missing right")?,
        )
    }
}

pub(crate) fn evaluate_cases(cases: &Value) -> Result<Value> {
    let cases = cases.as_array().ok_or("cases must be an array")?;
    if cases.len() > 4096 {
        return Err("case limit exceeded".into());
    }
    let mut results = Vec::new();
    for case in cases {
        let c = case.as_object().ok_or("case must be an object")?;
        if c.len() != 3 || !["op", "left", "right"].iter().all(|k| c.contains_key(*k)) {
            return Err("invalid case members".into());
        }
        let result = evaluate(
            c["op"].as_str().ok_or("op must be a string")?,
            &c["left"],
            &c["right"],
        );
        results.push(match result {
            Ok(value) => json!({"value":value}),
            Err(error) => json!({"error":error}),
        });
    }
    Ok(Value::Array(results))
}
