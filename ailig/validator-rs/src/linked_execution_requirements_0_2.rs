//! Exact static resource requirements for acyclic pure linked modules.

use std::collections::BTreeMap;

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash, validate_linked_module_0_2};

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

pub fn validate_linked_execution_requirements_0_2(value: &Value) -> Result<()> {
    let item = object(value, "$")?;
    let expected = [
        "schema",
        "linked_sha256",
        "entrypoints",
        "read_only",
        "requirements_sha256",
    ];
    if item.len() != expected.len() || expected.iter().any(|key| !item.contains_key(*key)) {
        return Err("$: invalid linked execution requirement keys".to_owned());
    }
    if item["schema"] != "ailig.linked-execution-requirements/0.2" || item["read_only"] != true {
        return Err("$.schema: unsupported linked execution requirements".to_owned());
    }
    let raw_entrypoints = array(&item["entrypoints"], "$.entrypoints")?;
    if raw_entrypoints.is_empty() {
        return Err("$.entrypoints: must be nonempty".to_owned());
    }
    let mut names = Vec::new();
    for (index, raw) in raw_entrypoints.iter().enumerate() {
        let requirement = object(raw, &format!("$.entrypoints[{index}]"))?;
        let keys = [
            "name",
            "call_depth",
            "operations",
            "trace_entries",
            "argument_bytes",
            "peak_live_value_bytes",
        ];
        if requirement.len() != keys.len() || keys.iter().any(|key| !requirement.contains_key(*key))
        {
            return Err(format!(
                "$.entrypoints[{index}]: invalid entrypoint requirement"
            ));
        }
        names.push(text(&requirement["name"], "name")?.to_owned());
        let depth = requirement["call_depth"]
            .as_u64()
            .ok_or("call_depth must be positive")?;
        let operations = requirement["operations"]
            .as_u64()
            .ok_or("operations must be positive")?;
        let trace = requirement["trace_entries"]
            .as_u64()
            .ok_or("trace_entries must be positive")?;
        let argument_bytes = requirement["argument_bytes"]
            .as_u64()
            .ok_or("argument_bytes must be an integer")?;
        let peak = requirement["peak_live_value_bytes"]
            .as_u64()
            .ok_or("peak_live_value_bytes must be positive")?;
        if depth == 0
            || operations == 0
            || trace != operations
            || peak == 0
            || peak < argument_bytes
        {
            return Err(format!("$.entrypoints[{index}]: invalid exact cost"));
        }
    }
    let mut canonical = names.clone();
    canonical.sort();
    canonical.dedup();
    if names != canonical {
        return Err("$.entrypoints: must be unique and sorted".to_owned());
    }
    let declared = text(&item["requirements_sha256"], "$.requirements_sha256")?;
    let mut unsigned = item.clone();
    unsigned.remove("requirements_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.requirements_sha256: requirement identity mismatch".to_owned());
    }
    Ok(())
}

fn cost(
    name: &str,
    bodies: &BTreeMap<String, &Value>,
    widths: &BTreeMap<String, u64>,
    memo: &mut BTreeMap<String, (u64, u64, u64, u64)>,
) -> Result<(u64, u64, u64, u64)> {
    if let Some(value) = memo.get(name) {
        return Ok(*value);
    }
    let body = object(bodies[name], name)?;
    let raw_operations = array(&body["operations"], "operations")?;
    let mut operations = raw_operations.len() as u64;
    let mut depth = 1;
    let mut live = array(&body["parameters"], "parameters")?
        .iter()
        .map(|raw| {
            let parameter = object(raw, "parameter")?;
            let identity = text(&parameter["type_sha256"], "parameter.type_sha256")?;
            widths
                .get(identity)
                .copied()
                .ok_or_else(|| "parameter type has no semantic width".to_owned())
        })
        .collect::<Result<Vec<_>>>()?
        .into_iter()
        .sum::<u64>();
    let argument_bytes = live;
    let mut peak = live;
    for raw in raw_operations {
        let operation = object(raw, "operation")?;
        if operation["op"] == "call.pure" {
            let callee = text(&operation["callee"], "callee")?;
            let (child_depth, child_operations, _, child_peak) =
                cost(callee, bodies, widths, memo)?;
            depth = depth.max(1 + child_depth);
            operations = operations
                .checked_add(child_operations)
                .ok_or("static operation cost overflow")?;
            peak = peak.max(
                live.checked_add(child_peak)
                    .ok_or("static live-value cost overflow")?,
            );
        }
        let outputs = array(&operation["outputs"], "outputs")?;
        if let Some(raw_output) = outputs.first() {
            let output = object(raw_output, "output")?;
            let identity = text(&output["type_sha256"], "output.type_sha256")?;
            live = live
                .checked_add(
                    *widths
                        .get(identity)
                        .ok_or("output type has no semantic width")?,
                )
                .ok_or("static live-value cost overflow")?;
            peak = peak.max(live);
        }
    }
    memo.insert(name.to_owned(), (depth, operations, argument_bytes, peak));
    Ok((depth, operations, argument_bytes, peak))
}

pub fn build_linked_execution_requirements_0_2(linked: &Value) -> Result<Value> {
    validate_linked_module_0_2(linked)?;
    let mut bodies = BTreeMap::new();
    for body in array(&linked["bodies"], "$.bodies")? {
        bodies.insert(text(&body["function"], "body.function")?.to_owned(), body);
    }
    let mut widths = BTreeMap::new();
    for raw in array(&linked["interface"]["types"], "$.interface.types")? {
        let descriptor = object(raw, "descriptor")?;
        let node = object(&descriptor["type"], "descriptor.type")?;
        if node["kind"] == "primitive" {
            let width = match text(&node["name"], "type.name")? {
                "bool" => Some(1),
                "i32" => Some(4),
                "i64" => Some(8),
                _ => None,
            };
            if let Some(width) = width {
                widths.insert(
                    text(&descriptor["type_sha256"], "type_sha256")?.to_owned(),
                    width,
                );
            }
        }
    }
    let mut memo = BTreeMap::new();
    let entrypoints = array(&linked["entrypoints"], "$.entrypoints")?
        .iter()
        .map(|raw| {
            let name = text(raw, "entrypoint")?;
            let (depth, operations, argument_bytes, peak) =
                cost(name, &bodies, &widths, &mut memo)?;
            Ok(json!({
                "name": name,
                "call_depth": depth,
                "operations": operations,
                "trace_entries": operations
                ,"argument_bytes": argument_bytes
                ,"peak_live_value_bytes": peak
            }))
        })
        .collect::<Result<Vec<_>>>()?;
    let mut requirements = json!({
        "schema": "ailig.linked-execution-requirements/0.2",
        "linked_sha256": linked["linked_sha256"],
        "entrypoints": entrypoints,
        "read_only": true
    });
    let identity = canonical_hash(&requirements)?;
    requirements
        .as_object_mut()
        .expect("requirements object")
        .insert("requirements_sha256".to_owned(), Value::String(identity));
    validate_linked_execution_requirements_0_2(&requirements)?;
    Ok(requirements)
}
