//! Binding from structured CIR locations to a linear typed memory schedule.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value};

use crate::{Result, canonical_hash};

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

fn identifier<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    let value = text(value, path)?;
    let valid = !value.is_empty()
        && value.len() <= 96
        && value.as_bytes()[0].is_ascii_lowercase()
        && value.bytes().all(|byte| {
            byte.is_ascii_lowercase() || byte.is_ascii_digit() || b"._-".contains(&byte)
        });
    if !valid {
        return Err(format!("{path}: invalid identifier"));
    }
    Ok(value)
}

pub fn validate_structured_memory_binding_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "module",
            "access_plan",
            "placements",
            "read_only",
            "binding_sha256",
        ],
        "$",
    )?;
    if root["schema"] != "ailig.structured-memory-binding/0.3" || root["read_only"] != true {
        return Err("$.schema: unsupported structured memory binding".into());
    }
    crate::structured_linked_0_3::validate_structured_linked_module_0_3(&root["module"])?;
    if crate::indirect_call_0_4::contains(&root["module"]) {
        return Err("indirect tables have no temporal memory lowering".into());
    }
    if crate::recursive_graph_0_4::contains(&root["module"]["interface"]["types"]) {
        return Err("recursive graphs have no temporal memory lowering".into());
    }
    crate::memory_access_plan_0_3::validate_memory_access_plan_0_3(&root["access_plan"])?;
    if root["module"]["interface"] != root["access_plan"]["interface"] {
        return Err("$.access_plan.interface: module and memory interfaces differ".into());
    }
    let mut bodies = BTreeMap::new();
    for body in array(&root["module"]["bodies"], "$.module.bodies")? {
        bodies.insert(text(&body["function"], "$.function")?, body);
    }
    let operations = array(
        &root["access_plan"]["program"]["operations"],
        "$.access_plan.program.operations",
    )?;
    let placements = array(&root["placements"], "$.placements")?;
    if placements.len() != operations.len() {
        return Err("$.placements: placements must cover every temporal operation".into());
    }
    let mut anchor = None;
    let mut identities = BTreeSet::new();
    for (index, (placement, operation)) in placements.iter().zip(operations).enumerate() {
        let path = format!("$.placements[{index}]");
        let placement = object(placement, &path)?;
        exact(
            placement,
            &["operation_id", "function", "block", "position"],
            &path,
        )?;
        let identity = identifier(&placement["operation_id"], &format!("{path}.operation_id"))?;
        let function = identifier(&placement["function"], &format!("{path}.function"))?;
        let block = identifier(&placement["block"], &format!("{path}.block"))?;
        if operation["id"].as_str() != Some(identity)
            || placement["position"].as_u64() != Some(index as u64)
        {
            return Err(format!(
                "{path}: placement differs from temporal program order"
            ));
        }
        if !identities.insert(identity) {
            return Err("$.placements: operation identities must be unique".into());
        }
        let body = bodies
            .get(function)
            .ok_or_else(|| format!("{path}.function: function body is absent"))?;
        let blocks = array(&body["blocks"], "$.blocks")?;
        if !blocks.iter().any(|candidate| candidate["name"] == block) {
            return Err(format!("{path}.block: block is absent"));
        }
        let current = (function, block);
        if let Some(expected) = anchor {
            if expected != current {
                return Err(format!(
                    "{path}: linear temporal program must use one structured block"
                ));
            }
        } else {
            anchor = Some(current);
        }
    }
    let (function, block) = anchor.ok_or("$.placements: must not be empty")?;
    let body = bodies[function];
    if body["entry_block"].as_str() != Some(block) {
        return Err("$.placements: memory schedule must anchor at the entry block".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("binding_sha256");
    if root["binding_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.binding_sha256: structured memory binding identity mismatch".into());
    }
    Ok(())
}
