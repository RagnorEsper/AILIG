//! Bounded virtual machine. No host mappings, instructions or privileges.
use crate::{
    Result, canonical_hash,
    device_memory_0_4::{fields, uint},
};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy)]
struct Page {
    frame: u64,
    user: bool,
    rights: &'static str,
}

fn descriptor(step: &Value, frame: u64) -> Result<Page> {
    let user = step["user"].as_bool().ok_or("expected user flag")?;
    let rights = match step["rights"].as_str() {
        Some("r") => "r",
        Some("rw") => "rw",
        Some("rx") => "rx",
        _ => return Err("invalid page rights".into()),
    };
    Ok(Page {
        frame,
        user,
        rights,
    })
}

pub(crate) fn execute(source: &str) -> Result<Value> {
    let p: Value = serde_json::from_str(source).map_err(|e| e.to_string())?;
    fields(&p, &["schema", "profile", "effects", "operations"])?;
    let ops = p["operations"].as_array().ok_or("expected operations")?;
    if serde_json::to_string(&p).map_err(|e| e.to_string())? != source
        || p["schema"] != "ailig.mmu-trace/0.1"
        || p["profile"] != "freestanding"
        || p["effects"] != json!(["memory", "memory.unsafe", "synchronization"])
        || !(1..=4096).contains(&ops.len())
    {
        return Err("invalid MMU contract".into());
    }
    let mut pages = BTreeMap::<u64, Page>::new();
    let mut tlb = BTreeMap::new();
    let mut dirty = BTreeSet::new();
    let mut bytes = BTreeMap::new();
    let mut trace = Vec::new();
    let (mut user, mut faults, mut suspended) = (false, 0u64, false);
    for step in ops {
        let op = step["op"].as_str().ok_or("expected operation")?;
        let mut event = step.clone();
        match op {
            "map" | "protect" | "unmap" | "invalidate" if !user => {
                let vpn = uint(&step["page"], 8)?;
                if op == "invalidate" {
                    fields(step, &["op", "page"])?;
                    if !dirty.remove(&vpn) {
                        return Err("no pending change".into());
                    }
                    tlb.remove(&vpn);
                } else {
                    if !dirty.insert(vpn) {
                        return Err("pending invalidation".into());
                    }
                    match op {
                        "map" => {
                            fields(step, &["op", "page", "frame", "user", "rights"])?;
                            let frame = uint(&step["frame"], 4)?;
                            if pages.contains_key(&vpn) || pages.values().any(|v| v.frame == frame)
                            {
                                return Err("page or frame already mapped".into());
                            }
                            pages.insert(vpn, descriptor(step, frame)?);
                        }
                        "protect" => {
                            fields(step, &["op", "page", "user", "rights"])?;
                            let entry = pages.get_mut(&vpn).ok_or("unknown page")?;
                            *entry = descriptor(step, entry.frame)?;
                        }
                        _ => {
                            fields(step, &["op", "page"])?;
                            pages.remove(&vpn).ok_or("unknown page")?;
                        }
                    }
                }
            }
            "enter" if !user && !suspended && dirty.is_empty() => {
                fields(step, &["op"])?;
                user = true;
            }
            "leave" if user => {
                fields(step, &["op"])?;
                user = false;
            }
            "resume" if suspended && dirty.is_empty() => {
                fields(step, &["op", "token"])?;
                if uint(&step["token"], 32)? != faults {
                    return Err("stale trap token".into());
                }
                suspended = false;
                user = true;
            }
            "read" | "write" | "fetch" if dirty.is_empty() => {
                let value = if op == "write" {
                    fields(step, &["op", "address", "value"])?;
                    uint(&step["value"], 8)?
                } else {
                    fields(step, &["op", "address"])?;
                    0
                };
                let address = uint(&step["address"], 20)?;
                let vpn = address >> 12;
                event["hit"] = json!(tlb.contains_key(&vpn));
                let entry = tlb.get(&vpn).or_else(|| pages.get(&vpn)).copied();
                let fault = match entry {
                    None => Some("unmapped"),
                    Some(d) if user && !d.user => Some("privilege"),
                    Some(d) if op == "write" && d.rights != "rw" => Some("read-only"),
                    Some(d) if op == "fetch" && d.rights != "rx" => Some("no-execute"),
                    _ => None,
                };
                if let Some(reason) = fault {
                    if !user {
                        return Err("supervisor fault".into());
                    }
                    faults += 1;
                    event["fault"] = json!(reason);
                    event["token"] = json!(faults);
                    user = false;
                    suspended = true;
                } else {
                    let d = entry.ok_or("missing translation")?;
                    tlb.insert(vpn, d);
                    let offset = d.frame * 4096 + address % 4096;
                    if op == "write" {
                        if value == 0 {
                            bytes.remove(&offset);
                        } else {
                            bytes.insert(offset, value);
                        }
                    }
                    event["value"] = json!(bytes.get(&offset).copied().unwrap_or(0));
                }
            }
            _ => return Err("invalid MMU transition".into()),
        }
        event["mode"] = json!(if user { "user" } else { "supervisor" });
        trace.push(event);
    }
    if user || suspended || !dirty.is_empty() {
        return Err("unfinished MMU trace".into());
    }
    let memory: Vec<_> = bytes.into_iter().collect();
    let mut r = json!({"schema":"ailig.mmu-receipt/0.1","program_sha256":canonical_hash(&p)?,
        "trace":trace,"faults":faults,"memory_sha256":canonical_hash(&json!(memory))?});
    r["receipt_sha256"] = json!(canonical_hash(&r)?);
    Ok(r)
}
