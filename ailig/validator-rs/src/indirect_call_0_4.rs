//! Typed immutable indirect-call tables, without native addresses.
use crate::Result;
use serde_json::{Map, Value, json};
use std::collections::BTreeMap;

pub(crate) fn targets(operation: &Value) -> Result<Vec<&str>> {
    let names = operation["callees"]
        .as_array()
        .ok_or("invalid indirect targets")?;
    if names.is_empty() || names.len() > 64 {
        return Err("invalid indirect targets".into());
    }
    let names = names
        .iter()
        .map(|n| n.as_str().ok_or("invalid indirect target".to_string()))
        .collect::<Result<Vec<_>>>()?;
    if names.windows(2).any(|n| n[0] >= n[1]) {
        return Err("indirect targets must be sorted unique".into());
    }
    Ok(names)
}
pub(crate) fn signature(
    operation: &Map<String, Value>,
    interface: &Map<String, Value>,
    descriptors: &BTreeMap<String, Value>,
    function: &str,
    inputs: (&[&str], &[&str]),
    outputs: (&[&str], &[&str]),
) -> Result<bool> {
    let wrapped = Value::Object(operation.clone());
    let names = targets(&wrapped)?;
    if !matches!(
        interface["profile"].as_str(),
        Some("pure" | "hosted" | "systems" | "freestanding")
    ) || names.contains(&function)
    {
        return Ok(false);
    }
    let declarations = interface["functions"].as_array().unwrap();
    let mut signatures = Vec::new();
    for name in names {
        let Some(decl) = declarations.iter().find(|d| d["name"] == name) else {
            return Ok(false);
        };
        signatures.push(&descriptors[decl["type_sha256"].as_str().unwrap()]);
    }
    let sig = signatures[0];
    if signatures.iter().any(|s| *s != sig) || sig["effects"] != json!([]) || sig["abi"] != "ailig"
    {
        return Ok(false);
    }
    let params = sig["parameters"].as_array().unwrap();
    let mut expected = (0..params.len())
        .map(|i| format!("arg{i:04}"))
        .collect::<Vec<_>>();
    expected.push("selector".into());
    Ok(inputs
        .0
        .iter()
        .copied()
        .eq(expected.iter().map(String::as_str))
        && inputs.1.len() == params.len() + 1
        && inputs.1[..params.len()]
            .iter()
            .zip(params)
            .all(|(id, node)| descriptors[*id] == *node)
        && descriptors[inputs.1[params.len()]] == json!({"kind":"primitive","name":"u32"})
        && outputs.0 == ["value"]
        && outputs.1.len() == 1
        && descriptors[outputs.1[0]] == sig["result"])
}
pub(crate) fn choose<'a>(operation: &'a Value, selector: &Value) -> Result<&'a str> {
    let names = targets(operation)?;
    let index = selector
        .as_u64()
        .and_then(|n| usize::try_from(n).ok())
        .ok_or("indirect selector outside table")?;
    names
        .get(index)
        .copied()
        .ok_or("indirect selector outside table".into())
}

pub(crate) fn contains(module: &Value) -> bool {
    module["bodies"].as_array().unwrap().iter().any(|body| {
        body["blocks"].as_array().unwrap().iter().any(|block| {
            block["operations"]
                .as_array()
                .unwrap()
                .iter()
                .any(|op| op["op"] == "call.table")
        })
    })
}
