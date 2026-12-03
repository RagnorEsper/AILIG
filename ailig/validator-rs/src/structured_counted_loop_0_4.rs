//! Deterministic typed counted loops over an acyclic structured step 0.4.
use crate::{
    Result, canonical_hash, execute_structured_linked_module_bounded_0_3,
    validate_structured_linked_execution_limits_0_3, validate_structured_linked_module_0_3,
};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

pub fn validate_structured_counted_loop_plan_0_4(value: &Value) -> Result<()> {
    let root = value
        .as_object()
        .ok_or("$: counted loop plan members differ")?;
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "arguments",
            "iterations",
            "limits",
            "max_iterations",
            "module",
            "plan_sha256",
            "read_only",
            "schema",
            "state_index",
            "step",
        ])
    {
        return Err("$: counted loop plan members differ".into());
    }
    if value["schema"] != "ailig.structured-counted-loop-plan/0.4" || value["read_only"] != true {
        return Err("$.schema: unsupported counted loop plan".into());
    }
    validate_structured_linked_module_0_3(&value["module"])?;
    validate_structured_linked_execution_limits_0_3(&value["limits"])?;
    let step = value["step"]
        .as_str()
        .ok_or("$.step: step is not an exported entrypoint")?;
    if !value["module"]["entrypoints"]
        .as_array()
        .unwrap()
        .iter()
        .any(|item| item == step)
    {
        return Err("$.step: step is not an exported entrypoint".into());
    }
    let arguments = value["arguments"]
        .as_array()
        .ok_or("$.arguments: must be a non-empty array")?;
    if arguments.is_empty() {
        return Err("$.arguments: must be a non-empty array".into());
    }
    let state_index = value["state_index"]
        .as_u64()
        .ok_or("$.state_index: must be a u32")?;
    let iterations = value["iterations"]
        .as_u64()
        .ok_or("$.iterations: must be a u32")?;
    let maximum = value["max_iterations"]
        .as_u64()
        .ok_or("$.max_iterations: must be a u32")?;
    if state_index > u32::MAX as u64 {
        return Err("$.state_index: must be a u32".into());
    }
    if iterations > u32::MAX as u64 {
        return Err("$.iterations: must be a u32".into());
    }
    if maximum > u32::MAX as u64 {
        return Err("$.max_iterations: must be a u32".into());
    }
    if state_index as usize >= arguments.len() {
        return Err("$.state_index: state argument is absent".into());
    }
    if !(1..=65_536).contains(&maximum) || iterations > maximum {
        return Err("$.iterations: iteration fuel is invalid".into());
    }
    let body = value["module"]["bodies"]
        .as_array()
        .unwrap()
        .iter()
        .find(|body| body["function"] == step)
        .unwrap();
    let entry = body["blocks"]
        .as_array()
        .unwrap()
        .iter()
        .find(|block| block["name"] == body["entry_block"])
        .unwrap();
    let parameters = entry["parameters"].as_array().unwrap();
    if parameters.len() != arguments.len() {
        return Err("$.arguments: argument arity differs from step".into());
    }
    let state_type = parameters[state_index as usize]["type_sha256"]
        .as_str()
        .unwrap();
    if arguments[state_index as usize]["type_sha256"] != state_type {
        return Err("$.arguments: state argument type differs from step".into());
    }
    let declarations = value["module"]["interface"]["functions"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["name"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    let descriptors = value["module"]["interface"]["types"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["type_sha256"].as_str().unwrap(), &item["type"]))
        .collect::<BTreeMap<_, _>>();
    let signature = descriptors[declarations[step]["type_sha256"].as_str().unwrap()];
    let result_identity = descriptors
        .iter()
        .find(|(_, descriptor)| ***descriptor == signature["result"])
        .map(|(identity, _)| *identity)
        .unwrap();
    if result_identity != state_type {
        return Err("$.step: step result must preserve state type".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("plan_sha256");
    if value["plan_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.plan_sha256: counted loop plan identity mismatch".into());
    }
    Ok(())
}

pub fn execute_structured_counted_loop_plan_0_4(value: &Value) -> Result<Value> {
    validate_structured_counted_loop_plan_0_4(value)?;
    let mut arguments = value["arguments"].as_array().unwrap().clone();
    let mut executions = Vec::new();
    let state_index = value["state_index"].as_u64().unwrap() as usize;
    let iterations = value["iterations"].as_u64().unwrap();
    for iteration in 0..iterations {
        let input = Value::Array(arguments.clone());
        let input_sha256 = canonical_hash(&input)?;
        let receipt = execute_structured_linked_module_bounded_0_3(
            &value["module"],
            value["step"].as_str().unwrap(),
            &arguments,
            &value["limits"],
        )?;
        arguments[state_index] = receipt["result"].clone();
        executions.push(json!({"iteration":iteration,"input_sha256":input_sha256,"execution_sha256":receipt["execution_sha256"],"result":receipt["result"]}))
    }
    let mut receipt = json!({"schema":"ailig.structured-counted-loop-receipt/0.4","plan_sha256":value["plan_sha256"],"fuel_consumed":iterations,"fuel_remaining":value["max_iterations"].as_u64().unwrap()-iterations,"executions":executions,"final_arguments":arguments,"final_result":arguments[state_index],"read_only":true});
    receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}
