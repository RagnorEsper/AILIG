//! Atomic relocation of closed groups of private functions.
use super::{index, replay_snapshot, revision, signed, text};
use crate::Result;
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn ranges(lines: &[&str]) -> Result<BTreeMap<String, (usize, usize)>> {
    let mut found = BTreeMap::new();
    let mut active = None;
    for (i, line) in lines.iter().enumerate() {
        let line = line.trim();
        if let Some(header) = line
            .strip_prefix("export fn ")
            .or_else(|| line.strip_prefix("fn "))
        {
            let (name, _) = header.split_once('(').ok_or("invalid declaration")?;
            active = Some((name.to_owned(), i));
        } else if line == "end"
            && let Some((name, start)) = active.take()
        {
            found.insert(name, (start, i + 1));
        }
    }
    Ok(found)
}

fn transfer(source: &str, destination: &str, names: &BTreeSet<String>) -> Result<(String, String)> {
    let mut left: Vec<_> = source.split('\n').collect();
    let mut right: Vec<_> = destination.split('\n').collect();
    let old = ranges(&left)?;
    let existing = ranges(&right)?;
    let last = existing
        .values()
        .map(|v| v.1)
        .max()
        .ok_or("empty destination")?;
    let mut inserts: BTreeMap<usize, Vec<&str>> = BTreeMap::new();
    let mut remove = Vec::new();
    for name in names {
        let &(start, end) = old.get(name).ok_or("missing function")?;
        let pos = existing
            .iter()
            .filter(|(k, _)| *k > name)
            .map(|(_, v)| v.0)
            .min()
            .unwrap_or(last);
        inserts
            .entry(pos)
            .or_default()
            .extend_from_slice(&left[start..end]);
        remove.push((start, end));
    }
    remove.sort_unstable();
    for (start, end) in remove.into_iter().rev() {
        left.drain(start..end);
    }
    for (pos, lines) in inserts.into_iter().rev() {
        right.splice(pos..pos, lines);
    }
    Ok((left.join("\n"), right.join("\n")))
}

pub(super) fn functions(linked: &Value) -> Result<BTreeMap<String, Value>> {
    let mut result = BTreeMap::new();
    let declarations = linked["interface"]["functions"]
        .as_array()
        .ok_or("missing interface")?;
    for body in linked["bodies"].as_array().ok_or("missing bodies")? {
        let name = text(body, "function")?;
        let decl = declarations
            .iter()
            .find(|f| f["name"] == name)
            .ok_or("missing signature")?;
        result.insert(
            name.into(),
            json!({"signature":decl,"entry":body["entry_block"],"blocks":body["blocks"]}),
        );
    }
    Ok(result)
}

fn closed_group(linked: &Value, names: &BTreeSet<String>) -> Result<()> {
    for body in linked["bodies"].as_array().ok_or("missing bodies")? {
        let moving = names.contains(text(body, "function")?);
        for block in body["blocks"].as_array().ok_or("missing blocks")? {
            for op in block["operations"].as_array().ok_or("missing operations")? {
                for target in op
                    .get("callee")
                    .into_iter()
                    .chain(op["callees"].as_array().into_iter().flatten())
                {
                    if names.contains(target.as_str().ok_or("invalid target")?) != moving {
                        return Err("move crosses a call boundary".into());
                    }
                }
            }
        }
    }
    Ok(())
}

fn key(module: &str, node: &Value) -> Result<[String; 4]> {
    Ok([
        module.into(),
        text(node, "function")?.into(),
        text(node, "block")?.into(),
        text(node, "operation")?.into(),
    ])
}

pub fn move_private(request: &Value) -> Result<Value> {
    let idx = index(request)?;
    let source = text(request, "source")?;
    let destination = text(request, "destination")?;
    if source == destination || text(request, "expected_revision")? != idx.base {
        return Err("invalid endpoints or stale move".into());
    }
    let items = request["names"].as_array().ok_or("invalid names")?;
    let names: BTreeSet<String> =
        serde_json::from_value(request["names"].clone()).map_err(|_| "invalid names")?;
    if !(1..=64).contains(&names.len())
        || names.len() != items.len()
        || names.iter().any(|n| {
            !idx.allowed
                .contains(&[source.to_owned(), destination.to_owned(), n.clone()])
        })
    {
        return Err("invalid move scope".into());
    }
    let left = idx.modules.get(source).ok_or("unknown source")?;
    let right = idx.modules.get(destination).ok_or("unknown destination")?;
    let a = replay_snapshot(left)?;
    let b = replay_snapshot(right)?;
    closed_group(&a, &names)?;
    let mut from = functions(&a)?;
    let mut to = functions(&b)?;
    for name in &names {
        let function = from.remove(name).ok_or("unknown function")?;
        if function["signature"]["export"] != false || to.insert(name.clone(), function).is_some() {
            return Err("export or collision".into());
        }
    }
    let (src, dst) = transfer(text(left, "source")?, text(right, "source")?, &names)?;
    let mut result = idx.modules.clone();
    for (module, code, old, expected) in [(source, src, a, from), (destination, dst, b, to)] {
        let (snap, linked) =
            super::super::compile_snapshot(&code, text(&idx.modules[module], "source_name")?)?;
        if linked["interface"]["module"] != module
            || linked["entrypoints"] != old["entrypoints"]
            || functions(&linked)? != expected
        {
            return Err("typed function drift".into());
        }
        result.insert(module.into(), snap);
    }
    let mut ids = BTreeMap::new();
    for (module, snap) in &result {
        for node in snap["nodes"].as_array().ok_or("missing nodes")? {
            ids.insert(key(module, node)?, text(node, "node_id")?);
        }
    }
    let mut nodes = BTreeMap::new();
    for (module, snap) in &idx.modules {
        for node in snap["nodes"].as_array().ok_or("missing nodes")? {
            let owner = if module == source && names.contains(text(node, "function")?) {
                destination
            } else {
                module
            };
            let id = ids.remove(&key(owner, node)?).ok_or("missing operation")?;
            nodes.insert(text(node, "node_id")?, id);
        }
    }
    if !ids.is_empty() {
        return Err("unmapped operations".into());
    }
    let receipt = signed(
        json!({"schema":"ailig.move/0.5","before":idx.base,"after":revision(&result)?,"source":source,"destination":destination,"names":names,"nodes":nodes}),
        "receipt_sha256",
    )?;
    Ok(json!({"snapshots":result.into_values().collect::<Vec<_>>(),"receipt":receipt}))
}

pub fn verify_move(request: &Value) -> Result<Value> {
    let expected = move_private(request)?;
    if request["report"] != expected {
        return Err("move replay mismatch".into());
    }
    Ok(expected)
}
