//! Temporal memory execution from an explicit persistent state 0.4.
use crate::structured_memory_join_0_4::execute_temporal_operations_from_state_0_4;
use crate::{
    Result, canonical_hash, execute_memory_value_program_0_3, validate_memory_access_plan_0_3,
    validate_memory_model_0_3, validate_memory_value_program_0_3,
};
use serde_json::{Value, json};
use std::collections::BTreeSet;

const INTERNAL_STATEFUL_ID_PREFIX: &str = "ailig.internal.stateful.";

fn identifier<'a>(value: &'a Value, path: &str, reject_internal: bool) -> Result<&'a str> {
    let Some(value) = value.as_str() else {
        return Err(format!("{path}: invalid identifier"));
    };
    let valid = !value.is_empty()
        && value.len() <= 96
        && value.as_bytes()[0].is_ascii_lowercase()
        && value.bytes().all(|byte| {
            byte.is_ascii_lowercase() || byte.is_ascii_digit() || b"._-".contains(&byte)
        });
    if !valid {
        return Err(format!("{path}: invalid identifier"));
    }
    if reject_internal && value.starts_with(INTERNAL_STATEFUL_ID_PREFIX) {
        return Err(format!("{path}: reserved stateful internal identifier"));
    }
    Ok(value)
}

fn synthetic_id(kind: &str, name: &str) -> Result<String> {
    Ok(format!(
        "{INTERNAL_STATEFUL_ID_PREFIX}{kind}.{}",
        canonical_hash(&Value::String(name.to_owned()))?
    ))
}

fn validate_interface(value: &Value) -> Result<()> {
    match value.get("schema").and_then(Value::as_str) {
        Some("ailig.typed-module-interface/0.2") => {
            crate::typed_module_0_2::validate_typed_module_interface(value)
        }
        Some("ailig.typed-module-interface/0.3") => {
            crate::typed_module_0_3::validate_typed_module_interface_0_3(value)
        }
        _ => Err("$.interface.schema: unsupported typed module interface".into()),
    }
}

fn validate_templates(
    value: &Value,
    key: &str,
    members: &[&str],
    identity_key: &str,
    reject_internal: bool,
) -> Result<()> {
    let Some(items) = value[key].as_array() else {
        return Err(format!("$.{key}: must be an array"));
    };
    let expected = members.iter().copied().collect::<BTreeSet<_>>();
    let mut identities = BTreeSet::new();
    for (index, item) in items.iter().enumerate() {
        let path = format!("$.{key}[{index}]");
        let Some(object) = item.as_object() else {
            return Err(format!("{path}: template members differ"));
        };
        if object.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected {
            return Err(format!("{path}: template members differ"));
        }
        let identity = identifier(
            &item[identity_key],
            &format!("{path}.{identity_key}"),
            reject_internal,
        )?;
        if !identities.insert(identity) {
            return Err(format!("$.{key}: template identities must be unique"));
        }
    }
    Ok(())
}

pub fn validate_memory_stateful_program_0_4(value: &Value) -> Result<()> {
    let root = value
        .as_object()
        .ok_or("$: stateful memory program members differ")?;
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "initial_state",
            "memory",
            "operations",
            "program_sha256",
            "read_only",
            "schema",
        ])
    {
        return Err("$: stateful memory program members differ".into());
    }
    if value["schema"] != "ailig.memory-stateful-program/0.4" || value["read_only"] != true {
        return Err("$.schema: unsupported stateful memory program".into());
    }
    validate_memory_model_0_3(&value["memory"])?;
    let operations = value["operations"]
        .as_array()
        .ok_or("$.schema: unsupported stateful memory program")?;
    if operations.is_empty() || operations.len() > 100_000 {
        return Err("$.schema: unsupported stateful memory program".into());
    }
    execute_temporal_operations_from_state_0_4(&value["memory"], &value["initial_state"], &[])?;
    let mut identities = BTreeSet::new();
    for (index, operation) in operations.iter().enumerate() {
        let path = format!("$.operations[{index}]");
        let object = operation
            .as_object()
            .ok_or_else(|| format!("{path}: invalid temporal operation"))?;
        let opcode = operation["op"].as_str().unwrap_or("");
        let reference = if matches!(opcode, "memory.create" | "memory.release-region") {
            "region"
        } else {
            "loan"
        };
        if !matches!(
            opcode,
            "memory.borrow"
                | "memory.create"
                | "memory.read"
                | "memory.release-loan"
                | "memory.release-region"
                | "memory.write"
        ) || object.keys().map(String::as_str).collect::<BTreeSet<_>>()
            != BTreeSet::from(["id", "op", reference])
        {
            return Err(format!("{path}: invalid temporal operation"));
        }
        let identity = identifier(&operation["id"], &format!("{path}.id"), true)?;
        identifier(&operation[reference], &format!("{path}.{reference}"), false)?;
        if !identities.insert(identity) {
            return Err("$.operations: operation identities must be unique".into());
        }
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("program_sha256");
    if value["program_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.program_sha256: stateful memory program identity mismatch".into());
    }
    Ok(())
}

pub fn execute_memory_stateful_program_0_4(value: &Value) -> Result<Value> {
    validate_memory_stateful_program_0_4(value)?;
    let operations = value["operations"].as_array().unwrap();
    let (final_state, reads, writes) = execute_temporal_operations_from_state_0_4(
        &value["memory"],
        &value["initial_state"],
        operations,
    )?;
    let mut receipt = json!({"schema":"ailig.memory-stateful-execution-receipt/0.4","program_sha256":value["program_sha256"],"trace":operations.iter().map(|item|item["id"].clone()).collect::<Vec<_>>(),"reads":reads,"writes":writes,"initial_state":value["initial_state"],"final_state":final_state,"read_only":true});
    receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}

