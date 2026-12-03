//! Conditional loops guarded by persistent temporal-memory invariants 0.4.
use crate::memory_stateful_program_0_4::execute_memory_stateful_value_program_0_4;
use crate::{
    Result, canonical_hash, execute_structured_conditional_loop_plan_0_4,
    prove_structured_memory_loop_invariant_0_4, validate_structured_conditional_loop_plan_0_4,
    validate_structured_memory_loop_invariant_plan_0_4,
};
use serde_json::{Value, json};
use std::collections::BTreeSet;

pub fn validate_structured_memory_conditional_loop_plan_0_4(value: &Value) -> Result<()> {
    let root = value
        .as_object()
        .ok_or("$: memory conditional loop plan members differ")?;
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "loop",
            "memory_invariant",
            "plan_sha256",
            "read_only",
            "schema",
        ])
    {
        return Err("$: memory conditional loop plan members differ".into());
    }
    if value["schema"] != "ailig.structured-memory-conditional-loop-plan/0.4"
        || value["read_only"] != true
    {
        return Err("$.schema: unsupported memory conditional loop plan".into());
    }
    validate_structured_conditional_loop_plan_0_4(&value["loop"])?;
    validate_structured_memory_loop_invariant_plan_0_4(&value["memory_invariant"])?;
    if value["memory_invariant"]["schedule"]["module"] != value["loop"]["module"] {
        return Err(
            "$.memory_invariant.schedule.module: invariant must prove the executed loop module"
                .into(),
        );
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("plan_sha256");
    if value["plan_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.plan_sha256: memory conditional loop identity mismatch".into());
    }
    Ok(())
}

fn execute_guarded_loop(value: &Value) -> Result<(Value, Value)> {
    let proof = prove_structured_memory_loop_invariant_0_4(&value["memory_invariant"])?;
    let outcome = execute_structured_conditional_loop_plan_0_4(&value["loop"])?;
    Ok((proof, outcome))
}

pub fn execute_structured_memory_conditional_loop_plan_0_4(value: &Value) -> Result<Value> {
    if value["schema"] == "ailig.structured-memory-stateful-loop-plan/0.4" {
        return execute_structured_memory_stateful_loop_plan_0_4(value);
    }
    validate_structured_memory_conditional_loop_plan_0_4(value)?;
    let (proof, outcome) = execute_guarded_loop(value)?;
    let mut receipt = json!({
        "schema":"ailig.structured-memory-conditional-loop-outcome/0.4",
        "plan_sha256":value["plan_sha256"],
        "memory_proof_sha256":proof["proof_sha256"],
        "loop_execution_sha256":outcome["execution_sha256"],
        "status":outcome["status"],
        "fuel_consumed":outcome["fuel_consumed"],
        "final_result":outcome["final_result"],
        "memory_proof":proof,
        "loop_outcome":outcome,
        "read_only":true
    });
    receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}

fn validate_structured_memory_stateful_loop_plan_0_4(value: &Value) -> Result<()> {
    let root = value
        .as_object()
        .ok_or("$: stateful memory loop plan members differ")?;
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "accesses",
            "allocations",
            "initial_regions",
            "interface",
            "loop",
            "plan_sha256",
            "read_only",
            "schema",
            "write_operation_id",
        ])
    {
        return Err("$: stateful memory loop plan members differ".into());
    }
    if value["schema"] != "ailig.structured-memory-stateful-loop-plan/0.4"
        || value["read_only"] != true
    {
        return Err("$.schema: unsupported stateful memory loop plan".into());
    }
    validate_structured_memory_conditional_loop_plan_0_4(&value["loop"])?;
    for key in ["allocations", "accesses", "initial_regions"] {
        if !value[key].is_array() {
            return Err(format!("$.{key}: must be an array"));
        }
    }
    let operation_id = value["write_operation_id"]
        .as_str()
        .filter(|value| !value.is_empty())
        .ok_or("$.write_operation_id: must be a non-empty string")?;
    let step = value["loop"]["loop"]["step"]
        .as_str()
        .ok_or("$.loop.loop.step: invalid step")?;
    let placements = value["loop"]["memory_invariant"]["schedule"]["placements"]
        .as_array()
        .ok_or("$.loop.memory_invariant.schedule.placements: invalid placements")?;
    let matching = placements
        .iter()
        .filter(|placement| {
            placement["function"] == step
                && placement["operation"]["id"] == operation_id
                && placement["operation"]["op"] == "memory.write"
        })
        .count();
    if matching != 1 {
        return Err(
            "$.write_operation_id: must identify exactly one scheduled step memory.write".into(),
        );
    }
    let has_access = value["accesses"]
        .as_array()
        .unwrap()
        .iter()
        .any(|access| access["operation_id"] == operation_id);
    if !has_access {
        return Err("$.accesses: scheduled write requires a typed access".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("plan_sha256");
    if value["plan_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.plan_sha256: stateful memory loop identity mismatch".into());
    }
    Ok(())
}

