//! Private device simulation. Offsets never identify host memory.
use crate::{Result, canonical_hash};
use serde_json::{Value, json};
use std::collections::BTreeMap;

pub(crate) fn fields(v: &Value, keys: &[&str]) -> Result<()> {
    let o = v.as_object().ok_or("expected object")?;
    if o.len() != keys.len() || !keys.iter().all(|k| o.contains_key(*k)) {
        return Err("unexpected device fields".into());
    }
    Ok(())
}
pub(crate) fn uint(v: &Value, bits: u64) -> Result<u64> {
    v.as_u64()
        .filter(|n| bits == 64 || *n < (1u64 << bits))
        .ok_or_else(|| "invalid unsigned integer".into())
}
pub(crate) fn execute(source: &str) -> Result<Value> {
    let p: Value = serde_json::from_str(source).map_err(|e| e.to_string())?;
    if serde_json::to_string(&p).map_err(|e| e.to_string())? != source {
        return Err("expected canonical JSON".into());
    }
    fields(
        &p,
        &["schema", "profile", "effects", "registers", "operations"],
    )?;
    if p["schema"] != "ailig.device-trace/0.1"
        || !matches!(p["profile"].as_str(), Some("systems" | "freestanding"))
        || p["effects"] != json!(["memory", "memory.unsafe"])
    {
        return Err("invalid device profile or effects".into());
    }
    let regs = p["registers"]
        .as_array()
        .filter(|r| (1..=64).contains(&r.len()))
        .ok_or("invalid registers")?;
    let ops = p["operations"]
        .as_array()
        .filter(|o| (1..=1024).contains(&o.len()))
        .ok_or("invalid operations")?;
    let mut end = 0;
    let mut state = BTreeMap::new();
    for reg in regs {
        fields(reg, &["offset", "width", "kind", "access", "initial"])?;
        let offset = uint(&reg["offset"], 32)?;
        let width = uint(&reg["width"], 8)?;
        if !matches!(width, 8 | 16 | 32 | 64) || offset < end || !offset.is_multiple_of(width / 8) {
            return Err("invalid device layout".into());
        }
        end = offset + width / 8;
        let kind = reg["kind"].as_str().ok_or("invalid kind")?;
        let access = reg["access"].as_str().ok_or("invalid access")?;
        if !matches!(kind, "ram" | "mmio")
            || !matches!(access, "ro" | "wo" | "rw" | "read-clear")
            || (kind == "ram" && access == "read-clear")
        {
            return Err("invalid region policy".into());
        }
        state.insert(offset, (width, kind, access, uint(&reg["initial"], width)?));
    }
    let mut trace = Vec::new();
    for op in ops {
        let (memory, write) = match op["op"].as_str() {
            Some("volatile.read") => ("ram", false),
            Some("volatile.write") => ("ram", true),
            Some("mmio.read") => ("mmio", false),
            Some("mmio.write") => ("mmio", true),
            _ => return Err("unknown device operation".into()),
        };
        if write {
            fields(op, &["op", "offset", "width", "authority", "value"])?;
        } else {
            fields(op, &["op", "offset", "width", "authority"])?;
        }
        let offset = uint(&op["offset"], 32)?;
        let (width, kind, access, current) = state.get_mut(&offset).ok_or("unknown offset")?;
        let authority = if write {
            "memory.volatile-write"
        } else {
            "memory.volatile-read"
        };
        if *kind != memory
            || *width != uint(&op["width"], 8)?
            || op["authority"] != authority
            || (write && !matches!(*access, "rw" | "wo"))
            || (!write && *access == "wo")
        {
            return Err("invalid device access".into());
        }
        if write {
            *current = uint(&op["value"], *width)?;
        }
        trace.push(json!({"op":op["op"],"offset":offset,"width":*width,"value":*current}));
        if *access == "read-clear" {
            *current = 0;
        }
    }
    let values = state.values().map(|entry| entry.3).collect::<Vec<_>>();
    let mut receipt = json!({"schema":"ailig.device-receipt/0.1","program_sha256":canonical_hash(&p)?,"trace":trace,"final":values});
    receipt["receipt_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}
