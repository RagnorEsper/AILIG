//! Fuel-bounded conditional loops with explicit completion outcome 0.4.
use crate::{
    Result, canonical_hash, execute_structured_linked_module_bounded_0_3,
    validate_structured_linked_execution_limits_0_3, validate_structured_linked_module_0_3,
};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};
fn parameters<'a>(module: &'a Value, name: &str) -> &'a Value {
    let body = module["bodies"]
        .as_array()
        .unwrap()
        .iter()
        .find(|body| body["function"] == name)
        .unwrap();
    body["blocks"]
        .as_array()
        .unwrap()
        .iter()
        .find(|block| block["name"] == body["entry_block"])
        .map(|block| &block["parameters"])
        .unwrap()
}
fn result_identity<'a>(module: &'a Value, name: &str) -> &'a str {
    let declarations = module["interface"]["functions"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["name"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    let descriptors = module["interface"]["types"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["type_sha256"].as_str().unwrap(), &item["type"]))
        .collect::<BTreeMap<_, _>>();
    let result = &descriptors[declarations[name]["type_sha256"].as_str().unwrap()]["result"];
    descriptors
        .iter()
        .find(|(_, descriptor)| **descriptor == result)
        .map(|(identity, _)| *identity)
        .unwrap()
}
pub fn validate_structured_conditional_loop_plan_0_4(value: &Value) -> Result<()> {
    let root = value
        .as_object()
        .ok_or("$: conditional loop plan members differ")?;
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "arguments",
            "limits",
            "max_iterations",
            "module",
            "plan_sha256",
            "predicate",
            "read_only",
            "schema",
            "state_index",
            "step",
        ])
    {
        return Err("$: conditional loop plan members differ".into());
    }
    if value["schema"] != "ailig.structured-conditional-loop-plan/0.4" || value["read_only"] != true
    {
        return Err("$.schema: unsupported conditional loop plan".into());
    }
    let module = &value["module"];
    validate_structured_linked_module_0_3(module)?;
    validate_structured_linked_execution_limits_0_3(&value["limits"])?;
    let predicate = value["predicate"]
        .as_str()
        .ok_or("$.predicate: predicate and step must be exported entrypoints")?;
    let step = value["step"]
        .as_str()
        .ok_or("$.predicate: predicate and step must be exported entrypoints")?;
    let entrypoints = module["entrypoints"].as_array().unwrap();
    if !entrypoints.iter().any(|item| item == predicate)
        || !entrypoints.iter().any(|item| item == step)
    {
        return Err("$.predicate: predicate and step must be exported entrypoints".into());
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
    let maximum = value["max_iterations"]
        .as_u64()
        .ok_or("$.max_iterations: must be a u32")?;
    if state_index > u32::MAX as u64 {
        return Err("$.state_index: must be a u32".into());
    }
    if maximum > u32::MAX as u64 {
        return Err("$.max_iterations: must be a u32".into());
    }
    if state_index as usize >= arguments.len() {
        return Err("$.state_index: state argument is absent".into());
    }
    if !(1..=65_536).contains(&maximum) {
        return Err("$.max_iterations: conditional loop fuel is invalid".into());
    }
    let step_parameters = parameters(module, step);
    let predicate_parameters = parameters(module, predicate);
    if step_parameters.as_array().unwrap().len() != arguments.len()
        || predicate_parameters != step_parameters
    {
        return Err("$.arguments: predicate and step parameter contracts differ".into());
    }
    let state_type = step_parameters.as_array().unwrap()[state_index as usize]["type_sha256"]
        .as_str()
        .unwrap();
    if arguments[state_index as usize]["type_sha256"] != state_type
        || result_identity(module, step) != state_type
    {
        return Err("$.step: step must preserve state type".into());
    }
    let boolean = module["interface"]["types"]
        .as_array()
        .unwrap()
        .iter()
        .find(|item| item["type"] == json!({"kind":"primitive","name":"bool"}))
        .unwrap()["type_sha256"]
        .as_str()
        .unwrap();
    if result_identity(module, predicate) != boolean {
        return Err("$.predicate: predicate must return bool".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("plan_sha256");
    if value["plan_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.plan_sha256: conditional loop plan identity mismatch".into());
    }
    Ok(())
}
pub fn execute_structured_conditional_loop_plan_0_4(value: &Value) -> Result<Value> {
    validate_structured_conditional_loop_plan_0_4(value)?;
    let mut arguments = value["arguments"].as_array().unwrap().clone();
    let mut checks = Vec::new();
    let mut consumed = 0;
    let mut status = "fuel-exhausted";
    let maximum = value["max_iterations"].as_u64().unwrap();
    let state_index = value["state_index"].as_u64().unwrap() as usize;
    for iteration in 0..=maximum {
        let predicate = execute_structured_linked_module_bounded_0_3(
            &value["module"],
            value["predicate"].as_str().unwrap(),
            &arguments,
            &value["limits"],
        )?;
        let condition = predicate["result"]["value"].as_bool().unwrap();
        let mut check = json!({"iteration":iteration,"input_sha256":canonical_hash(&Value::Array(arguments.clone()))?,"predicate_execution_sha256":predicate["execution_sha256"],"condition":condition,"step_execution_sha256":Value::Null,"result":Value::Null});
        if !condition {
            status = "completed";
            checks.push(check);
            break;
        }
        if iteration == maximum {
            checks.push(check);
            break;
        }
        let step = execute_structured_linked_module_bounded_0_3(
            &value["module"],
            value["step"].as_str().unwrap(),
            &arguments,
            &value["limits"],
        )?;
        arguments[state_index] = step["result"].clone();
        check["step_execution_sha256"] = step["execution_sha256"].clone();
        check["result"] = step["result"].clone();
        checks.push(check);
        consumed += 1
    }
    let mut outcome = json!({"schema":"ailig.structured-conditional-loop-outcome/0.4","plan_sha256":value["plan_sha256"],"status":status,"fuel_consumed":consumed,"fuel_remaining":maximum-consumed,"checks":checks,"final_arguments":arguments,"final_result":arguments[state_index],"read_only":true});
    outcome["execution_sha256"] = json!(canonical_hash(&outcome)?);
    Ok(outcome)
}
