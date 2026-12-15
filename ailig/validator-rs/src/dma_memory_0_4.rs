//! Simulated ownership and visibility. No host pointers or native devices.
use crate::{
    Result, canonical_hash,
    device_memory_0_4::{fields, uint},
};
use serde_json::{Value, json};

pub(crate) fn execute(source: &str) -> Result<Value> {
    let p: Value = serde_json::from_str(source).map_err(|e| e.to_string())?;
    if serde_json::to_string(&p).map_err(|e| e.to_string())? != source {
        return Err("expected canonical JSON".into());
    }
    fields(
        &p,
        &[
            "schema",
            "profile",
            "effects",
            "coherent",
            "direction",
            "initial",
            "operations",
        ],
    )?;
    let coherent = p["coherent"].as_bool().ok_or("invalid coherence")?;
    let direction = p["direction"].as_str().ok_or("invalid direction")?;
    if p["schema"] != "ailig.dma-trace/0.1"
        || !matches!(p["profile"].as_str(), Some("systems" | "freestanding"))
        || p["effects"] != json!(["memory", "memory.unsafe", "synchronization"])
        || !matches!(direction, "to-device" | "from-device" | "bidirectional")
    {
        return Err("invalid DMA contract".into());
    }
    let initial = p["initial"]
        .as_array()
        .filter(|a| (1..=4096).contains(&a.len()))
        .ok_or("invalid DMA size")?;
    let ops = p["operations"]
        .as_array()
        .filter(|a| (1..=1024).contains(&a.len()))
        .ok_or("invalid DMA steps")?;
    let mut bytes = initial
        .iter()
        .map(|v| uint(v, 8).map(|x| x as u8))
        .collect::<Result<Vec<_>>>()?;
    let mut shadow = bytes.clone();
    let mut phase = "cpu";
    let mut epoch = 0u64;
    let mut trace = Vec::new();
    for step in ops {
        let code = step["op"].as_str().ok_or("missing DMA operation")?;
        if uint(&step["epoch"], 32)? != epoch {
            return Err("stale epoch".into());
        }
        let mut event = step.clone();
        match code {
            "cpu.read" | "cpu.write" | "device.read" | "device.write" => {
                let write = code.ends_with(".write");
                let device = code.starts_with("device.");
                if write {
                    fields(step, &["op", "epoch", "offset", "width", "value"])?;
                } else {
                    fields(step, &["op", "epoch", "offset", "width"])?;
                }
                if phase != if device { "device" } else { "cpu" }
                    || (device
                        && ((write && direction == "to-device")
                            || (!write && direction == "from-device")))
                {
                    return Err("invalid DMA access".into());
                }
                let width = uint(&step["width"], 8)?;
                let offset = uint(&step["offset"], 32)? as usize;
                let len = (width / 8) as usize;
                if !matches!(width, 8 | 16 | 32 | 64)
                    || !offset.is_multiple_of(len)
                    || offset > bytes.len().saturating_sub(len)
                    || len > bytes.len()
                {
                    return Err("invalid DMA range".into());
                }
                let view = if device && !coherent {
                    &mut shadow
                } else {
                    &mut bytes
                };
                let part = &mut view[offset..offset + len];
                if write {
                    part.copy_from_slice(&uint(&step["value"], width)?.to_le_bytes()[..len]);
                } else {
                    let mut value = [0u8; 8];
                    value[..len].copy_from_slice(part);
                    event["value"] = json!(u64::from_le_bytes(value));
                }
            }
            _ => {
                fields(step, &["op", "epoch"])?;
                phase = match (phase, code, coherent) {
                    ("cpu", "clean", false) => {
                        shadow.copy_from_slice(&bytes);
                        "clean"
                    }
                    ("cpu", "submit.release", true) | ("clean", "submit.release", false) => {
                        "device"
                    }
                    ("device", "complete.release", _) => "complete",
                    ("complete", "invalidate", false) => {
                        bytes.copy_from_slice(&shadow);
                        "ready"
                    }
                    ("complete", "reclaim.acquire", true) | ("ready", "reclaim.acquire", false) => {
                        epoch += 1;
                        "cpu"
                    }
                    _ => return Err("invalid DMA transition".into()),
                };
            }
        }
        event["phase"] = json!(phase);
        trace.push(event);
    }
    if phase != "cpu" || epoch == 0 {
        return Err("unfinished DMA cycle".into());
    }
    let mut r = json!({"schema":"ailig.dma-receipt/0.1","program_sha256":canonical_hash(&p)?,"trace":trace,"cycles":epoch,"final":bytes});
    r["receipt_sha256"] = json!(canonical_hash(&r)?);
    Ok(r)
}

