//! Bottom-up DAG order without host recursion.
use crate::Result;
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

pub(crate) fn order(
    edges: &BTreeMap<String, Vec<String>>,
    path: &str,
    subject: &str,
) -> Result<Vec<String>> {
    let mut parents = edges
        .keys()
        .map(|n| (n.clone(), Vec::<String>::new()))
        .collect::<BTreeMap<_, _>>();
    let mut remaining = edges
        .iter()
        .map(|(n, c)| (n.clone(), c.len()))
        .collect::<BTreeMap<_, _>>();
    for (parent, children) in edges {
        for child in children {
            parents
                .get_mut(child)
                .ok_or_else(|| format!("{path}: graph target is missing"))?
                .push(parent.clone());
        }
    }
    let mut ready = edges
        .keys()
        .filter(|n| remaining[*n] == 0)
        .cloned()
        .collect::<BTreeSet<_>>();
    let mut ordered = Vec::new();
    while let Some(child) = ready.pop_first() {
        for parent in &parents[&child] {
            let pending = remaining.get_mut(parent).unwrap();
            *pending -= 1;
            if *pending == 0 {
                ready.insert(parent.clone());
            }
        }
        ordered.push(child);
    }
    if ordered.len() != edges.len() {
        return Err(format!("{path}: {subject} must be acyclic"));
    }
    Ok(ordered)
}
pub(crate) fn blocks(body: &Value) -> Result<Vec<String>> {
    let edges = body["blocks"]
        .as_array()
        .unwrap()
        .iter()
        .map(|block| {
            let term = &block["terminator"];
            let children = match term["kind"].as_str().unwrap() {
                "jump" => vec![term["target"].as_str().unwrap().to_owned()],
                "branch" => vec![
                    term["true_target"].as_str().unwrap().to_owned(),
                    term["false_target"].as_str().unwrap().to_owned(),
                ],
                _ => vec![],
            };
            (block["name"].as_str().unwrap().to_owned(), children)
        })
        .collect();
    order(&edges, "$.blocks", "block graph")
}
pub(crate) fn functions(bodies: &BTreeMap<String, &Value>, roots: &[Value]) -> Result<Vec<String>> {
    let edges = bodies
        .iter()
        .map(|(name, body)| {
            let mut children = Vec::new();
            for block in body["blocks"].as_array().unwrap() {
                for op in block["operations"].as_array().unwrap() {
                    if op["op"] == "call.pure" {
                        children.push(op["callee"].as_str().unwrap().to_owned());
                    } else if op["op"] == "call.table" {
                        children.extend(
                            op["callees"]
                                .as_array()
                                .unwrap()
                                .iter()
                                .map(|n| n.as_str().unwrap().to_owned()),
                        );
                    }
                }
            }
            (name.clone(), children)
        })
        .collect();
    let edges: BTreeMap<String, Vec<String>> = edges;
    let mut needed = BTreeSet::new();
    let mut pending = roots
        .iter()
        .map(|v| v.as_str().unwrap().to_owned())
        .collect::<Vec<_>>();
    while let Some(name) = pending.pop() {
        if !needed.insert(name.clone()) {
            continue;
        }
        pending.extend(edges[&name].iter().cloned());
    }
    let edges = edges
        .into_iter()
        .filter(|(n, _)| needed.contains(n))
        .collect();
    order(&edges, "$.bodies", "structured call graph")
}
