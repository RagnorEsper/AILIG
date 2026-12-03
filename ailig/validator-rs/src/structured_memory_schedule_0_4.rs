//! Path-sensitive temporal memory schedule over structured CIR traces 0.4.
use crate::{
    Result, canonical_hash, execute_memory_program_0_3,
    execute_structured_linked_module_bounded_0_3, validate_memory_model_0_3,
    validate_structured_linked_execution_limits_0_3, validate_structured_linked_module_0_3,
};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};
pub fn validate_structured_memory_schedule_0_4(value: &Value) -> Result<()> {
    let Some(root) = value.as_object() else {
        return Err("$: structured memory schedule members differ".into());
    };
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "memory",
            "module",
            "placements",
            "read_only",
            "schedule_sha256",
            "schema",
        ])
    {
        return Err("$: structured memory schedule members differ".into());
    }
    if value["schema"] != "ailig.structured-memory-schedule/0.4" || value["read_only"] != true {
        return Err("$.schema: unsupported structured memory schedule".into());
    }
    validate_structured_linked_module_0_3(&value["module"])?;
    if crate::indirect_call_0_4::contains(&value["module"]) {
        return Err("indirect tables have no temporal memory lowering".into());
    }
    if crate::recursive_graph_0_4::contains(&value["module"]["interface"]["types"]) {
        return Err("recursive graphs have no temporal memory lowering".into());
    }
    validate_memory_model_0_3(&value["memory"])?;
    if value["module"]["interface"]["profile"] != value["memory"]["profile"] {
        return Err("$.memory.profile: module and memory profiles differ".into());
    }
    let bodies = value["module"]["bodies"]
        .as_array()
        .unwrap()
        .iter()
        .map(|body| {
            (
                body["function"].as_str().unwrap(),
                body["blocks"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|block| (block["name"].as_str().unwrap(), block))
                    .collect::<BTreeMap<_, _>>(),
            )
        })
        .collect::<BTreeMap<_, _>>();
    let Some(placements) = value["placements"].as_array() else {
        return Err("$.placements: must be array".into());
    };
    if placements.is_empty() {
        return Err("$.placements: must not be empty".into());
    }
    let mut operation_ids = Vec::new();
    let mut keys = Vec::new();
    for (index, placement) in placements.iter().enumerate() {
        let path = format!("$.placements[{index}]");
        let Some(object) = placement.as_object() else {
            return Err(format!("{path}: schedule placement members differ"));
        };
        if object.keys().map(String::as_str).collect::<BTreeSet<_>>()
            != BTreeSet::from([
                "anchor",
                "block",
                "event",
                "function",
                "occurrence",
                "operation",
                "order",
            ])
        {
            return Err(format!("{path}: schedule placement members differ"));
        }
        let function = placement["function"]
            .as_str()
            .ok_or_else(|| format!("{path}: schedule anchor is absent"))?;
        let block = placement["block"]
            .as_str()
            .ok_or_else(|| format!("{path}: schedule anchor is absent"))?;
        let Some(candidate) = bodies.get(function).and_then(|blocks| blocks.get(block)) else {
            return Err(format!("{path}: schedule anchor is absent"));
        };
        let event = placement["event"].as_str().unwrap_or("");
        let anchor = placement["anchor"].as_str().unwrap_or("");
        if ![
            "before-operation",
            "after-operation",
            "before-terminator",
            "after-terminator",
        ]
        .contains(&event)
        {
            return Err(format!("{path}.event: unsupported schedule event"));
        }
        if event.ends_with("operation") {
            if !candidate["operations"]
                .as_array()
                .unwrap()
                .iter()
                .any(|operation| operation["id"] == anchor)
            {
                return Err(format!("{path}.anchor: operation anchor is absent"));
            }
        } else if candidate["terminator"]["kind"] != anchor {
            return Err(format!("{path}.anchor: terminator anchor differs"));
        }
        let occurrence = placement["occurrence"]
            .as_u64()
            .ok_or_else(|| format!("{path}: occurrence and order must be u32"))?;
        let order = placement["order"]
            .as_u64()
            .ok_or_else(|| format!("{path}: occurrence and order must be u32"))?;
        if occurrence > u32::MAX as u64 || order > u32::MAX as u64 {
            return Err(format!("{path}: occurrence and order must be u32"));
        }
        let identity = placement["operation"]["id"]
            .as_str()
            .ok_or_else(|| format!("{path}.operation: invalid temporal operation"))?;
        operation_ids.push(identity);
        keys.push((function, block, event, anchor, occurrence, order))
    }
    if operation_ids.iter().copied().collect::<BTreeSet<_>>().len() != operation_ids.len() {
        return Err("$.placements: temporal operation identities must be unique".into());
    }
    let canonical = keys
        .iter()
        .copied()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if keys != canonical {
        return Err("$.placements: placements must be unique and canonically sorted".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("schedule_sha256");
    if value["schedule_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.schedule_sha256: structured memory schedule identity mismatch".into());
    }
    Ok(())
}
pub fn build_structured_memory_schedule_0_4(
    module: &Value,
    memory: &Value,
    placements: &Value,
) -> Result<Value> {
    let mut value = json!({"schema":"ailig.structured-memory-schedule/0.4","module":module,"memory":memory,"placements":placements,"read_only":true});
    value["schedule_sha256"] = json!(canonical_hash(&value)?);
    validate_structured_memory_schedule_0_4(&value)?;
    Ok(value)
}
pub fn select_structured_memory_operations_0_4(
    schedule: &Value,
    trace: &Value,
) -> Result<(Vec<Value>, Vec<Value>)> {
    validate_structured_memory_schedule_0_4(schedule)?;
    let trace = trace.as_array().ok_or("$.trace: must be array")?;
    let mut by_event = BTreeMap::<String, Vec<&Value>>::new();
    for placement in schedule["placements"].as_array().unwrap() {
        let key = format!(
            "{}\0{}\0{}\0{}\0{}",
            placement["function"].as_str().unwrap(),
            placement["block"].as_str().unwrap(),
            placement["event"].as_str().unwrap(),
            placement["anchor"].as_str().unwrap(),
            placement["occurrence"].as_u64().unwrap()
        );
        by_event.entry(key).or_default().push(placement)
    }
    let mut seen = BTreeMap::<String, u64>::new();
    let mut selected = Vec::new();
    let mut selection = Vec::new();
    for (trace_index, item) in trace.iter().enumerate() {
        let operation = item.get("operation").and_then(Value::as_str);
        let anchor = operation.unwrap_or_else(|| item["terminator"].as_str().unwrap());
        let base = format!(
            "{}\0{}\0{}",
            item["function"].as_str().unwrap(),
            item["block"].as_str().unwrap(),
            anchor
        );
        let occurrence = *seen.get(&base).unwrap_or(&0);
        seen.insert(base, occurrence + 1);
        let kind = if operation.is_some() {
            "operation"
        } else {
            "terminator"
        };
        for phase in [format!("before-{kind}"), format!("after-{kind}")] {
            let key = format!(
                "{}\0{}\0{}\0{}\0{}",
                item["function"].as_str().unwrap(),
                item["block"].as_str().unwrap(),
                phase,
                anchor,
                occurrence
            );
            let mut placements = by_event.get(&key).cloned().unwrap_or_default();
            placements.sort_by_key(|placement| placement["order"].as_u64().unwrap());
            for placement in placements {
                selected.push(placement["operation"].clone());
                selection.push(json!({"operation_id":placement["operation"]["id"],"trace_index":trace_index,"event":phase}))
            }
        }
    }
    Ok((selected, selection))
}
pub fn execute_structured_memory_schedule_0_4(
    schedule: &Value,
    entrypoint: &str,
    arguments: &Value,
    limits: &Value,
) -> Result<Value> {
    validate_structured_memory_schedule_0_4(schedule)?;
    validate_structured_linked_execution_limits_0_3(limits)?;
    let arguments = arguments.as_array().ok_or("$.arguments: must be array")?;
    let structured = execute_structured_linked_module_bounded_0_3(
        &schedule["module"],
        entrypoint,
        arguments,
        limits,
    )?;
    let (selected, selection) =
        select_structured_memory_operations_0_4(schedule, &structured["trace"])?;
    if selected.is_empty() {
        return Err("$.placements: executed path selected no temporal operations".into());
    }
    let mut program = json!({"schema":"ailig.memory-program/0.3","memory":schedule["memory"],"operations":selected,"read_only":true});
    program["program_sha256"] = json!(canonical_hash(&program)?);
    let memory = execute_memory_program_0_3(&program)?;
    let mut receipt = json!({"schema":"ailig.structured-memory-schedule-receipt/0.4","schedule_sha256":schedule["schedule_sha256"],"structured_execution_sha256":structured["execution_sha256"],"memory_execution_sha256":memory["execution_sha256"],"selection":selection,"result":structured["result"],"memory":memory,"read_only":true});
    receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}
