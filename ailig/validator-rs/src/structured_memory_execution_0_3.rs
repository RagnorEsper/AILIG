//! Composite structured-return to typed-memory execution.

use crate::{Result, canonical_hash};
use serde_json::{Map, Value, json};
use std::collections::{BTreeMap, BTreeSet};

fn object<'a>(value: &'a Value, path: &str) -> Result<&'a Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| format!("{path}: must be an object"))
}
fn array<'a>(value: &'a Value, path: &str) -> Result<&'a Vec<Value>> {
    value
        .as_array()
        .ok_or_else(|| format!("{path}: must be an array"))
}
fn text<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    value
        .as_str()
        .ok_or_else(|| format!("{path}: must be a string"))
}
fn exact(item: &Map<String, Value>, expected: &[&str], path: &str) -> Result<()> {
    let actual = item.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let expected = expected.iter().copied().collect::<BTreeSet<_>>();
    if actual != expected {
        return Err(format!("{path}: members differ"));
    }
    Ok(())
}

pub fn validate_structured_memory_execution_plan_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    let mut root_members = vec![
        "schema",
        "binding",
        "value_program",
        "entrypoint",
        "arguments",
        "limits",
        "write_sources",
        "read_only",
        "execution_plan_sha256",
    ];
    if root.contains_key("read_targets") {
        root_members.push("read_targets");
    }
    exact(root, &root_members, "$")?;
    if root["schema"] != "ailig.structured-memory-execution-plan/0.3" || root["read_only"] != true {
        return Err("$.schema: unsupported structured memory execution plan".into());
    }
    crate::structured_memory_binding_0_3::validate_structured_memory_binding_0_3(&root["binding"])?;
    crate::memory_value_program_0_3::validate_memory_value_program_0_3(&root["value_program"])?;
    crate::structured_linked_0_3::validate_structured_linked_execution_limits_0_3(&root["limits"])?;
    if root["value_program"]["access_plan"] != root["binding"]["access_plan"] {
        return Err("$.value_program.access_plan: memory plans differ".into());
    }
    let entrypoint = text(&root["entrypoint"], "$.entrypoint")?;
    let module = &root["binding"]["module"];
    if !array(&module["entrypoints"], "$.module.entrypoints")?
        .iter()
        .any(|candidate| candidate.as_str() == Some(entrypoint))
    {
        return Err("$.entrypoint: entrypoint is not exported".into());
    }
    if array(&root["binding"]["placements"], "$.binding.placements")?
        .iter()
        .any(|placement| placement["function"].as_str() != Some(entrypoint))
    {
        return Err("$.binding.placements: memory binding differs from entrypoint".into());
    }
    let declaration = array(&module["interface"]["functions"], "$.functions")?
        .iter()
        .find(|function| function["name"] == entrypoint)
        .unwrap();
    let descriptors = array(&module["interface"]["types"], "$.types")?;
    let signature = &descriptors
        .iter()
        .find(|item| item["type_sha256"] == declaration["type_sha256"])
        .unwrap()["type"];
    let result_identity = descriptors
        .iter()
        .find(|item| item["type"] == signature["result"])
        .unwrap()["type_sha256"]
        .as_str()
        .unwrap();
    let memory = &root["value_program"];
    let writes = array(
        &memory["access_plan"]["program"]["operations"],
        "$.operations",
    )?
    .iter()
    .filter(|operation| operation["op"] == "memory.write")
    .map(|operation| operation["id"].as_str().unwrap())
    .collect::<Vec<_>>();
    let accesses = array(&memory["access_plan"]["accesses"], "$.accesses")?
        .iter()
        .map(|access| (access["operation_id"].as_str().unwrap(), access))
        .collect::<BTreeMap<_, _>>();
    let mut identities = Vec::new();
    for (index, source) in array(&root["write_sources"], "$.write_sources")?
        .iter()
        .enumerate()
    {
        let path = format!("$.write_sources[{index}]");
        let source = object(source, &path)?;
        let mut members = vec!["operation_id", "source", "type_sha256"];
        if source["source"] == "operation" {
            members.extend(["function", "block", "ssa_operation", "output"]);
            if source.contains_key("occurrence") {
                members.push("occurrence");
            }
        }
        exact(source, &members, &path)?;
        let identity = text(&source["operation_id"], &format!("{path}.operation_id"))?;
        let access = accesses
            .get(identity)
            .ok_or_else(|| format!("{path}.operation_id: unknown memory access"))?;
        if source["source"] == "return" {
            if source["type_sha256"].as_str() != Some(result_identity)
                || access["type_sha256"].as_str() != Some(result_identity)
            {
                return Err(format!("{path}: write source differs from function return"));
            }
        } else if source["source"] == "operation" {
            if let Some(occurrence) = source.get("occurrence")
                && occurrence
                    .as_u64()
                    .is_none_or(|value| value > u32::MAX.into())
            {
                return Err(format!("{path}.occurrence: must be a u32"));
            }
            let body = array(&module["bodies"], "$.bodies")?
                .iter()
                .find(|body| body["function"] == source["function"]);
            let block = body.and_then(|body| {
                body["blocks"]
                    .as_array()?
                    .iter()
                    .find(|block| block["name"] == source["block"])
            });
            let operation = block.and_then(|block| {
                block["operations"]
                    .as_array()?
                    .iter()
                    .find(|operation| operation["id"] == source["ssa_operation"])
            });
            let output = operation.and_then(|operation| {
                operation["outputs"]
                    .as_array()?
                    .iter()
                    .find(|output| output["name"] == source["output"])
            });
            if operation.is_none()
                || output.is_none()
                || output.unwrap()["type_sha256"] != source["type_sha256"]
                || access["type_sha256"] != source["type_sha256"]
            {
                return Err(format!("{path}: invalid internal SSA source"));
            }
        } else {
            return Err(format!("{path}: unsupported write source"));
        }
        identities.push(identity);
    }
    if identities != writes {
        return Err("$.write_sources: sources must cover writes in program order".into());
    }
    if let Some(read_targets) = root.get("read_targets") {
        let reads = array(
            &memory["access_plan"]["program"]["operations"],
            "$.operations",
        )?
        .iter()
        .filter(|operation| operation["op"] == "memory.read")
        .map(|operation| operation["id"].as_str().unwrap())
        .collect::<Vec<_>>();
        let body = array(&module["bodies"], "$.bodies")?
            .iter()
            .find(|body| body["function"] == entrypoint)
            .unwrap();
        let entry = array(&body["blocks"], "$.blocks")?
            .iter()
            .find(|block| block["name"] == body["entry_block"])
            .unwrap();
        let parameters = array(&entry["parameters"], "$.parameters")?
            .iter()
            .enumerate()
            .map(|(index, parameter)| {
                (
                    parameter["name"].as_str().unwrap(),
                    (index, parameter["type_sha256"].as_str().unwrap()),
                )
            })
            .collect::<BTreeMap<_, _>>();
        let arguments = array(&root["arguments"], "$.arguments")?;
        let mut targets = Vec::new();
        let mut target_identities = BTreeSet::new();
        for (index, target) in array(read_targets, "$.read_targets")?.iter().enumerate() {
            let path = format!("$.read_targets[{index}]");
            let target = object(target, &path)?;
            let kind = target["target"].as_str().unwrap_or_default();
            let members = if kind == "parameter" {
                vec![
                    "operation_id",
                    "target",
                    "function",
                    "parameter",
                    "type_sha256",
                ]
            } else {
                let mut members = vec![
                    "operation_id",
                    "target",
                    "function",
                    "block",
                    "ssa_operation",
                    "input",
                    "type_sha256",
                ];
                if target.contains_key("occurrence") {
                    members.push("occurrence");
                }
                members
            };
            exact(target, &members, &path)?;
            let operation_id = text(&target["operation_id"], &format!("{path}.operation_id"))?;
            let access = accesses.get(operation_id);
            let mut valid = access.is_some_and(|item| item["kind"] == "read")
                && access.is_some_and(|item| item["type_sha256"] == target["type_sha256"]);
            let target_identity;
            if kind == "parameter" {
                let parameter_name = text(&target["parameter"], &format!("{path}.parameter"))?;
                let parameter = parameters.get(parameter_name);
                valid = valid
                    && target["function"] == entrypoint
                    && parameter.is_some_and(|(_, identity)| {
                        Some(*identity) == target["type_sha256"].as_str()
                    })
                    && parameter.is_some_and(|(argument_index, _)| {
                        arguments.get(*argument_index).is_some_and(|argument| {
                            argument["type_sha256"] == target["type_sha256"]
                        })
                    });
                target_identity = format!("parameter\u{0}{parameter_name}");
            } else {
                if let Some(occurrence) = target.get("occurrence")
                    && occurrence
                        .as_u64()
                        .is_none_or(|value| value > u32::MAX.into())
                {
                    return Err(format!("{path}.occurrence: must be a u32"));
                }
                let block_name = text(&target["block"], &format!("{path}.block"))?;
                let operation_name =
                    text(&target["ssa_operation"], &format!("{path}.ssa_operation"))?;
                let input_name = text(&target["input"], &format!("{path}.input"))?;
                let target_body = array(&module["bodies"], "$.bodies")?
                    .iter()
                    .find(|candidate| candidate["function"] == target["function"]);
                let target_block = target_body.and_then(|target_body| {
                    target_body["blocks"]
                        .as_array()?
                        .iter()
                        .find(|block| block["name"] == block_name)
                });
                let operation = target_block.and_then(|block| {
                    block["operations"]
                        .as_array()?
                        .iter()
                        .find(|operation| operation["id"] == operation_name)
                });
                let port = operation.and_then(|operation| {
                    operation["inputs"]
                        .as_array()?
                        .iter()
                        .find(|port| port["name"] == input_name)
                });
                valid = valid
                    && kind == "operation_input"
                    && target_body.is_some()
                    && target_block.is_some()
                    && port.is_some_and(|port| port["type_sha256"] == target["type_sha256"]);
                target_identity = format!(
                    "operation_input\u{0}{}\u{0}{block_name}\u{0}{operation_name}\u{0}{input_name}\u{0}{}",
                    target["function"].as_str().unwrap(),
                    target.get("occurrence").map_or_else(
                        || "none".to_owned(),
                        |value| value.as_u64().unwrap().to_string()
                    )
                );
            }
            if !valid {
                return Err(format!("{path}: invalid read-to-parameter target"));
            }
            targets.push(operation_id);
            if !target_identities.insert(target_identity) {
                return Err("$.read_targets: read targets must be unique".into());
            }
        }
        if targets != reads {
            return Err("$.read_targets: targets must cover reads in program order".into());
        }
    }
    let mut unsigned = value.clone();
    unsigned
        .as_object_mut()
        .unwrap()
        .remove("execution_plan_sha256");
    if root["execution_plan_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.execution_plan_sha256: execution plan identity mismatch".into());
    }
    Ok(())
}

