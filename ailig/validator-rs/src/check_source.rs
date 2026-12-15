//! Source-only checks. Never assemble, execute, or try a weaker parser on error.
use crate::{Result, compile_g, compile_g_bounded_0_3, compile_g_structured_0_3};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

/// None preserves the legacy 0.2 report, including its source map.
pub(crate) fn check(source: &str, name: &str) -> std::result::Result<Option<Value>, Value> {
    let lines = source
        .lines()
        .enumerate()
        .map(|(i, s)| (i + 1, s.trim()))
        .filter(|(_, s)| !s.is_empty() && !s.starts_with('#'))
        .collect::<Vec<_>>();
    let header = lines.first().map_or("", |p| p.1);
    let diagnostic = |message: String| json!({"valid":false,"format":header,"message":message});
    let format = match header {
        "ailig 0.1" => {
            compile_g(source, name).map_err(|e| e.as_value())?;
            "module-0.1"
        }
        "ailig 0.2" => return Ok(None),
        "ailig 0.3" | "ailig 0.4" if lines.get(3).is_some_and(|p| p.1.starts_with("epoch ")) => {
            crate::g_epoch_0_4::check(source).map_err(diagnostic)?;
            "epoch"
        }
        "ailig 0.3" if lines.iter().any(|p| p.1.starts_with("block ")) => {
            compile_g_structured_0_3(source).map_err(|e| e.as_value())?;
            "structured-0.3"
        }
        "ailig 0.3" => {
            compile_g_bounded_0_3(source).map_err(|e| e.as_value())?;
            "bounded-0.3"
        }
        "ailig 0.4" => {
            crate::g_profile_0_4::compile(source).map_err(diagnostic)?;
            "profile-0.4"
        }
        "ailig memory 0.4" => {
            crate::g_memory_0_4::compile(source).map_err(diagnostic)?;
            "memory-0.4"
        }
        "ailig atomic 0.1" | "ailig atomic sequence 0.1" => {
            check_atomic(&lines, header == "ailig atomic sequence 0.1").map_err(diagnostic)?;
            "atomic-0.1"
        }
        _ => return Err(diagnostic("unsupported AILIG source header".into())),
    };
    Ok(Some(json!({"valid":true, "format":format, "header":header,
        "source_sha256": format!("{:x}", Sha256::digest(source.as_bytes()))})))
}

fn check_atomic(lines: &[(usize, &str)], sequence: bool) -> Result<()> {
    if !(5..=if sequence { 68 } else { 5 }).contains(&lines.len())
        || lines[1].1 != "profile freestanding"
        || lines[3].1 != "effect synchronization"
    {
        return Err("invalid atomic operation count, profile or effect".into());
    }
    let (args, result) = lines[2]
        .1
        .strip_prefix("signature (")
        .and_then(|s| s.split_once(") -> "))
        .ok_or("invalid atomic signature")?;
    if !args
        .bytes()
        .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b", -".contains(&b))
    {
        return Err("invalid atomic parameters".into());
    }
    const CELL: &str = "atomic-cell-u64-wb";
    let params = if args.is_empty() {
        vec![]
    } else {
        args.split(',').map(str::trim).collect()
    };
    let two = params == [CELL, CELL, "u64"];
    if sequence && ((!two && params != [CELL, "u64"]) || result != "u64") {
        return Err("invalid atomic sequence signature".into());
    }
    let mut previous = false;
    for &(number, line) in &lines[4..] {
        let invalid = || format!("invalid atomic operation on line {number}");
        let mut fields = line.split(' ').collect::<Vec<_>>();
        let valid_value = |v: &str| v == "argument" || (v == "previous" && previous);
        if let ["scalar", opcode, operand] = fields.as_slice() {
            if !sequence
                || !previous
                || !valid_value(operand)
                || !matches!(
                    *opcode,
                    "u64.add.wrapping"
                        | "u64.sub.wrapping"
                        | "u64.mul.wrapping"
                        | "u64.and"
                        | "u64.or"
                        | "u64.xor"
                )
            {
                return Err(invalid());
            }
            continue;
        }
        let failure = fields.last().and_then(|v| v.strip_prefix("failure="));
        if failure.is_some() {
            fields.pop();
        }
        let ["atomic", op, order, operands @ ..] = fields.as_slice() else {
            return Err(invalid());
        };
        let failure = failure
            .or_else(|| (*op == "compare-exchange" && *order == "seq_cst").then_some("seq_cst"));
        if !crate::memory_operations_0_4::atomic_order(&format!("atomic.{op}"), order, failure) {
            return Err(invalid());
        }
        let expected: &[&str] = match *op {
            "fence" => &[],
            "load" => &[CELL],
            "compare-exchange" => &[CELL, "u64", "u64"],
            _ => &[CELL, "u64"],
        };
        let produces = !matches!(*op, "store" | "fence");
        if !sequence {
            if !operands.is_empty()
                || params != expected
                || result != if produces { "u64" } else { "unit" }
            {
                return Err(invalid());
            }
            return Ok(());
        }
        let operands = if two && !expected.is_empty() {
            let Some(("cell0" | "cell1", rest)) = operands.split_last().map(|(v, r)| (*v, r))
            else {
                return Err(invalid());
            };
            rest
        } else {
            operands
        };
        if operands.len() != expected.len().saturating_sub(1)
            || !operands.iter().all(|v| valid_value(v))
        {
            return Err(invalid());
        }
        previous |= produces;
    }
    if !previous {
        return Err("atomic sequence has no u64 result".into());
    }
    Ok(())
}
