//! Finite named graph bindings and typed relative indices, not raw pointers.
use crate::Result;
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

pub(crate) const OPS: &[&str] = &[
    "graph.length",
    "graph.empty",
    "graph.append",
    "graph.ref",
    "graph.get",
    "graph.set",
];

pub(crate) fn ports(op: &str) -> Option<&'static [&'static str]> {
    match op {
        "graph.length" => Some(&["graph"]),
        "graph.empty" => Some(&[]),
        "graph.append" => Some(&["graph", "node"]),
        "graph.ref" => Some(&["graph", "index"]),
        "graph.get" => Some(&["graph", "reference"]),
        "graph.set" => Some(&["graph", "node", "reference"]),
        _ => None,
    }
}
fn transform(body: &Value, edge: &Value) -> Result<Value> {
    fn visit(
        node: &Value,
        edge: &Value,
        depth: usize,
        count: &mut usize,
        edges: &mut usize,
    ) -> Result<Value> {
        *count += 1;
        if *count > 128 || depth > 16 {
            return Err("graph body exceeds structural policy".into());
        }
        let object = node.as_object().ok_or("invalid graph body")?;
        let kind = node["kind"].as_str().ok_or("invalid graph kind")?;
        if kind == "graph-edge" {
            *edges += 1;
            if object.len() != 1 || *edges > 16 {
                return Err("invalid graph edge or more than 16 edge positions".into());
            }
            return Ok(edge.clone());
        }
        if ![
            "primitive",
            "bytes",
            "string",
            "array",
            "tuple",
            "record",
            "variant",
            "option",
            "result",
        ]
        .contains(&kind)
        {
            return Err("unsupported graph body constructor".into());
        }
        let mut result = node.clone();
        match kind {
            "array" | "option" => {
                if kind == "array" && node["length"].as_u64().is_none_or(|n| n > 256) {
                    return Err("graph array length exceeds 256".into());
                }
                let key = if kind == "array" { "element" } else { "value" };
                result[key] = visit(&node[key], edge, depth + 1, count, edges)?;
            }
            "tuple" => {
                let items = node["elements"].as_array().ok_or("invalid graph tuple")?;
                if items.len() > 128 {
                    return Err("invalid graph tuple".into());
                }
                result["elements"] = json!(
                    items
                        .iter()
                        .map(|n| visit(n, edge, depth + 1, count, edges))
                        .collect::<Result<Vec<_>>>()?
                );
            }
            "record" | "variant" => {
                let key = if kind == "record" { "fields" } else { "cases" };
                let items = node[key].as_array().ok_or("invalid graph members")?;
                if items.len() > 128 {
                    return Err("invalid graph members".into());
                }
                let mut fields = Vec::new();
                for item in items {
                    if !item.is_object() {
                        return Err("invalid graph member".into());
                    }
                    let mut field = item.clone();
                    field["type"] = visit(&item["type"], edge, depth + 1, count, edges)?;
                    fields.push(field);
                }
                result[key] = json!(fields);
            }
            "result" => {
                for key in ["ok", "error"] {
                    result[key] = visit(&node[key], edge, depth + 1, count, edges)?;
                }
            }
            _ => {}
        }
        Ok(result)
    }
    visit(body, edge, 0, &mut 0, &mut 0)
}
fn body_width(node: &Value) -> Option<u64> {
    match node["kind"].as_str()? {
        "graph-edge" => Some(4),
        "primitive" => match node["name"].as_str()? {
            "bool" => Some(1),
            "char" => Some(4),
            "u8" | "i8" => Some(1),
            "u16" | "i16" => Some(2),
            "u32" | "i32" | "f32" => Some(4),
            "u64" | "i64" | "f64" => Some(8),
            "u128" | "i128" => Some(16),
            _ => None,
        },
        "bytes" => node["max_bytes"].as_u64(),
        "string" => node["max_utf8_bytes"].as_u64(),
        "array" => body_width(&node["element"])?.checked_mul(node["length"].as_u64()?),
        "tuple" => node["elements"]
            .as_array()?
            .iter()
            .try_fold(0u64, |n, v| n.checked_add(body_width(v)?)),
        "record" => node["fields"]
            .as_array()?
            .iter()
            .try_fold(0u64, |n, v| n.checked_add(body_width(&v["type"])?)),
        "variant" => node["cases"]
            .as_array()?
            .iter()
            .map(|v| body_width(&v["type"]))
            .collect::<Option<Vec<_>>>()?
            .into_iter()
            .max()
            .unwrap_or(0)
            .checked_add(1),
        "option" => body_width(&node["value"])?.checked_add(1),
        "result" => body_width(&node["ok"])?
            .max(body_width(&node["error"])?)
            .checked_add(1),
        _ => None,
    }
}
pub(crate) fn validate_type(node: &Value) -> Result<()> {
    let object = node.as_object().ok_or("invalid graph binding")?;
    let keys = object.keys().map(String::as_str).collect::<BTreeSet<_>>();
    if keys != BTreeSet::from(["kind", "name", "capacity", "body"])
        || !matches!(node["kind"].as_str(), Some("graph" | "graph-ref"))
    {
        return Err("graph binding members differ".into());
    }
    let name = node["name"].as_str().ok_or("invalid graph name")?;
    if name.is_empty()
        || name.len() > 96
        || !name.as_bytes()[0].is_ascii_lowercase()
        || !name
            .bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || b"._-".contains(&c))
    {
        return Err("invalid graph name".into());
    }
    if node["capacity"]
        .as_u64()
        .is_none_or(|n| !(1..=64).contains(&n))
    {
        return Err("graph capacity outside 1..64".into());
    }
    if !matches!(node["body"]["kind"].as_str(), Some("record" | "variant")) {
        return Err("graph body must be a record or variant".into());
    }
    let ordinary = transform(&node["body"], &json!({"kind":"primitive","name":"u32"}))?;
    crate::type_system_0_2::validate_type_node(&ordinary, "pure", "$.graph.body", 0, 3)?;
    if serde_json::to_vec(&node["body"])
        .map_err(|e| e.to_string())?
        .len()
        > 4096
        || body_width(&node["body"]).is_none_or(|n| n > 1024)
    {
        return Err("graph body exceeds byte policy".into());
    }
    Ok(())
}
pub(crate) fn reference_type(node: &Value) -> Value {
    let mut result = node.clone();
    result["kind"] = json!("graph-ref");
    result
}
pub(crate) fn view_type(node: &Value) -> Result<Value> {
    validate_type(node)?;
    transform(&node["body"], &reference_type(node))
}
pub(crate) fn width(node: &Value) -> Option<u64> {
    if node["kind"] == "graph-ref" {
        Some(4)
    } else {
        body_width(&node["body"])?
            .checked_mul(node["capacity"].as_u64()?)?
            .checked_add(4)
    }
}
fn check_edges(value: &Value, node: &Value, count: usize) -> Result<()> {
    match node["kind"].as_str().unwrap() {
        "graph-edge" => {
            if value["index"].as_u64().is_none_or(|i| i >= count as u64) {
                return Err("dangling graph edge".into());
            }
        }
        "array" => {
            for item in value.as_array().unwrap() {
                check_edges(item, &node["element"], count)?;
            }
        }
        "tuple" => {
            for (item, child) in value
                .as_array()
                .unwrap()
                .iter()
                .zip(node["elements"].as_array().unwrap())
            {
                check_edges(item, child, count)?;
            }
        }
        "record" => {
            for field in node["fields"].as_array().unwrap() {
                check_edges(
                    &value[field["name"].as_str().unwrap()],
                    &field["type"],
                    count,
                )?;
            }
        }
        "variant" => {
            let child = node["cases"]
                .as_array()
                .unwrap()
                .iter()
                .find(|c| c["name"] == value["case"])
                .unwrap();
            check_edges(&value["value"], &child["type"], count)?;
        }
        "option" if value["case"] == "some" => check_edges(&value["value"], &node["value"], count)?,
        "result" => check_edges(
            &value["value"],
            &node[value["case"].as_str().unwrap()],
            count,
        )?,
        _ => {}
    }
    Ok(())
}
pub(crate) fn validate_value(value: &Value, node: &Value) -> Result<()> {
    let object = value.as_object().ok_or("invalid graph value")?;
    if node["kind"] == "graph-ref" {
        if object.len() != 1
            || value["index"]
                .as_u64()
                .is_none_or(|n| n >= node["capacity"].as_u64().unwrap())
        {
            return Err("graph reference index outside capacity".into());
        }
        return Ok(());
    }
    let nodes = value["nodes"].as_array().ok_or("invalid graph nodes")?;
    if object.len() != 1 || nodes.len() as u64 > node["capacity"].as_u64().unwrap() {
        return Err("graph nodes exceed capacity or shape".into());
    }
    let view = view_type(node)?;
    for item in nodes {
        crate::validate_typed_runtime_value_0_3(item, &view)?;
        check_edges(item, &node["body"], nodes.len())?;
    }
    Ok(())
}
pub(crate) fn signature(
    op: &str,
    names: &[&str],
    incoming: &[Value],
    out_names: &[&str],
    outgoing: &[Value],
) -> Result<bool> {
    let Some(expected) = ports(op) else {
        return Ok(false);
    };
    if names != expected || out_names != ["value"] || outgoing.len() != 1 {
        return Ok(false);
    }
    let Some(graph) = (if op == "graph.empty" {
        outgoing.first()
    } else {
        incoming.first()
    }) else {
        return Ok(false);
    };
    if graph["kind"] != "graph" {
        return Ok(false);
    }
    let reference = reference_type(graph);
    let view = view_type(graph)?;
    let (inputs, result) = match op {
        "graph.length" => (
            vec![graph.clone()],
            json!({"kind":"primitive","name":"u32"}),
        ),
        "graph.empty" => (vec![], graph.clone()),
        "graph.append" => (vec![graph.clone(), view], graph.clone()),
        "graph.ref" => (
            vec![graph.clone(), json!({"kind":"primitive","name":"u32"})],
            reference,
        ),
        "graph.get" => (vec![graph.clone(), reference], view),
        "graph.set" => (vec![graph.clone(), view, reference], graph.clone()),
        _ => unreachable!(),
    };
    Ok(incoming == inputs && outgoing == [result])
}
pub(crate) fn execute(op: &str, named: &BTreeMap<&str, Value>, node: &Value) -> Result<Value> {
    if op == "graph.empty" {
        return Ok(json!({"nodes":[]}));
    }
    let graph = &named["graph"];
    validate_value(graph, node)?;
    let nodes = graph["nodes"].as_array().unwrap();
    if op == "graph.length" {
        return Ok(json!(nodes.len()));
    }
    if op == "graph.append" {
        if nodes.len() as u64 == node["capacity"].as_u64().unwrap() {
            return Err("graph capacity exhausted".into());
        }
        let mut result = graph.clone();
        result["nodes"]
            .as_array_mut()
            .unwrap()
            .push(named["node"].clone());
        validate_value(&result, node)?;
        return Ok(result);
    }
    let index = if op == "graph.ref" {
        named["index"].as_u64()
    } else {
        named["reference"]["index"].as_u64()
    }
    .ok_or("invalid graph reference")?;
    if index >= nodes.len() as u64 {
        return Err("graph reference is absent".into());
    }
    match op {
        "graph.ref" => Ok(json!({"index":index})),
        "graph.get" => Ok(nodes[index as usize].clone()),
        "graph.set" => {
            let mut result = graph.clone();
            result["nodes"][index as usize] = named["node"].clone();
            validate_value(&result, node)?;
            Ok(result)
        }
        _ => Err("unknown graph operation".into()),
    }
}

pub(crate) fn contains(node: &Value) -> bool {
    let mut pending = vec![node];
    while let Some(value) = pending.pop() {
        match value {
            Value::Object(object) => {
                if matches!(value["kind"].as_str(), Some("graph" | "graph-ref")) {
                    return true;
                }
                pending.extend(object.values());
            }
            Value::Array(items) => pending.extend(items),
            _ => {}
        }
    }
    false
}
