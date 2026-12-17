//! Rebuild pure providers and link each layer using only its direct imports.
use super::{forbidden, replay_snapshot, signed, text};
use crate::{Result, canonical_hash, g_structured_linker_0_3::imported_packages};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

fn provider(linked: &Value) -> Result<&str> {
    let exports = linked["entrypoints"].as_array().ok_or("missing exports")?;
    if exports.len() != 1
        || linked["bodies"].as_array().unwrap().iter().any(|body| {
            body["blocks"].as_array().unwrap().iter().any(|block| {
                block["operations"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .any(|op| op["op"] == "call.table")
            })
        })
    {
        return Err("expected one export and direct provider calls".into());
    }
    exports[0].as_str().ok_or_else(|| "invalid export".into())
}

struct Graph<'a> {
    sources: &'a Map<String, Value>,
    resolved: BTreeMap<String, Value>,
    active: BTreeSet<String>,
    visited: BTreeSet<String>,
    layers: BTreeMap<String, String>,
}

impl Graph<'_> {
    fn visit(&mut self, source: &str, identity: &str) -> Result<Value> {
        if source.len() > 65536 || forbidden(&source.replace("\r\n", "\n")) {
            return Err("invalid source".into());
        }
        let packages = imported_packages(source)?;
        let mut direct = BTreeMap::new();
        let mut functions = BTreeSet::new();
        let mut deps = Vec::new();
        let mut count = 0;
        for name in packages {
            if !self.resolved.contains_key(&name) {
                if !self.active.insert(name.clone()) {
                    return Err("dependency cycle".into());
                }
                let child = self
                    .sources
                    .get(&name)
                    .ok_or("unknown dependency")?
                    .as_str()
                    .ok_or("invalid intermediate")?;
                let key = canonical_hash(&json!({"package":name,"source":child}))?;
                let mut layer = self.visit(child, &key)?;
                self.active.remove(&name);
                let linked = layer["link"]["linked"].take();
                provider(&linked)?;
                let hash = text(&layer["link"], "link_sha256")?;
                self.layers.insert(name.clone(), hash.to_owned());
                self.resolved.insert(
                    name.clone(),
                    json!({"linked":linked,"artifact_sha256":hash}),
                );
            }
            let artifact = &self.resolved[&name];
            let bodies = artifact["linked"]["bodies"]
                .as_array()
                .ok_or("missing bodies")?;
            count += bodies.len();
            if !self.sources.is_empty() && count > 64 {
                return Err("dependency expansion limit".into());
            }
            for body in bodies {
                functions.insert(format!("{}.{}", name, text(body, "function")?));
            }
            deps.push(json!({"name":name,"artifact_sha256":artifact["artifact_sha256"]}));
            self.visited.insert(name.clone());
            direct.insert(name, artifact.clone());
        }
        let lock = crate::build_structured_package_lock_0_3(identity, &Value::Array(deps))?;
        let link = crate::link_g_structured_packages_0_3(source, &lock, &direct)?;
        let mut imports = BTreeSet::new();
        for item in link["imports"].as_array().ok_or("missing imports")? {
            if !imports.insert(text(item, "symbol")?) {
                return Err("duplicate import".into());
            }
        }
        for body in link["linked"]["bodies"].as_array().unwrap() {
            if functions.contains(text(body, "function")?) {
                continue;
            }
            for block in body["blocks"].as_array().unwrap() {
                for op in block["operations"].as_array().unwrap() {
                    for target in op
                        .get("callee")
                        .into_iter()
                        .chain(op["callees"].as_array().into_iter().flatten())
                    {
                        let name = target.as_str().ok_or("invalid target")?;
                        if functions.contains(name) && !imports.contains(name) {
                            return Err("undeclared dependency".into());
                        }
                    }
                }
            }
        }
        Ok(json!({"lock":lock,"link":link}))
    }
}

pub fn link_workspace(request: &Value) -> Result<Value> {
    let root = text(request, "root")?;
    let empty = Map::new();
    let sources = match &request["intermediates"] {
        Value::Null => &empty,
        v => v.as_object().ok_or("invalid intermediates")?,
    };
    let packages = request["packages"].as_object().ok_or("invalid packages")?;
    let snapshots = request["snapshots"].as_array().ok_or("invalid snapshots")?;
    if snapshots.is_empty()
        || snapshots.len() + sources.len() > 16
        || snapshots.len() != packages.len()
    {
        return Err("invalid inventory".into());
    }
    let limits = signed(
        json!({"schema":"ailig.structured-linked-execution-limits/0.3","max_call_depth":16,"max_operations":1024,"max_trace_entries":2048,"max_argument_bytes":65536,"max_live_value_bytes":262144,"read_only":true}),
        "limits_sha256",
    )?;
    let mut graph = Graph {
        sources,
        resolved: BTreeMap::new(),
        active: BTreeSet::new(),
        visited: BTreeSet::new(),
        layers: BTreeMap::new(),
    };
    let mut revisions = json!({});
    for snap in snapshots {
        let linked = replay_snapshot(snap)?;
        let module = text(&linked["interface"], "module")?;
        let name = text(&request["packages"], module)?;
        if graph.resolved.contains_key(name) || sources.contains_key(name) {
            return Err("duplicate package".into());
        }
        let source = text(snap, "source")?;
        let manifest = crate::build_structured_project_manifest_0_3(
            "provider",
            "src/main.ailig",
            &format!("{:x}", Sha256::digest(source.as_bytes())),
            provider(&linked)?,
            &limits,
            &json!([]),
        )?;
        let artifact = crate::build_structured_runtime_artifact_0_3(
            &crate::build_structured_project_0_3(&manifest, source)?,
        )?;
        if artifact["linked"] != linked {
            return Err("provider mismatch".into());
        }
        graph.resolved.insert(name.into(), artifact);
        revisions[module] = snap["snapshot_sha256"].clone();
    }
    let identity = canonical_hash(
        &json!({"root":root,"revision":canonical_hash(&revisions)?,"packages":packages}),
    )?;
    let mut workspace = graph.visit(root, &identity)?;
    if graph.visited.len() != packages.len() + sources.len() {
        return Err("unreachable dependency".into());
    }
    if !sources.is_empty() {
        workspace["layers"] = json!(graph.layers);
    }
    Ok(workspace)
}
