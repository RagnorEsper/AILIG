//! Path-selected temporal and typed physical memory execution 0.4.
use crate::{
    Result, canonical_hash, execute_memory_value_program_0_3,
    execute_structured_memory_schedule_0_4, validate_memory_access_plan_0_3,
    validate_memory_value_program_0_3, validate_structured_linked_execution_limits_0_3,
    validate_structured_memory_schedule_0_4,
};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

fn unique<'a>(value: &'a Value, key: &str, path: &str) -> Result<&'a Vec<Value>> {
    let Some(items) = value.as_array() else {
        return Err(format!("{path}: must be an array"));
    };
    let mut identities = BTreeSet::new();
    for (index, item) in items.iter().enumerate() {
        let Some(identity) = item[key].as_str() else {
            return Err(format!("{path}[{index}]: missing {key}"));
        };
        if !identities.insert(identity) {
            return Err(format!("{path}: identities must be unique"));
        }
    }
    Ok(items)
}

pub fn validate_structured_memory_unified_plan_0_4(value: &Value) -> Result<()> {
    let Some(root) = value.as_object() else {
        return Err("$: unified memory plan members differ".into());
    };
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "accesses",
            "allocations",
            "arguments",
            "entrypoint",
            "initial_regions",
            "limits",
            "plan_sha256",
            "read_only",
            "schedule",
            "schema",
            "writes",
        ])
    {
        return Err("$: unified memory plan members differ".into());
    }
    if value["schema"] != "ailig.structured-memory-unified-plan/0.4"
        || value["read_only"] != true
        || !value["entrypoint"].is_string()
        || !value["arguments"].is_array()
    {
        return Err("$.schema: unsupported unified memory plan".into());
    }
    validate_structured_memory_schedule_0_4(&value["schedule"])?;
    validate_structured_linked_execution_limits_0_3(&value["limits"])?;
    unique(&value["allocations"], "region", "$.allocations")?;
    let accesses = unique(&value["accesses"], "operation_id", "$.accesses")?;
    unique(&value["initial_regions"], "region", "$.initial_regions")?;
    let writes = unique(&value["writes"], "operation_id", "$.writes")?;
    let placements = value["schedule"]["placements"].as_array().unwrap();
    let access_ops = placements
        .iter()
        .filter(|placement| {
            matches!(
                placement["operation"]["op"].as_str(),
                Some("memory.read" | "memory.write")
            )
        })
        .map(|placement| placement["operation"]["id"].as_str().unwrap())
        .collect::<BTreeSet<_>>();
    let write_ops = placements
        .iter()
        .filter(|placement| placement["operation"]["op"] == "memory.write")
        .map(|placement| placement["operation"]["id"].as_str().unwrap())
        .collect::<BTreeSet<_>>();
    if accesses
        .iter()
        .map(|item| item["operation_id"].as_str().unwrap())
        .collect::<BTreeSet<_>>()
        != access_ops
    {
        return Err("$.accesses: access templates must cover scheduled reads and writes".into());
    }
    if writes
        .iter()
        .map(|item| item["operation_id"].as_str().unwrap())
        .collect::<BTreeSet<_>>()
        != write_ops
    {
        return Err("$.writes: write templates must cover scheduled writes".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("plan_sha256");
    if value["plan_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.plan_sha256: unified memory plan identity mismatch".into());
    }
    Ok(())
}

pub fn execute_structured_memory_unified_plan_0_4(value: &Value) -> Result<Value> {
    if value["schema"] == "ailig.memory-stateful-value-program/0.4" {
        return crate::memory_stateful_program_0_4::execute_memory_stateful_value_program_0_4(
            value,
        );
    }
    validate_structured_memory_unified_plan_0_4(value)?;
    let scheduled = execute_structured_memory_schedule_0_4(
        &value["schedule"],
        value["entrypoint"].as_str().unwrap(),
        &value["arguments"],
        &value["limits"],
    )?;
    let selected_ids = scheduled["selection"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item["operation_id"].as_str().unwrap())
        .collect::<Vec<_>>();
    let selected = selected_ids.iter().copied().collect::<BTreeSet<_>>();
    let operations_by_id = value["schedule"]["placements"]
        .as_array()
        .unwrap()
        .iter()
        .map(|placement| {
            (
                placement["operation"]["id"].as_str().unwrap(),
                placement["operation"].clone(),
            )
        })
        .collect::<BTreeMap<_, _>>();
    let operations = selected_ids
        .iter()
        .map(|identity| operations_by_id[*identity].clone())
        .collect::<Vec<_>>();
    let mut temporal = json!({"schema":"ailig.memory-program/0.3","memory":value["schedule"]["memory"],"operations":operations,"read_only":true});
    temporal["program_sha256"] = json!(canonical_hash(&temporal)?);
    let created = temporal["operations"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|item| item["op"] == "memory.create")
        .map(|item| item["region"].as_str().unwrap())
        .collect::<BTreeSet<_>>();
    let allocations = value["allocations"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|item| created.contains(item["region"].as_str().unwrap()))
        .cloned()
        .collect::<Vec<_>>();
    let accesses = value["accesses"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|item| selected.contains(item["operation_id"].as_str().unwrap()))
        .cloned()
        .collect::<Vec<_>>();
    let mut access_plan = json!({"schema":"ailig.memory-access-plan/0.3","interface":value["schedule"]["module"]["interface"],"program":temporal,"allocations":allocations,"accesses":accesses,"read_only":true});
    access_plan["plan_sha256"] = json!(canonical_hash(&access_plan)?);
    validate_memory_access_plan_0_3(&access_plan)?;
    let initial = value["initial_regions"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|item| created.contains(item["region"].as_str().unwrap()))
        .cloned()
        .collect::<Vec<_>>();
    let writes = value["writes"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|item| selected.contains(item["operation_id"].as_str().unwrap()))
        .cloned()
        .collect::<Vec<_>>();
    let mut value_program = json!({"schema":"ailig.memory-value-program/0.3","access_plan":access_plan,"initial_regions":initial,"writes":writes,"read_only":true});
    value_program["value_program_sha256"] = json!(canonical_hash(&value_program)?);
    validate_memory_value_program_0_3(&value_program)?;
    let physical = execute_memory_value_program_0_3(&value_program)?;
    let mut receipt = json!({"schema":"ailig.structured-memory-unified-receipt/0.4","plan_sha256":value["plan_sha256"],"schedule_execution_sha256":scheduled["execution_sha256"],"temporal_execution_sha256":scheduled["memory_execution_sha256"],"physical_execution_sha256":physical["execution_sha256"],"selection":scheduled["selection"],"result":scheduled["result"],"reads":physical["reads"],"capability_events":physical["capability_events"],"final_regions":physical["final_regions"],"read_only":true});
    receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}
