//! Fixed-point binding between structured SSA and physical memory 0.4.
use crate::{
    Result, canonical_hash, execute_structured_memory_unified_plan_0_4,
    select_structured_memory_operations_0_4, validate_structured_memory_unified_plan_0_4,
};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

fn array<'a>(value: &'a Value, path: &str) -> Result<&'a Vec<Value>> {
    value
        .as_array()
        .ok_or_else(|| format!("{path}: must be array"))
}
fn bodies(value: &Value) -> BTreeMap<&str, &Value> {
    value["unified_plan"]["schedule"]["module"]["bodies"]
        .as_array()
        .unwrap()
        .iter()
        .map(|body| (body["function"].as_str().unwrap(), body))
        .collect()
}
fn operation<'a>(body: &'a Value, block_name: &str, identity: &str) -> Option<&'a Value> {
    body["blocks"]
        .as_array()?
        .iter()
        .find(|block| block["name"] == block_name)?["operations"]
        .as_array()?
        .iter()
        .find(|operation| operation["id"] == identity)
}
fn valid_occurrence(value: &Value) -> bool {
    value.as_u64().is_some_and(|item| item <= u32::MAX as u64)
}

pub fn validate_structured_memory_ssa_plan_0_4(value: &Value) -> Result<()> {
    let root = value
        .as_object()
        .ok_or("$: SSA memory plan members differ")?;
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "max_iterations",
            "plan_sha256",
            "read_only",
            "read_targets",
            "schema",
            "unified_plan",
            "write_sources",
        ])
    {
        return Err("$: SSA memory plan members differ".into());
    }
    if value["schema"] != "ailig.structured-memory-ssa-plan/0.4" || value["read_only"] != true {
        return Err("$.schema: unsupported SSA memory plan".into());
    }
    let max_iterations = value["max_iterations"]
        .as_u64()
        .ok_or("$.max_iterations: must be between 1 and 16")?;
    if !(1..=16).contains(&max_iterations) {
        return Err("$.max_iterations: must be between 1 and 16".into());
    }
    let unified = &value["unified_plan"];
    validate_structured_memory_unified_plan_0_4(unified)?;
    let read_targets = array(&value["read_targets"], "$.read_targets")?;
    let write_sources = array(&value["write_sources"], "$.write_sources")?;
    let accesses = unified["accesses"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["operation_id"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    let scheduled_reads = unified["accesses"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|item| item["kind"] == "read")
        .map(|item| item["operation_id"].as_str().unwrap())
        .collect::<Vec<_>>();
    let scheduled_writes = unified["writes"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item["operation_id"].as_str().unwrap())
        .collect::<Vec<_>>();
    let body_index = bodies(value);
    let entrypoint = unified["entrypoint"].as_str().unwrap();
    let entry_body = body_index[entrypoint];
    let entry_block = entry_body["blocks"]
        .as_array()
        .unwrap()
        .iter()
        .find(|block| block["name"] == entry_body["entry_block"])
        .unwrap();
    let parameters = entry_block["parameters"]
        .as_array()
        .unwrap()
        .iter()
        .map(|port| (port["name"].as_str().unwrap(), port))
        .collect::<BTreeMap<_, _>>();
    let mut target_ids = Vec::new();
    let mut destinations = BTreeSet::new();
    for (index, target) in read_targets.iter().enumerate() {
        let path = format!("$.read_targets[{index}]");
        let object = target
            .as_object()
            .ok_or_else(|| format!("{path}: read target members differ"))?;
        let mut expected = BTreeSet::from(["function", "operation_id", "target", "type_sha256"]);
        match target["target"].as_str() {
            Some("parameter") => {
                expected.insert("parameter");
            }
            Some("operation_input") => {
                expected.extend(["block", "input", "ssa_operation"]);
            }
            _ => return Err(format!("{path}: invalid SSA read target")),
        }
        if target.get("occurrence").is_some() {
            expected.insert("occurrence");
        }
        if object.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected {
            return Err(format!("{path}: read target members differ"));
        }
        if target
            .get("occurrence")
            .is_some_and(|item| !valid_occurrence(item))
        {
            return Err(format!("{path}.occurrence: must be a u32"));
        }
        let operation_id = target["operation_id"]
            .as_str()
            .ok_or_else(|| format!("{path}: invalid SSA read target"))?;
        let access = accesses
            .get(operation_id)
            .ok_or_else(|| format!("{path}: read target type differs from physical access"))?;
        if access["kind"] != "read" || access["type_sha256"] != target["type_sha256"] {
            return Err(format!(
                "{path}: read target type differs from physical access"
            ));
        }
        let destination = if target["target"] == "parameter" {
            let parameter = target["parameter"]
                .as_str()
                .and_then(|name| parameters.get(name));
            if target["function"] != entrypoint
                || parameter.is_none()
                || parameter.unwrap()["type_sha256"] != target["type_sha256"]
            {
                return Err(format!("{path}: invalid SSA read target"));
            }
            format!("parameter\0{}", target["parameter"].as_str().unwrap())
        } else {
            let function = target["function"].as_str().unwrap_or("");
            let block = target["block"].as_str().unwrap_or("");
            let ssa = target["ssa_operation"].as_str().unwrap_or("");
            let input = target["input"].as_str().unwrap_or("");
            let port = body_index
                .get(function)
                .and_then(|body| operation(body, block, ssa))
                .and_then(|operation| operation["inputs"].as_array())
                .and_then(|ports| ports.iter().find(|port| port["name"] == input));
            if port.is_none() || port.unwrap()["type_sha256"] != target["type_sha256"] {
                return Err(format!("{path}: invalid SSA read target"));
            }
            format!(
                "input\0{function}\0{block}\0{ssa}\0{input}\0{}",
                target
                    .get("occurrence")
                    .map(Value::to_string)
                    .unwrap_or_default()
            )
        };
        if !destinations.insert(destination) {
            return Err(
                "$.read_targets: targets must uniquely cover scheduled reads in order".into(),
            );
        }
        target_ids.push(operation_id);
    }
    if target_ids != scheduled_reads {
        return Err("$.read_targets: targets must uniquely cover scheduled reads in order".into());
    }
    let interface = &unified["schedule"]["module"]["interface"];
    let declarations = interface["functions"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["name"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    let types = interface["types"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["type_sha256"].as_str().unwrap(), &item["type"]))
        .collect::<BTreeMap<_, _>>();
    let signature = types[declarations[entrypoint]["type_sha256"].as_str().unwrap()];
    let result_identity = types
        .iter()
        .find(|(_, descriptor)| ***descriptor == signature["result"])
        .map(|(identity, _)| *identity)
        .unwrap();
    let mut source_ids = Vec::new();
    for (index, source) in write_sources.iter().enumerate() {
        let path = format!("$.write_sources[{index}]");
        let object = source
            .as_object()
            .ok_or_else(|| format!("{path}: write source members differ"))?;
        let mut expected = BTreeSet::from(["operation_id", "source", "type_sha256"]);
        if source["source"] == "operation" {
            expected.extend(["block", "function", "output", "ssa_operation"]);
            if source.get("occurrence").is_some() {
                expected.insert("occurrence");
            }
        }
        if object.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected {
            return Err(format!("{path}: write source members differ"));
        }
        if source
            .get("occurrence")
            .is_some_and(|item| !valid_occurrence(item))
        {
            return Err(format!("{path}.occurrence: must be a u32"));
        }
        let operation_id = source["operation_id"].as_str().unwrap_or("");
        let access = accesses.get(operation_id);
        let mut valid = access.is_some_and(|access| {
            access["kind"] == "write" && access["type_sha256"] == source["type_sha256"]
        });
        if source["source"] == "return" {
            valid &= source["type_sha256"] == result_identity;
        } else if source["source"] == "operation" {
            let port = body_index
                .get(source["function"].as_str().unwrap_or(""))
                .and_then(|body| {
                    operation(
                        body,
                        source["block"].as_str().unwrap_or(""),
                        source["ssa_operation"].as_str().unwrap_or(""),
                    )
                })
                .and_then(|operation| operation["outputs"].as_array())
                .and_then(|ports| ports.iter().find(|port| port["name"] == source["output"]));
            valid &= port.is_some_and(|port| port["type_sha256"] == source["type_sha256"]);
        } else {
            valid = false;
        }
        if !valid {
            return Err(format!("{path}: invalid SSA write source"));
        }
        source_ids.push(operation_id);
    }
    if source_ids != scheduled_writes {
        return Err("$.write_sources: sources must cover scheduled writes in order".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("plan_sha256");
    if value["plan_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.plan_sha256: SSA memory plan identity mismatch".into());
    }
    Ok(())
}

pub fn execute_structured_memory_ssa_plan_0_4(value: &Value) -> Result<Value> {
    validate_structured_memory_ssa_plan_0_4(value)?;
    let base = &value["unified_plan"];
    let mut arguments = base["arguments"].clone();
    let mut writes = base["writes"].clone();
    for iteration in 1..=value["max_iterations"].as_u64().unwrap() {
        let mut current = base.clone();
        current["arguments"] = arguments.clone();
        current["writes"] = writes.clone();
        current.as_object_mut().unwrap().remove("plan_sha256");
        current["plan_sha256"] = json!(canonical_hash(&current)?);
        let unified = execute_structured_memory_unified_plan_0_4(&current)?;
        let read_values = unified["reads"]
            .as_array()
            .unwrap()
            .iter()
            .map(|read| {
                (
                    read["operation_id"].as_str().unwrap(),
                    read["value"].clone(),
                )
            })
            .collect::<BTreeMap<_, _>>();
        let mut next_arguments = base["arguments"].as_array().unwrap().clone();
        let mut overrides = BTreeMap::new();
        let mut read_bindings = Vec::new();
        let entry_body = base["schedule"]["module"]["bodies"]
            .as_array()
            .unwrap()
            .iter()
            .find(|body| body["function"] == base["entrypoint"])
            .unwrap();
        let entry = entry_body["blocks"]
            .as_array()
            .unwrap()
            .iter()
            .find(|block| block["name"] == entry_body["entry_block"])
            .unwrap();
        let indexes = entry["parameters"]
            .as_array()
            .unwrap()
            .iter()
            .enumerate()
            .map(|(index, parameter)| (parameter["name"].as_str().unwrap(), index))
            .collect::<BTreeMap<_, _>>();
        for target in value["read_targets"].as_array().unwrap() {
            let read = read_values[target["operation_id"].as_str().unwrap()].clone();
            let mut binding = target.clone();
            binding["value"] = read.clone();
            read_bindings.push(binding);
            if target["target"] == "parameter" {
                next_arguments[indexes[target["parameter"].as_str().unwrap()]] =
                    json!({"type_sha256":target["type_sha256"],"value":read});
            } else {
                let mut key = format!(
                    "{}\0{}\0{}\0{}",
                    target["function"].as_str().unwrap(),
                    target["block"].as_str().unwrap(),
                    target["ssa_operation"].as_str().unwrap(),
                    target["input"].as_str().unwrap()
                );
                if let Some(occurrence) = target.get("occurrence") {
                    key = format!("{key}\0{}", occurrence.as_u64().unwrap())
                };
                overrides.insert(key, read);
            }
        }
        let structured = crate::structured_linked_0_3::execute_structured_linked_module_with_input_overrides_0_3(&base["schedule"]["module"],base["entrypoint"].as_str().unwrap(),&next_arguments,&base["limits"],&overrides)?;
        let (_, selection) =
            select_structured_memory_operations_0_4(&base["schedule"], &structured["trace"])?;
        let mut operation_values = BTreeMap::<String, Vec<&Value>>::new();
        for item in structured["trace"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|item| item.get("operation").is_some())
        {
            let key = format!(
                "{}\0{}\0{}\0{}",
                item["function"].as_str().unwrap(),
                item["block"].as_str().unwrap(),
                item["operation"].as_str().unwrap(),
                item["output"].as_str().unwrap()
            );
            operation_values
                .entry(key)
                .or_default()
                .push(&item["value"]);
        }
        let templates = base["writes"]
            .as_array()
            .unwrap()
            .iter()
            .map(|item| (item["operation_id"].as_str().unwrap(), item))
            .collect::<BTreeMap<_, _>>();
        let mut next_writes = Vec::new();
        let mut write_bindings = Vec::new();
        for source in value["write_sources"].as_array().unwrap() {
            let derived = if source["source"] == "return" {
                structured["result"]["value"].clone()
            } else {
                let key = format!(
                    "{}\0{}\0{}\0{}",
                    source["function"].as_str().unwrap(),
                    source["block"].as_str().unwrap(),
                    source["ssa_operation"].as_str().unwrap(),
                    source["output"].as_str().unwrap()
                );
                let matches = operation_values
                    .get(&key)
                    .ok_or("$.write_sources: SSA source was not executed")?;
                let occurrence = if let Some(item) = source.get("occurrence") {
                    item.as_u64().unwrap() as usize
                } else if matches.len() == 1 {
                    0
                } else {
                    return Err("$.write_sources: SSA source occurrence is ambiguous".into());
                };
                (*matches
                    .get(occurrence)
                    .ok_or("$.write_sources: SSA source occurrence was not executed")?)
                .clone()
            };
            let mut write = (*templates[source["operation_id"].as_str().unwrap()]).clone();
            write["value"] = derived.clone();
            next_writes.push(write);
            let mut binding = source.clone();
            binding["value"] = derived;
            write_bindings.push(binding);
        }
        if Value::Array(next_arguments.clone()) == arguments
            && Value::Array(next_writes.clone()) == writes
            && selection == *unified["selection"].as_array().unwrap()
        {
            let mut receipt = json!({"schema":"ailig.structured-memory-ssa-receipt/0.4","plan_sha256":value["plan_sha256"],"iterations":iteration,"structured_execution_sha256":structured["execution_sha256"],"unified_receipt":unified,"read_bindings":read_bindings,"write_bindings":write_bindings,"result":structured["result"],"read_only":true});
            receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
            return Ok(receipt);
        }
        arguments = Value::Array(next_arguments);
        writes = Value::Array(next_writes);
    }
    Err("$: SSA/memory fixed point did not converge".into())
}