pub fn validate_memory_stateful_value_program_0_4(value: &Value) -> Result<()> {
    let root = value
        .as_object()
        .ok_or("$: stateful value program members differ")?;
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "accesses",
            "allocations",
            "initial_regions",
            "interface",
            "read_only",
            "schema",
            "stateful_program",
            "value_program_sha256",
            "writes",
        ])
    {
        return Err("$: stateful value program members differ".into());
    }
    if value["schema"] != "ailig.memory-stateful-value-program/0.4" || value["read_only"] != true {
        return Err("$.schema: unsupported stateful value program".into());
    }
    validate_memory_stateful_program_0_4(&value["stateful_program"])?;
    validate_interface(&value["interface"])?;
    validate_templates(
        value,
        "allocations",
        &["region", "capacity_bytes", "capability"],
        "region",
        false,
    )?;
    validate_templates(
        value,
        "accesses",
        &[
            "operation_id",
            "kind",
            "loan",
            "type_sha256",
            "offset_bytes",
        ],
        "operation_id",
        true,
    )?;
    validate_templates(
        value,
        "initial_regions",
        &["region", "bytes_hex"],
        "region",
        false,
    )?;
    validate_templates(
        value,
        "writes",
        &["operation_id", "value"],
        "operation_id",
        true,
    )?;
    let mut unsigned = value.clone();
    unsigned
        .as_object_mut()
        .unwrap()
        .remove("value_program_sha256");
    if value["value_program_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.value_program_sha256: stateful value program identity mismatch".into());
    }
    Ok(())
}

pub fn execute_memory_stateful_value_program_0_4(value: &Value) -> Result<Value> {
    validate_memory_stateful_value_program_0_4(value)?;
    let stateful = &value["stateful_program"];
    let temporal = execute_memory_stateful_program_0_4(stateful)?;

    let alive_regions = stateful["initial_state"]["regions"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|region| region["state"] == "alive")
        .filter_map(|region| region["name"].as_str())
        .collect::<Vec<_>>();
    let active_loans = stateful["initial_state"]["loans"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|loan| loan["state"] == "active")
        .filter_map(|loan| loan["name"].as_str())
        .collect::<Vec<_>>();
    let final_active_loans = temporal["final_state"]["loans"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|loan| loan["state"] == "active")
        .filter_map(|loan| loan["name"].as_str())
        .collect::<Vec<_>>();
    let releasable_regions = stateful["memory"]["regions"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|region| matches!(region["lifetime"].as_str(), Some("lexical" | "dynamic")))
        .filter_map(|region| region["name"].as_str())
        .collect::<BTreeSet<_>>();
    let final_alive_regions = temporal["final_state"]["regions"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|region| region["state"] == "alive")
        .filter_map(|region| region["name"].as_str())
        .filter(|name| releasable_regions.contains(name))
        .collect::<Vec<_>>();

    let mut physical_operations = Vec::new();
    for name in &alive_regions {
        physical_operations.push(json!({
            "id": synthetic_id("sr", name)?,
            "op": "memory.create",
            "region": name,
        }));
    }
    for name in &active_loans {
        physical_operations.push(json!({
            "id": synthetic_id("sl", name)?,
            "op": "memory.borrow",
            "loan": name,
        }));
    }
    physical_operations.extend(stateful["operations"].as_array().unwrap().iter().cloned());
    for name in &final_active_loans {
        physical_operations.push(json!({
            "id": synthetic_id("ul", name)?,
            "op": "memory.release-loan",
            "loan": name,
        }));
    }
    for name in &final_alive_regions {
        physical_operations.push(json!({
            "id": synthetic_id("ur", name)?,
            "op": "memory.release-region",
            "region": name,
        }));
    }

    let mut physical_program = json!({
        "schema": "ailig.memory-program/0.3",
        "memory": stateful["memory"],
        "operations": physical_operations,
        "read_only": true,
    });
    physical_program["program_sha256"] = json!(canonical_hash(&physical_program)?);

    let mut access_plan = json!({
        "schema": "ailig.memory-access-plan/0.3",
        "interface": value["interface"],
        "program": physical_program,
        "allocations": value["allocations"],
        "accesses": value["accesses"],
        "read_only": true,
    });
    access_plan["plan_sha256"] = json!(canonical_hash(&access_plan)?);
    validate_memory_access_plan_0_3(&access_plan)?;

    let mut value_program = json!({
        "schema": "ailig.memory-value-program/0.3",
        "access_plan": access_plan,
        "initial_regions": value["initial_regions"],
        "writes": value["writes"],
        "read_only": true,
    });
    value_program["value_program_sha256"] = json!(canonical_hash(&value_program)?);
    validate_memory_value_program_0_3(&value_program)?;
    let physical = execute_memory_value_program_0_3(&value_program)?;

    let mut receipt = json!({
        "schema": "ailig.memory-stateful-value-execution-receipt/0.4",
        "value_program_sha256": value["value_program_sha256"],
        "temporal_execution_sha256": temporal["execution_sha256"],
        "physical_execution_sha256": physical["execution_sha256"],
        "initial_state": temporal["initial_state"],
        "final_state": temporal["final_state"],
        "reads": physical["reads"],
        "capability_events": physical["capability_events"],
        "final_regions": physical["final_regions"],
        "read_only": true,
    });
    receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}