fn execute_structured_memory_stateful_loop_plan_0_4(value: &Value) -> Result<Value> {
    validate_structured_memory_stateful_loop_plan_0_4(value)?;
    let guarded = &value["loop"];
    let (proof, loop_outcome) = execute_guarded_loop(guarded)?;
    let schedule = &guarded["memory_invariant"]["schedule"];
    let mut current_state = guarded["memory_invariant"]["initial_state"].clone();
    let mut current_regions = value["initial_regions"].clone();
    let step = guarded["loop"]["step"]
        .as_str()
        .ok_or("$.loop.loop.step: invalid step")?;
    let operations = schedule["placements"]
        .as_array()
        .ok_or("$.loop.memory_invariant.schedule.placements: invalid placements")?
        .iter()
        .filter(|placement| placement["function"] == step)
        .map(|placement| placement["operation"].clone())
        .collect::<Vec<_>>();
    if operations.is_empty() {
        return Err("$.loop.memory_invariant.schedule: step has no memory operations".into());
    }
    let operation_ids = operations
        .iter()
        .filter_map(|operation| operation["id"].as_str())
        .collect::<BTreeSet<_>>();
    let accesses = value["accesses"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|access| {
            access["operation_id"]
                .as_str()
                .is_some_and(|identity| operation_ids.contains(identity))
        })
        .cloned()
        .collect::<Vec<_>>();
    let write_operation_id = value["write_operation_id"]
        .as_str()
        .ok_or("$.write_operation_id: invalid")?;
    let write_access = accesses
        .iter()
        .find(|access| access["operation_id"] == write_operation_id)
        .ok_or("$.accesses: scheduled write requires a typed access")?;

    let checks = loop_outcome["checks"]
        .as_array()
        .ok_or("loop outcome checks are invalid")?;
    let mut iterations = Vec::new();
    for check in checks {
        if check["step_execution_sha256"].is_null() {
            continue;
        }
        let result = &check["result"];
        if result["type_sha256"] != write_access["type_sha256"] {
            return Err(
                "$.write_operation_id: step result type differs from memory write type".into(),
            );
        }
        let mut stateful = json!({
            "schema":"ailig.memory-stateful-program/0.4",
            "memory":schedule["memory"],
            "initial_state":current_state,
            "operations":operations,
            "read_only":true
        });
        stateful["program_sha256"] = json!(canonical_hash(&stateful)?);
        let mut value_program = json!({
            "schema":"ailig.memory-stateful-value-program/0.4",
            "stateful_program":stateful,
            "interface":value["interface"],
            "allocations":value["allocations"],
            "accesses":accesses,
            "initial_regions":current_regions,
            "writes":[{"operation_id":write_operation_id,"value":result["value"]}],
            "read_only":true
        });
        value_program["value_program_sha256"] = json!(canonical_hash(&value_program)?);
        let receipt = execute_memory_stateful_value_program_0_4(&value_program)?;
        current_state = receipt["final_state"].clone();
        current_regions = receipt["final_regions"].clone();
        iterations.push(json!({
            "iteration":check["iteration"],
            "step_execution_sha256":check["step_execution_sha256"],
            "value_execution_sha256":receipt["execution_sha256"],
            "written_value":result
        }));
    }
    let mut receipt = json!({
        "schema":"ailig.structured-memory-stateful-loop-outcome/0.4",
        "plan_sha256":value["plan_sha256"],
        "memory_proof_sha256":proof["proof_sha256"],
        "loop_execution_sha256":loop_outcome["execution_sha256"],
        "status":loop_outcome["status"],
        "fuel_consumed":loop_outcome["fuel_consumed"],
        "iterations":iterations,
        "final_result":loop_outcome["final_result"],
        "final_state":current_state,
        "final_regions":current_regions,
        "read_only":true
    });
    receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}