pub fn execute_structured_memory_plan_0_3(value: &Value) -> Result<Value> {
    validate_structured_memory_execution_plan_0_3(value)?;
    let memory =
        crate::memory_value_program_0_3::execute_memory_value_program_0_3(&value["value_program"])?;
    let mut arguments = array(&value["arguments"], "$.arguments")?.clone();
    let mut read_bindings = Vec::new();
    let mut input_overrides = BTreeMap::new();
    if let Some(read_targets) = value.get("read_targets") {
        let body = array(&value["binding"]["module"]["bodies"], "$.bodies")?
            .iter()
            .find(|body| body["function"] == value["entrypoint"])
            .unwrap();
        let entry = array(&body["blocks"], "$.blocks")?
            .iter()
            .find(|block| block["name"] == body["entry_block"])
            .unwrap();
        let parameter_indexes = array(&entry["parameters"], "$.parameters")?
            .iter()
            .enumerate()
            .map(|(index, parameter)| (parameter["name"].as_str().unwrap(), index))
            .collect::<BTreeMap<_, _>>();
        let read_values = array(&memory["reads"], "$.reads")?
            .iter()
            .map(|read| (read["operation_id"].as_str().unwrap(), &read["value"]))
            .collect::<BTreeMap<_, _>>();
        for target in array(read_targets, "$.read_targets")? {
            let operation_id = target["operation_id"].as_str().unwrap();
            let read_value = (*read_values[operation_id]).clone();
            let mut binding = target.clone();
            binding["value"] = read_value.clone();
            read_bindings.push(binding);
            if target["target"] == "parameter" {
                let parameter = target["parameter"].as_str().unwrap();
                arguments[parameter_indexes[parameter]] = json!({
                    "type_sha256": target["type_sha256"],
                    "value": read_value
                });
            } else {
                let key = format!(
                    "{}\u{0}{}\u{0}{}\u{0}{}",
                    target["function"].as_str().unwrap(),
                    target["block"].as_str().unwrap(),
                    target["ssa_operation"].as_str().unwrap(),
                    target["input"].as_str().unwrap(),
                );
                let key = if let Some(occurrence) = target.get("occurrence") {
                    format!("{key}\u{0}{}", occurrence.as_u64().unwrap())
                } else {
                    key
                };
                input_overrides.insert(key, read_value);
            }
        }
    }
    let structured =
        crate::structured_linked_0_3::execute_structured_linked_module_with_input_overrides_0_3(
            &value["binding"]["module"],
            value["entrypoint"].as_str().unwrap(),
            &arguments,
            &value["limits"],
            &input_overrides,
        )?;
    let mut execution_counts = BTreeMap::<(&str, &str, &str), usize>::new();
    for item in array(&structured["trace"], "$.trace")?
        .iter()
        .filter(|item| item.get("operation").is_some())
    {
        let count = execution_counts
            .entry((
                item["function"].as_str().unwrap(),
                item["block"].as_str().unwrap(),
                item["operation"].as_str().unwrap(),
            ))
            .or_default();
        if item["occurrence"].as_u64() != Some(*count as u64) {
            return Err("$.trace: operation occurrence sequence differs".into());
        }
        *count += 1;
    }
    if let Some(read_targets) = value.get("read_targets") {
        for target in array(read_targets, "$.read_targets")? {
            if target["target"] == "operation_input" {
                let count = execution_counts
                    .get(&(
                        target["function"].as_str().unwrap(),
                        target["block"].as_str().unwrap(),
                        target["ssa_operation"].as_str().unwrap(),
                    ))
                    .copied()
                    .unwrap_or(0);
                if count == 0 {
                    return Err("$.read_targets: direct SSA target was not executed".into());
                }
                if target.get("occurrence").is_none() && count != 1 {
                    return Err("$.read_targets: direct SSA target occurrence is ambiguous".into());
                }
                if target
                    .get("occurrence")
                    .and_then(Value::as_u64)
                    .unwrap_or(0) as usize
                    >= count
                {
                    return Err(
                        "$.read_targets: direct SSA target occurrence was not executed".into(),
                    );
                }
            }
        }
    }
    let writes = array(&value["value_program"]["writes"], "$.writes")?
        .iter()
        .map(|write| (write["operation_id"].as_str().unwrap(), &write["value"]))
        .collect::<BTreeMap<_, _>>();
    let mut operation_values = BTreeMap::<(&str, &str, &str, &str), Vec<&Value>>::new();
    for item in array(&structured["trace"], "$.trace")?
        .iter()
        .filter(|item| item.get("operation").is_some())
    {
        let values = operation_values
            .entry((
                item["function"].as_str().unwrap(),
                item["block"].as_str().unwrap(),
                item["operation"].as_str().unwrap(),
                item["output"].as_str().unwrap(),
            ))
            .or_default();
        if item["occurrence"].as_u64() != Some(values.len() as u64) {
            return Err("$.trace: operation occurrence sequence differs".into());
        }
        values.push(&item["value"]);
    }
    for source in array(&value["write_sources"], "$.write_sources")? {
        let expected = if source["source"] == "return" {
            &structured["result"]["value"]
        } else {
            let matches = operation_values
                .get(&(
                    source["function"].as_str().unwrap(),
                    source["block"].as_str().unwrap(),
                    source["ssa_operation"].as_str().unwrap(),
                    source["output"].as_str().unwrap(),
                ))
                .ok_or("$.write_sources: SSA export was not executed")?;
            let occurrence = if let Some(occurrence) = source.get("occurrence") {
                occurrence.as_u64().unwrap() as usize
            } else if matches.len() == 1 {
                0
            } else {
                return Err("$.write_sources: SSA export occurrence is ambiguous".into());
            };
            matches
                .get(occurrence)
                .copied()
                .ok_or("$.write_sources: SSA export occurrence was not executed")?
        };
        if writes[source["operation_id"].as_str().unwrap()] != expected {
            return Err(
                "$.value_program.writes: declared write differs from structured SSA source".into(),
            );
        }
    }
    let unsigned = json!({
        "schema": "ailig.structured-memory-execution-receipt/0.3",
        "execution_plan_sha256": value["execution_plan_sha256"],
        "structured_execution_sha256": structured["execution_sha256"],
        "memory_execution_sha256": memory["execution_sha256"],
        "result": structured["result"], "reads": memory["reads"],
        "final_regions": memory["final_regions"],
        "read_bindings": read_bindings, "read_only": true
    });
    let mut receipt = unsigned.clone();
    receipt["execution_sha256"] = json!(canonical_hash(&unsigned)?);
    Ok(receipt)
}
