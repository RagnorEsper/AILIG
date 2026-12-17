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
    let limits = execution_limits()?;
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

type Site = [String; 3];

fn revision(modules: &BTreeMap<String, Value>) -> Result<String> {
    let mut hashes = json!({});
    for (name, snap) in modules {
        hashes[name] = snap["snapshot_sha256"].clone();
    }
    canonical_hash(&hashes)
}

fn site(value: &Value) -> Result<Site> {
    serde_json::from_value(value.clone()).map_err(|_| "invalid site".into())
}

fn execution_limits() -> Result<Value> {
    signed(
        json!({"schema":"ailig.structured-linked-execution-limits/0.3","max_call_depth":16,"max_operations":1024,"max_trace_entries":2048,"max_argument_bytes":65536,"max_live_value_bytes":262144,"read_only":true}),
        "limits_sha256",
    )
}

struct Index {
    modules: BTreeMap<String, Value>,
    sites: BTreeMap<Site, usize>,
    base: String,
    allowed: BTreeSet<Site>,
}

fn index(request: &Value) -> Result<Index> {
    let snapshots = request["snapshots"].as_array().ok_or("invalid snapshots")?;
    if !(1..=16).contains(&snapshots.len()) {
        return Err("invalid module count".into());
    }
    let mut modules = BTreeMap::new();
    let mut sites = BTreeMap::new();
    for snap in snapshots {
        let linked = replay_snapshot(snap)?;
        let name = text(&linked["interface"], "module")?.to_owned();
        if modules.insert(name.clone(), snap.clone()).is_some() {
            return Err("duplicate module".into());
        }
        let mapping = crate::build_g_structured_source_map_0_3(
            text(snap, "source")?,
            text(snap, "source_name")?,
        )?;
        for row in mapping["entries"].as_array().ok_or("invalid source map")? {
            if row["kind"] == "terminator" {
                let key = [
                    name.clone(),
                    text(row, "function")?.into(),
                    text(row, "block")?.into(),
                ];
                let index = row["line"]
                    .as_u64()
                    .and_then(|n| n.checked_sub(1))
                    .ok_or("invalid line")?;
                sites.insert(key, index as usize);
            }
        }
    }
    let base = revision(&modules)?;
    let allowed = request["allowed"]
        .as_array()
        .ok_or("invalid scope")?
        .iter()
        .map(site)
        .collect::<Result<BTreeSet<_>>>()?;

    Ok(Index {
        modules,
        sites,
        base,
        allowed,
    })
}

pub fn apply_cfg(request: &Value) -> Result<Value> {
    stage(&index(request)?, &request["patch"])
}

fn stage(index: &Index, patch: &Value) -> Result<Value> {
    let Index {
        modules,
        sites,
        base,
        allowed,
    } = index;
    let base = base.as_str();
    super::exact(patch, &["base", "schema", "edits", "patch_sha256"])?;
    if patch["base"] != base || patch["schema"] != "ailig.cfg-patch/0.5" {
        return Err("invalid or stale patch".into());
    }
    let edits = patch["edits"].as_array().ok_or("invalid edits")?;
    if !(1..=64).contains(&edits.len()) {
        return Err("invalid edit count".into());
    }
    super::check_hash(patch, "patch_sha256")?;
    let mut pending: BTreeMap<String, Vec<String>> = BTreeMap::new();
    let mut previous = None;
    for edit in edits {
        super::exact(edit, &["site", "statement"])?;
        let key = site(&edit["site"])?;
        if !allowed.contains(&key) || previous.as_ref().is_some_and(|prev| prev >= &key) {
            return Err("unauthorized or unordered edit".into());
        }
        let index = *sites.get(&key).ok_or("unknown terminator")?;
        let statement = text(edit, "statement")?;
        if statement.len() > 8192
            || forbidden(statement)
            || statement.contains('\n')
            || statement.trim() != statement
            || !["return ", "jump ", "branch "]
                .iter()
                .any(|prefix| statement.starts_with(prefix))
        {
            return Err("expected one terminator".into());
        }
        let name = &key[0];
        let source = text(&modules[name], "source")?;
        let lines = pending
            .entry(name.clone())
            .or_insert_with(|| source.split('\n').map(str::to_owned).collect());
        let line = lines.get_mut(index).ok_or("invalid source position")?;
        line.truncate(line.len() - line.trim_start().len());
        line.push_str(statement);
        previous = Some(key);
    }
    let mut modules = modules.clone();
    for (name, lines) in &pending {
        let old = &modules[name];
        let (new, linked) = super::compile_snapshot(&lines.join("\n"), text(old, "source_name")?)?;
        if old["nodes"] != new["nodes"]
            || text(&linked["interface"], "module")? != name
            || old["linked_sha256"] == new["linked_sha256"]
        {
            return Err("invalid or empty module change".into());
        }
        modules.insert(name.clone(), new);
    }
    let receipt = signed(
        json!({"schema":"ailig.cfg-receipt/0.5","before":base,"after":revision(&modules)?,"patch_sha256":patch["patch_sha256"],"modules":pending.keys().collect::<Vec<_>>()}),
        "receipt_sha256",
    )?;
    Ok(json!({"snapshots":modules.into_values().collect::<Vec<_>>(),"receipt":receipt}))
}

