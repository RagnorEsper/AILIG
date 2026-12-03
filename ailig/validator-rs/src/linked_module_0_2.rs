//! Content-addressed linked modules for executable multi-function CIR 0.2.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value, json};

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

fn exact_keys(item: &Map<String, Value>, expected: &[&str], path: &str) -> Result<()> {
    if item.len() != expected.len() || expected.iter().any(|key| !item.contains_key(*key)) {
        return Err(format!("{path}: invalid linked module keys"));
    }
    Ok(())
}

fn visit(
    name: &str,
    edges: &BTreeMap<String, BTreeSet<String>>,
    visiting: &mut BTreeSet<String>,
    visited: &mut BTreeSet<String>,
) -> Result<()> {
    if visiting.contains(name) {
        return Err("$.bodies: linked call graph must be acyclic".to_owned());
    }
    if visited.contains(name) {
        return Ok(());
    }
    visiting.insert(name.to_owned());
    for target in &edges[name] {
        visit(target, edges, visiting, visited)?;
    }
    visiting.remove(name);
    visited.insert(name.to_owned());
    Ok(())
}

pub fn validate_linked_module_0_2(value: &Value) -> Result<()> {
    let item = object(value, "$")?;
    exact_keys(
        item,
        &[
            "schema",
            "interface",
            "bodies",
            "entrypoints",
            "read_only",
            "linked_sha256",
        ],
        "$",
    )?;
    if text(&item["schema"], "$.schema")? != "ailig.linked-module/0.2"
        || item["read_only"].as_bool() != Some(true)
    {
        return Err("$.schema: unsupported linked module".to_owned());
    }
    crate::typed_module_0_2::validate_typed_module_interface(&item["interface"])?;
    let interface = object(&item["interface"], "$.interface")?;
    let declarations = array(&interface["functions"], "$.interface.functions")?
        .iter()
        .map(|raw| {
            let declaration = object(raw, "$.interface.functions[]")?;
            Ok((
                text(&declaration["name"], "$.interface.functions[].name")?.to_owned(),
                declaration["export"].as_bool() == Some(true),
            ))
        })
        .collect::<Result<Vec<_>>>()?;
    let raw_bodies = array(&item["bodies"], "$.bodies")?;
    if raw_bodies.is_empty() {
        return Err("$.bodies: must be nonempty".to_owned());
    }
    let mut bodies = BTreeMap::new();
    let mut body_order = Vec::new();
    for (index, body) in raw_bodies.iter().enumerate() {
        crate::typed_function_body_0_2::validate_typed_function_body(body)?;
        let body_object = object(body, &format!("$.bodies[{index}]"))?;
        if body_object["interface"] != item["interface"] {
            return Err(format!("$.bodies[{index}]: interface mismatch"));
        }
        let name = text(
            &body_object["function"],
            &format!("$.bodies[{index}].function"),
        )?
        .to_owned();
        if bodies.insert(name.clone(), body).is_some() {
            return Err(format!("$.bodies[{index}]: duplicate body"));
        }
        body_order.push(name);
    }
    let declaration_order = declarations
        .iter()
        .map(|(name, _)| name.clone())
        .collect::<Vec<_>>();
    if body_order != declaration_order {
        return Err("$.bodies: must exactly cover declarations in canonical order".to_owned());
    }
    let entrypoints = array(&item["entrypoints"], "$.entrypoints")?
        .iter()
        .map(|value| text(value, "$.entrypoints[]").map(str::to_owned))
        .collect::<Result<Vec<_>>>()?;
    let mut canonical_entrypoints = entrypoints.clone();
    canonical_entrypoints.sort();
    canonical_entrypoints.dedup();
    let exports = declarations
        .iter()
        .filter_map(|(name, export)| export.then_some(name))
        .collect::<BTreeSet<_>>();
    if entrypoints.is_empty()
        || entrypoints != canonical_entrypoints
        || entrypoints.iter().any(|name| !exports.contains(name))
    {
        return Err("$.entrypoints: must be nonempty exported functions".to_owned());
    }
    let mut edges = BTreeMap::<String, BTreeSet<String>>::new();
    for (name, body) in &bodies {
        let body = object(body, "$.bodies[]")?;
        let mut targets = BTreeSet::new();
        for raw in array(&body["operations"], "$.bodies[].operations")? {
            let operation = object(raw, "$.bodies[].operations[]")?;
            if operation["op"].as_str() == Some("call.pure") {
                let callee = text(&operation["callee"], "$.bodies[].operations[].callee")?;
                if !bodies.contains_key(callee) {
                    return Err(format!("$.bodies.{name}: call target body is missing"));
                }
                targets.insert(callee.to_owned());
            }
        }
        edges.insert(name.clone(), targets);
    }
    let mut visiting = BTreeSet::new();
    let mut visited = BTreeSet::new();
    for name in edges.keys() {
        visit(name, &edges, &mut visiting, &mut visited)?;
    }
    let declared = text(&item["linked_sha256"], "$.linked_sha256")?;
    let mut unsigned = item.clone();
    unsigned.remove("linked_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.linked_sha256: linked module identity mismatch".to_owned());
    }
    Ok(())
}

pub fn build_linked_module_0_2(
    interface: &Value,
    bodies: &BTreeMap<String, Value>,
    entrypoints: Option<&[String]>,
) -> Result<Value> {
    let interface_object = object(interface, "$.interface")?;
    let declarations = array(&interface_object["functions"], "$.interface.functions")?;
    let names = declarations
        .iter()
        .map(|raw| {
            let declaration = object(raw, "$.interface.functions[]")?;
            Ok(text(&declaration["name"], "$.interface.functions[].name")?.to_owned())
        })
        .collect::<Result<Vec<_>>>()?;
    let mut exports = declarations
        .iter()
        .filter_map(|raw| {
            let declaration = raw.as_object()?;
            (declaration["export"].as_bool() == Some(true))
                .then(|| declaration["name"].as_str().map(str::to_owned))
                .flatten()
        })
        .collect::<Vec<_>>();
    let mut selected = entrypoints.map_or_else(|| std::mem::take(&mut exports), <[String]>::to_vec);
    selected.sort();
    let body_values = names
        .iter()
        .map(|name| {
            bodies
                .get(name)
                .cloned()
                .ok_or_else(|| format!("missing body {name}"))
        })
        .collect::<Result<Vec<_>>>()?;
    let unsigned = json!({
        "schema": "ailig.linked-module/0.2",
        "interface": interface,
        "bodies": body_values,
        "entrypoints": selected,
        "read_only": true
    });
    let mut linked = unsigned;
    let identity = canonical_hash(&linked)?;
    linked
        .as_object_mut()
        .expect("linked module object")
        .insert("linked_sha256".to_owned(), Value::String(identity));
    validate_linked_module_0_2(&linked)?;
    Ok(linked)
}