pub(crate) fn execute_irq(source: &str) -> Result<Value> {
    let p: Value = serde_json::from_str(source).map_err(|e| e.to_string())?;
    fields(&p, &["schema", "vector", "latency", "dma", "timeline"])?;
    let vector = uint(&p["vector"], 8)?;
    let latency = uint(&p["latency"], 16)?;
    let actions = p["timeline"].as_array().ok_or("expected timeline")?;
    if serde_json::to_string(&p).map_err(|e| e.to_string())? != source
        || p["schema"] != "ailig.dma-irq-trace/0.1"
        || vector < 32
        || latency == 0
        || actions.len() > 8192
    {
        return Err("invalid IRQ contract".into());
    }
    let dma = execute(&p["dma"].to_string())?;
    let steps = dma["trace"].as_array().ok_or("missing DMA trace")?;
    let (mut index, mut tick, mut ready, mut masked, mut irq, mut delivered) =
        (0, 0u64, 0, false, "idle", 0u64);
    let mut trace = Vec::new();
    for action in actions {
        let op = action["op"].as_str().ok_or("expected IRQ operation")?;
        match op {
            "wait" => fields(action, &["op", "ticks"])?,
            "deliver" | "ack" | "return" => {
                fields(action, &["op", "epoch", "vector"])?;
                if uint(&action["vector"], 8)? != vector || uint(&action["epoch"], 32)? != delivered
                {
                    return Err("wrong interrupt identity".into());
                }
            }
            _ => fields(action, &["op"])?,
        }
        let mut event = action.clone();
        match op {
            "advance" if irq == "idle" => {
                let step = steps.get(index).ok_or("extra DMA step")?;
                event["step"] = json!(index);
                index += 1;
                if step["op"] == "complete.release" {
                    irq = "scheduled";
                    ready = tick + latency;
                }
            }
            "wait" => {
                let n = uint(&action["ticks"], 32)?;
                if n == 0 {
                    return Err("empty wait".into());
                }
                tick += n;
                if irq == "scheduled" && tick >= ready {
                    irq = "pending";
                }
            }
            "mask" if !masked => masked = true,
            "unmask" if masked => masked = false,
            "deliver" if !masked && irq == "pending" => irq = "active",
            "ack" if irq == "active" => irq = "acknowledged",
            "return" if irq == "acknowledged" => {
                irq = "idle";
                delivered += 1;
            }
            _ => return Err("invalid IRQ transition".into()),
        }
        event["tick"] = json!(tick);
        event["masked"] = json!(masked);
        event["irq"] = json!(irq);
        trace.push(event);
    }
    if index != steps.len() || irq != "idle" || masked || dma["cycles"] != delivered {
        return Err("unfinished IRQ timeline".into());
    }
    let mut r = json!({"schema":"ailig.dma-irq-receipt/0.1","program_sha256":canonical_hash(&p)?,"dma_receipt_sha256":dma["receipt_sha256"],"trace":trace,"delivered":delivered,"final":dma["final"]});
    r["receipt_sha256"] = json!(canonical_hash(&r)?);
    Ok(r)
}

// Project the shared clock onto each channel, then arbitrate over validated histories.
pub(crate) fn execute_queues(source: &str) -> Result<Value> {
    use std::collections::BTreeMap;
    let p: Value = serde_json::from_str(source).map_err(|e| e.to_string())?;
    fields(&p, &["schema", "queues", "timeline"])?;
    let queues = p["queues"].as_array().ok_or("expected queues")?;
    let timeline = p["timeline"].as_array().ok_or("expected timeline")?;
    if serde_json::to_string(&p).map_err(|e| e.to_string())? != source
        || p["schema"] != "ailig.dma-queues/0.1"
        || !(1..=8).contains(&queues.len())
        || timeline.len() > 8192
    {
        return Err("invalid DMA queues".into());
    }
    let mut plans = BTreeMap::new();
    for q in queues {
        fields(q, &["vector", "priority", "latency", "dma"])?;
        let v = uint(&q["vector"], 8)?;
        let priority = uint(&q["priority"], 8)?;
        if plans.insert(v, (priority, q, Vec::new())).is_some() {
            return Err("duplicate vector".into());
        }
    }
    let mut budget = 16384usize;
    for a in timeline {
        if a["op"] == "wait" {
            fields(a, &["op", "ticks"])?;
            uint(&a["ticks"], 32)?;
            budget = budget.checked_sub(plans.len()).ok_or("queue budget")?;
            for (_, _, events) in plans.values_mut() {
                events.push(a.clone());
            }
        } else {
            budget = budget.checked_sub(1).ok_or("queue budget")?;
            let v = uint(&a["vector"], 8)?;
            let events = &mut plans.get_mut(&v).ok_or("unknown vector")?.2;
            if matches!(a["op"].as_str(), Some("advance" | "mask" | "unmask")) {
                fields(a, &["op", "vector"])?;
                events.push(json!({"op":a["op"]}));
            } else {
                events.push(a.clone());
            }
        }
    }
    let mut channels = Vec::new();
    let mut summaries = Vec::new();
    for (v, (priority, q, events)) in plans {
        let local = json!({"schema":"ailig.dma-irq-trace/0.1","vector":v,"latency":q["latency"],"dma":q["dma"],"timeline":events});
        let result = execute_irq(&local.to_string())?;
        summaries.push(json!({"vector":v,"delivered":result["delivered"],"final":result["final"],"receipt_sha256":result["receipt_sha256"]}));
        channels.push((priority, v, result, 0usize));
    }
    let mut active = None;
    let mut deliveries = Vec::new();
    for a in timeline {
        if a["op"] == "deliver" {
            let winner = channels
                .iter()
                .filter(|(_, _, r, i)| {
                    if *i == 0 {
                        return false;
                    }
                    let last = &r["trace"][i - 1];
                    last["irq"] == "pending" && last["masked"] == false
                })
                .map(|(priority, v, _, _)| (*priority, *v))
                .min();
            if active.is_some() || winner.map(|w| w.1) != a["vector"].as_u64() {
                return Err("IRQ priority violation".into());
            }
            active = a["vector"].as_u64();
        } else if a["op"] == "return" {
            active = None;
        }
        for (_, v, r, i) in &mut channels {
            if a["op"] == "wait" || a["vector"] == *v {
                if a["op"] == "deliver" {
                    deliveries.push(
                        json!({"vector":*v,"epoch":a["epoch"],"tick":r["trace"][*i]["tick"]}),
                    );
                }
                *i += 1;
            }
        }
    }
    let mut r = json!({"schema":"ailig.dma-queues-receipt/0.1","program_sha256":canonical_hash(&p)?,"queues":summaries,"deliveries":deliveries});
    r["receipt_sha256"] = json!(canonical_hash(&r)?);
    Ok(r)
}