pub fn apply_linked(request: &Value) -> Result<Value> {
    let expected = text(request, "expected_link")?;
    if link_workspace(request)?["link"]["link_sha256"] != expected {
        return Err("stale consumer or dependency".into());
    }
    relink(request, apply_cfg(request)?)
}

fn relink(request: &Value, transaction: Value) -> Result<Value> {
    let expected = text(request, "expected_link")?;
    let mut next = request.clone();
    next["snapshots"] = transaction["snapshots"].clone();
    let workspace = link_workspace(&next)?;
    let receipt = signed(
        json!({"schema":"ailig.cfg-link-receipt/0.5","before":expected,"after":workspace["link"]["link_sha256"],"transaction":transaction["receipt"]["receipt_sha256"]}),
        "receipt_sha256",
    )?;
    Ok(json!({"transaction":transaction,"workspace":workspace,"receipt":receipt}))
}

/// Evaluate candidates in caller order. Failed candidates never update the base.
pub fn repair_cfg(request: &Value) -> Result<Value> {
    repair(request, None)
}

pub fn repair_linked(request: &Value) -> Result<Value> {
    let before = link_workspace(request)?;
    if before["link"]["link_sha256"] != text(request, "expected_link")? {
        return Err("stale consumer or dependency".into());
    }
    let consumer = text(&before["link"]["linked"]["interface"], "module")?;
    repair(request, Some(consumer))
}

fn repair(request: &Value, consumer: Option<&str>) -> Result<Value> {
    let index = index(request)?;
    if !index
        .allowed
        .iter()
        .all(|key| index.sites.contains_key(key))
    {
        return Err("invalid scope".into());
    }
    let candidates = request["candidates"]
        .as_array()
        .ok_or("invalid candidates")?;
    if candidates.len() > 8 {
        return Err("candidate limit".into());
    }
    let cases = request["cases"].as_array().ok_or("invalid cases")?;
    if !(1..=32).contains(&cases.len())
        || serde_json::to_vec(cases).map_err(|e| e.to_string())?.len() > 65536
    {
        return Err("invalid example budget".into());
    }
    let mut covered = BTreeSet::new();
    for case in cases {
        super::exact(case, &["module", "entrypoint", "arguments", "expected"])?;
        super::exact(&case["expected"], &["type_sha256", "value"])?;
        covered.insert(text(case, "module")?);
        text(case, "entrypoint")?;
        case["arguments"].as_array().ok_or("invalid arguments")?;
    }
    if let Some(name) = consumer
        && (index.modules.contains_key(name) || !covered.remove(name))
    {
        return Err("missing or ambiguous consumer".into());
    }
    if !covered
        .into_iter()
        .eq(index.modules.keys().map(String::as_str))
    {
        return Err("examples must cover every module".into());
    }
    let limits = execution_limits()?;
    let mut report = json!({"schema":"ailig.cfg-repair/0.5","base":index.base,
        "cases_sha256":canonical_hash(&request["cases"])?,
        "scope_sha256":canonical_hash(&json!(index.allowed))?,
        "limits":limits,"status":"abstained"});
    if consumer.is_some() {
        report["schema"] = json!("ailig.cfg-linked-repair/0.5");
        report["expected_link"] = request["expected_link"].clone();
    }
    let mut attempts = Vec::new();
    for candidate in candidates {
        let mut row = json!({"candidate_sha256":canonical_hash(candidate)?,"status":"rejected","outcomes":[]});
        let Ok(result) = stage(&index, candidate) else {
            attempts.push(row);
            continue;
        };
        let mut compiled = BTreeMap::new();
        for snap in result["snapshots"].as_array().ok_or("missing snapshots")? {
            let linked = replay_snapshot(snap)?;
            compiled.insert(text(&linked["interface"], "module")?.to_owned(), linked);
        }
        let result = if let Some(name) = consumer {
            let Ok(linked) = relink(request, result) else {
                attempts.push(row);
                continue;
            };
            compiled.insert(
                name.to_owned(),
                linked["workspace"]["link"]["linked"].clone(),
            );
            linked
        } else {
            result
        };
        let mut outcomes = Vec::new();
        let mut passed = true;
        for case in cases {
            let module = compiled
                .get(text(case, "module")?)
                .ok_or("unknown module")?;
            let outcome = crate::execute_structured_linked_module_outcome_0_3(
                module,
                &case["entrypoint"],
                &case["arguments"],
                &limits,
            )?;
            outcomes.push(outcome["outcome_sha256"].clone());
            if outcome["status"] != "succeeded" || outcome["receipt"]["result"] != case["expected"]
            {
                passed = false;
                break;
            }
        }
        row["outcomes"] = Value::Array(outcomes);
        row["status"] = json!(if passed { "accepted" } else { "example-failed" });
        attempts.push(row);
        if passed {
            report["status"] = json!("examples-passed");
            report["result"] = result;
            break;
        }
    }
    report["attempts"] = Value::Array(attempts);
    signed(report, "report_sha256")
}

pub fn verify_cfg_repair(request: &Value) -> Result<Value> {
    let report = repair_cfg(request)?;
    if report != request["report"] {
        return Err("repair replay mismatch".into());
    }
    Ok(report)
}

pub fn verify_linked_repair(request: &Value) -> Result<Value> {
    let report = repair_linked(request)?;
    if report != request["report"] {
        return Err("linked repair replay mismatch".into());
    }
    Ok(report)
}

pub mod exports;
pub mod moves;
