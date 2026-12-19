//! Experimental explicit-scope local patches, replayed through the real frontend.
use crate::{Result, build_g_structured_source_map_0_3, canonical_hash, compile_g_structured_0_3};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

fn exact(value: &Value, keys: &[&str]) -> Result<()> {
    let actual = value
        .as_object()
        .ok_or("artifact must be object")?
        .keys()
        .map(String::as_str)
        .collect::<BTreeSet<_>>();
    if actual != keys.iter().copied().collect() {
        return Err("artifact members differ".into());
    }
    Ok(())
}
fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value[key]
        .as_str()
        .ok_or_else(|| format!("expected text {key}"))
}
fn signed(mut value: Value, key: &str) -> Result<Value> {
    let hash = canonical_hash(&value)?;
    value[key] = json!(hash);
    Ok(value)
}
fn check_hash(value: &Value, key: &str) -> Result<()> {
    let mut unsigned = value.clone();
    unsigned
        .as_object_mut()
        .ok_or("artifact must be object")?
        .remove(key);
    if text(value, key)? != canonical_hash(&unsigned)? {
        return Err("artifact hash mismatch".into());
    }
    Ok(())
}
fn forbidden(source: &str) -> bool {
    source.chars().any(|c| {
        matches!(
            c,
            '\r' | '\u{b}' | '\u{c}' | '\u{1c}'..='\u{1e}' | '\u{85}' | '\u{2028}' | '\u{2029}'
        )
    })
}
fn digest(value: &str) -> Result<()> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("invalid canonical hash".into());
    }
    Ok(())
}
fn scope(value: &Value) -> Result<BTreeSet<String>> {
    let ids = value.as_array().ok_or("scope must be array")?;
    if ids.is_empty() || ids.len() > 64 {
        return Err("scope must contain 1..64 unique node IDs".into());
    }
    let result = ids
        .iter()
        .map(|v| {
            v.as_str()
                .map(str::to_owned)
                .ok_or_else(|| "scope ID must be text".to_owned())
        })
        .collect::<Result<BTreeSet<_>>>()?;
    if result.len() != ids.len() {
        return Err("duplicate scope IDs".into());
    }
    for id in &result {
        digest(id)?;
    }
    Ok(result)
}

pub fn build_snapshot(source: &str, name: &str) -> Result<Value> {
    Ok(compile_snapshot(source, name)?.0)
}

fn compile_snapshot(source: &str, name: &str) -> Result<(Value, Value)> {
    if source.len() > 65536 || forbidden(source) {
        return Err("source exceeds bounded LF contract".into());
    }
    let (interface, bodies, linked) =
        compile_g_structured_0_3(source).map_err(|e| e.to_string())?;
    let map = build_g_structured_source_map_0_3(source, name)?;
    let lines = source.lines().collect::<Vec<_>>();
    let mut nodes = Vec::new();
    for entry in map["entries"].as_array().ok_or("missing source map")? {
        if entry["kind"] != "operation" {
            continue;
        }
        let function = text(entry, "function")?;
        let block = text(entry, "block")?;
        let operation = text(entry, "identity")?;
        let body = bodies[function]["blocks"]
            .as_array()
            .ok_or("missing blocks")?
            .iter()
            .find(|b| b["name"] == block)
            .ok_or("missing block")?;
        let cir = body["operations"]
            .as_array()
            .ok_or("missing operations")?
            .iter()
            .find(|o| o["id"] == operation)
            .ok_or("missing operation")?;
        let identity = json!({"namespace":"ailig.ai-node/0.4","module":interface["module"],"function":function,"block":block,"operation":operation});
        let line = entry["line"].as_u64().ok_or("missing line")? as usize;
        nodes.push(json!({"node_id":canonical_hash(&identity)?,"function":function,"block":block,"operation":operation,"revision_sha256":canonical_hash(cir)?,"cir":cir,"statement":lines[line-1].trim(),"line":line}));
    }
    if nodes.len() > 2048 {
        return Err("node limit exceeded".into());
    }
    nodes.sort_by(|a, b| a["node_id"].as_str().cmp(&b["node_id"].as_str()));
    let snapshot = signed(
        json!({"schema":"ailig.ai-snapshot/0.4","source_name":name,"source":source,"linked_sha256":linked["linked_sha256"],"nodes":nodes,"read_only":true}),
        "snapshot_sha256",
    )?;
    Ok((snapshot, linked))
}
pub fn validate_snapshot(value: &Value) -> Result<()> {
    replay_snapshot(value).map(|_| ())
}
fn replay_snapshot(value: &Value) -> Result<Value> {
    exact(
        value,
        &[
            "schema",
            "source_name",
            "source",
            "linked_sha256",
            "nodes",
            "read_only",
            "snapshot_sha256",
        ],
    )?;
    check_hash(value, "snapshot_sha256")?;
    let (expected, linked) = compile_snapshot(text(value, "source")?, text(value, "source_name")?)?;
    if *value != expected {
        return Err("snapshot replay mismatch".into());
    }
    Ok(linked)
}
pub fn project(value: &Value) -> Result<Value> {
    validate_snapshot(value)?;
    Ok(value["source"].clone())
}
pub fn select(value: &Value, ids: &Value) -> Result<Value> {
    validate_snapshot(value)?;
    let ids = scope(ids)?;
    let nodes = value["nodes"]
        .as_array()
        .ok_or("missing nodes")?
        .iter()
        .filter(|n| ids.contains(n["node_id"].as_str().unwrap_or("")))
        .cloned()
        .collect::<Vec<_>>();
    if nodes.len() != ids.len() {
        return Err("unknown node selection".into());
    }
    signed(
        json!({"schema":"ailig.ai-context/0.4","snapshot_sha256":value["snapshot_sha256"],"nodes":nodes,"read_only":true}),
        "context_sha256",
    )
}
pub fn validate_patch(value: &Value) -> Result<()> {
    exact(
        value,
        &["schema", "base_snapshot_sha256", "edits", "patch_sha256"],
    )?;
    check_hash(value, "patch_sha256")?;
    digest(text(value, "base_snapshot_sha256")?)?;
    let edits = value["edits"].as_array().ok_or("edits must be array")?;
    if value["schema"] != "ailig.ai-patch/0.4" || edits.is_empty() || edits.len() > 64 {
        return Err("invalid patch schema or count".into());
    }
    let mut ids = Vec::new();
    for edit in edits {
        exact(edit, &["node_id", "expected_revision_sha256", "statement"])?;
        digest(text(edit, "expected_revision_sha256")?)?;
        let statement = text(edit, "statement")?;
        if statement.is_empty()
            || statement != statement.trim()
            || statement.len() > 8192
            || forbidden(statement)
            || statement.contains('\n')
        {
            return Err("statement must be one bounded trimmed line".into());
        }
        ids.push(edit["node_id"].clone());
    }
    let sorted = scope(&json!(ids))?;
    if ids != sorted.iter().map(|s| json!(s)).collect::<Vec<_>>() {
        return Err("patch edits must sort by node ID".into());
    }
    Ok(())
}
pub fn build_patch(snapshot: &Value, replacements: &Value) -> Result<Value> {
    validate_snapshot(snapshot)?;
    let replacements = replacements
        .as_object()
        .ok_or("replacements must be object")?;
    scope(&json!(replacements.keys().collect::<Vec<_>>()))?;
    let nodes = snapshot["nodes"].as_array().ok_or("missing nodes")?;
    let mut edits = Vec::new();
    for (id, statement) in replacements {
        let node = nodes
            .iter()
            .find(|n| n["node_id"] == *id)
            .ok_or("unknown patch node")?;
        edits.push(json!({"node_id":id,"expected_revision_sha256":node["revision_sha256"],"statement":statement}));
    }
    let patch = signed(
        json!({"schema":"ailig.ai-patch/0.4","base_snapshot_sha256":snapshot["snapshot_sha256"],"edits":edits}),
        "patch_sha256",
    )?;
    validate_patch(&patch)?;
    Ok(patch)
}
// Consume a fresh compiler result. Preserve all fields other than derived
// hashes and editable expression data, including indirect dispatch selectors.
fn graph_structure(mut linked: Value) -> Result<Value> {
    linked
        .as_object_mut()
        .ok_or("module")?
        .remove("linked_sha256");
    for body in linked["bodies"].as_array_mut().ok_or("bodies")? {
        body.as_object_mut().ok_or("body")?.remove("body_sha256");
        for block in body["blocks"].as_array_mut().ok_or("blocks")? {
            for op in block["operations"].as_array_mut().ok_or("operations")? {
                if op["op"] == "call.table" {
                    op["inputs"]
                        .as_array_mut()
                        .ok_or("inputs")?
                        .retain(|p| p["name"] == "selector");
                } else {
                    let direct = op["op"] == "call.pure";
                    let fields = op.as_object_mut().ok_or("operation")?;
                    fields.remove("inputs");
                    if !direct {
                        fields.remove("op");
                    }
                }
            }
        }
    }
    Ok(linked)
}

pub fn apply(snapshot: &Value, patch: &Value, allowed: &Value) -> Result<Value> {
    let before = replay_snapshot(snapshot)?;
    validate_patch(patch)?;
    let scope = scope(allowed)?;
    if patch["base_snapshot_sha256"] != snapshot["snapshot_sha256"] {
        return Err("stale patch base".into());
    }
    let old = snapshot["nodes"]
        .as_array()
        .ok_or("missing nodes")?
        .iter()
        .map(|n| (n["node_id"].as_str().unwrap(), n))
        .collect::<BTreeMap<_, _>>();
    let mut lines = text(snapshot, "source")?
        .split_inclusive('\n')
        .map(str::to_owned)
        .collect::<Vec<_>>();
    let mut changed = Vec::new();
    for edit in patch["edits"].as_array().unwrap() {
        let id = text(edit, "node_id")?;
        if !scope.contains(id) {
            return Err("patch node unknown or outside explicit scope".into());
        }
        let node = old
            .get(id)
            .ok_or("patch node unknown or outside explicit scope")?;
        if edit["expected_revision_sha256"] != node["revision_sha256"] {
            return Err("stale node revision".into());
        }
        let line = node["line"].as_u64().unwrap() as usize - 1;
        let raw = &lines[line];
        let indent = &raw[..raw.len() - raw.trim_start().len()];
        lines[line] = format!(
            "{}{}{}",
            indent,
            text(edit, "statement")?,
            if raw.ends_with('\n') { "\n" } else { "" }
        );
        changed.push(id.to_owned());
    }
    let (updated, after) = compile_snapshot(&lines.concat(), text(snapshot, "source_name")?)?;
    if graph_structure(before)? != graph_structure(after)? {
        return Err("operation patch changed program structure".into());
    }
    let new = updated["nodes"]
        .as_array()
        .unwrap()
        .iter()
        .map(|n| (n["node_id"].as_str().unwrap(), n))
        .collect::<BTreeMap<_, _>>();
    if old.keys().ne(new.keys()) {
        return Err("patch changed stable node identities".into());
    }
    for (id, node) in &old {
        if node["cir"]["outputs"] != new[id]["cir"]["outputs"] {
            return Err("patch changed output types".into());
        }
        if !changed.iter().any(|c| c == id) && **node != *new[id] {
            return Err("patch changed an unselected node".into());
        }
    }
    let receipt = signed(
        json!({"schema":"ailig.ai-patch-receipt/0.4","before_snapshot_sha256":snapshot["snapshot_sha256"],"after_snapshot_sha256":updated["snapshot_sha256"],"patch_sha256":patch["patch_sha256"],"changed_node_ids":changed,"read_only":true}),
        "receipt_sha256",
    )?;
    Ok(json!({"snapshot":updated,"receipt":receipt}))
}

pub fn repair(snapshot: &Value, candidates: &Value, allowed: &Value) -> Result<Value> {
    validate_snapshot(snapshot)?;
    scope(allowed)?;
    let candidates = candidates.as_array().ok_or("candidates must be array")?;
    if candidates.len() > 8 {
        return Err("repair candidate limit is eight".into());
    }
    let mut attempts = Vec::new();
    for patch in candidates {
        match apply(snapshot, patch, allowed) {
            Ok(result) => {
                attempts
                    .push(json!({"candidate_sha256":canonical_hash(patch)?,"status":"accepted"}));
                return Ok(
                    json!({"status":"structurally-valid","attempts":attempts,"result":result}),
                );
            }
            Err(_) => {
                attempts.push(json!({"candidate_sha256":canonical_hash(patch)?,"status":"rejected","diagnostic":{"code":"patch-rejected","message":"candidate failed structural or scope validation"}}));
            }
        }
    }
    Ok(json!({"status":"abstained","attempts":attempts}))
}

fn renamed<'a>(names: &'a Value, key: &'a str) -> &'a str {
    names[key].as_str().unwrap_or(key)
}

fn rename_source(source: &str, names: &Value) -> Result<String> {
    let mut layout = Vec::new();
    let mut sections = BTreeMap::new();
    let mut lines = source.split('\n');
    while let Some(raw) = lines.next() {
        let line = raw.trim_start();
        let Some(header) = line
            .strip_prefix("export ")
            .unwrap_or(line)
            .strip_prefix("fn ")
        else {
            layout.push(Some(raw.to_owned()));
            continue;
        };
        let (old, _) = header.split_once('(').ok_or("missing parameters")?;
        let new = renamed(names, old);
        let offset = raw.len() - header.len();
        let mut section = format!("{}{}{}", &raw[..offset], new, &header[old.len()..]);
        loop {
            let row = lines.next().ok_or("missing end")?;
            section.push('\n');
            if row.trim_start().starts_with("let ")
                && let Some((_, rhs)) = row.split_once(" = ")
                && let Some(op @ ("call" | "call.table")) = rhs.split_whitespace().next()
                && rhs.starts_with(op)
                && let Some(targets) = rhs[op.len()..].split_whitespace().next()
            {
                let start = row.len() - rhs[op.len()..].trim_start().len();
                section.push_str(&row[..start]);
                section.push_str(
                    &targets
                        .split(',')
                        .map(|t| renamed(names, t))
                        .collect::<Vec<_>>()
                        .join(","),
                );
                section.push_str(&row[start + targets.len()..]);
            } else {
                section.push_str(row);
            }
            if row.trim() == "end" {
                break;
            }
        }
        if sections.insert(new, section).is_some() {
            return Err("function collision".into());
        }
        layout.push(None);
    }
    let mut ordered = sections.into_values();
    layout
        .into_iter()
        .map(|row| {
            row.or_else(|| ordered.next())
                .ok_or_else(|| "missing section".to_owned())
        })
        .collect::<Result<Vec<_>>>()
        .map(|rows| rows.join("\n"))
}

pub fn rename_private(
    snapshot: &Value,
    revision: &Value,
    names: &Value,
    allowed: &Value,
) -> Result<Value> {
    let before = replay_snapshot(snapshot)?;
    if &snapshot["snapshot_sha256"] != revision {
        return Err("stale rename".into());
    }
    let map = names.as_object().ok_or("invalid names")?;
    let scope = allowed.as_array().ok_or("invalid scope")?;
    let mut functions = before["interface"]["functions"].clone();
    let list = functions.as_array_mut().ok_or("missing functions")?;
    if !(1..=64).contains(&map.len()) {
        return Err("invalid rename count".into());
    }
    for (old, value) in map {
        let new = value.as_str().ok_or("invalid name")?;
        if !scope.iter().any(|s| s == old)
            || old == new
            || new.len() > 96
            || !new.starts_with(|c: char| c.is_ascii_lowercase())
            || !new
                .bytes()
                .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || b"._-".contains(&c))
            || !list
                .iter()
                .any(|f| f["name"] == *old && f["export"] == false)
        {
            return Err("invalid private rename".into());
        }
    }
    for f in list.iter_mut() {
        f["name"] = json!(renamed(names, text(f, "name")?));
    }
    list.sort_by(|a, b| a["name"].as_str().cmp(&b["name"].as_str()));
    let source = rename_source(text(snapshot, "source")?, names)?;
    let (updated, after) = compile_snapshot(&source, text(snapshot, "source_name")?)?;
    if functions != after["interface"]["functions"]
        || before["interface"]["types"] != after["interface"]["types"]
        || before["entrypoints"] != after["entrypoints"]
    {
        return Err("interface drift".into());
    }
    let mut bodies = BTreeMap::new();
    for body in after["bodies"].as_array().ok_or("missing bodies")? {
        bodies.insert(text(body, "function")?, body);
    }
    for body in before["bodies"].as_array().ok_or("missing bodies")? {
        let target = bodies
            .get(renamed(names, text(body, "function")?))
            .ok_or("missing target")?;
        let mut blocks = body["blocks"].clone();
        for block in blocks.as_array_mut().ok_or("missing blocks")? {
            for op in block["operations"]
                .as_array_mut()
                .ok_or("missing operations")?
            {
                if let Some(t) = op.get_mut("callee") {
                    *t = json!(renamed(names, t.as_str().ok_or("invalid callee")?));
                }
                if let Some(ts) = op.get_mut("callees") {
                    for t in ts.as_array_mut().ok_or("invalid table")? {
                        *t = json!(renamed(names, t.as_str().ok_or("invalid target")?));
                    }
                }
            }
        }
        if blocks != target["blocks"] || body["entry_block"] != target["entry_block"] {
            return Err("body drift".into());
        }
    }
    let mut ids = BTreeMap::new();
    for n in updated["nodes"].as_array().ok_or("missing nodes")? {
        ids.insert(
            (
                text(n, "function")?,
                text(n, "block")?,
                text(n, "operation")?,
            ),
            text(n, "node_id")?,
        );
    }
    let mut nodes = json!({});
    for n in snapshot["nodes"].as_array().ok_or("missing nodes")? {
        let key = (
            renamed(names, text(n, "function")?),
            text(n, "block")?,
            text(n, "operation")?,
        );
        nodes[text(n, "node_id")?] = json!(ids.get(&key).ok_or("missing operation")?);
    }
    let receipt = signed(
        json!({"schema":"ailig.rename/0.5","before":revision,"after":updated["snapshot_sha256"],"names":names,"nodes":nodes}),
        "receipt_sha256",
    )?;
    Ok(json!({"snapshot":updated,"receipt":receipt}))
}

/// Rebuild every receipt from an independently authorized plan.
pub fn replay_renames(
    original: &Value,
    current: &Value,
    receipts: &Value,
    plan: &Value,
) -> Result<Value> {
    let log = receipts.as_array().ok_or("expected receipt array")?;
    let steps = plan.as_array().ok_or("expected plan array")?;
    if !(1..=16).contains(&steps.len()) || steps.len() != log.len() {
        return Err("invalid rename history length".into());
    }
    validate_snapshot(original)?;
    let mut lineage = BTreeMap::new();
    for node in original["nodes"].as_array().ok_or("missing nodes")? {
        let id = text(node, "node_id")?;
        lineage.insert(id, id.to_owned());
    }
    let mut state = original.clone();
    for (step, receipt) in steps.iter().zip(log) {
        exact(step, &["names", "allowed"])?;
        let mut result = rename_private(
            &state,
            &state["snapshot_sha256"],
            &step["names"],
            &step["allowed"],
        )?;
        let expected = &result["receipt"];
        if expected != receipt {
            return Err("rename receipt mismatch".into());
        }
        for id in lineage.values_mut() {
            *id = text(&expected["nodes"], id)?.to_owned();
        }
        state = result["snapshot"].take();
    }
    if &state != current {
        return Err("rename head mismatch".into());
    }
    Ok(json!(lineage))
}

pub fn rollback_renames(
    original: &Value,
    current: &Value,
    receipts: &Value,
    plan: &Value,
) -> Result<Value> {
    replay_renames(original, current, receipts, plan)?;
    Ok(original.clone())
}

pub mod workspace;

/// Reconstruct provenance from source and the independently validated selection.
pub fn audit_projection(snapshot: &Value, ids: &Value) -> Result<Value> {
    let context = select(snapshot, ids)?;
    let mapping = build_g_structured_source_map_0_3(
        text(snapshot, "source")?,
        text(snapshot, "source_name")?,
    )?;
    let mut positions = BTreeMap::new();
    for entry in mapping["entries"].as_array().ok_or("missing source map")? {
        if entry["kind"] == "operation" {
            let key = (
                text(entry, "function")?,
                text(entry, "block")?,
                text(entry, "identity")?,
            );
            if positions.insert(key, entry).is_some() {
                return Err("duplicate operation position".into());
            }
        }
    }
    let mut rows = Vec::new();
    for node in context["nodes"].as_array().ok_or("missing selection")? {
        let key = (
            text(node, "function")?,
            text(node, "block")?,
            text(node, "operation")?,
        );
        let pos = positions.get(&key).ok_or("missing operation position")?;
        let cir = &node["cir"];
        let targets = match cir.get("callee") {
            Some(target) => json!([target]),
            None => cir.get("callees").cloned().unwrap_or_else(|| json!([])),
        };
        rows.push(json!({
            "node_id":node["node_id"],"revision_sha256":node["revision_sha256"],
            "function":key.0,"block":key.1,"operation":key.2,"opcode":cir["op"],
            "origin":{"line":pos["line"],"column":pos["column"],"end_column":pos["end_column"]},
            "statement":node["statement"],"direct_effects":cir["effects"],
            "targets":targets,"inputs":cir["inputs"],"outputs":cir["outputs"]
        }));
    }
    signed(
        json!({
            "schema":"ailig.audit-projection/0.5","read_only":true,"nodes":rows,
            "source_name":snapshot["source_name"],"source_sha256":mapping["source_sha256"],
            "snapshot_sha256":snapshot["snapshot_sha256"],"context_sha256":context["context_sha256"],
            "linked_sha256":mapping["linked_sha256"]
        }),
        "projection_sha256",
    )
}

pub fn verify_projection(request: &Value) -> Result<Value> {
    let expected = audit_projection(&request["snapshot"], &request["node_ids"])?;
    if request["report"] != expected {
        return Err("projection replay mismatch".into());
    }
    Ok(expected)
}

/// Keep the first frontend code and location independent of message wording.
pub fn diagnose(request: &Value) -> Result<Value> {
    use sha2::{Digest, Sha256};
    let source = text(request, "source")?;
    let name = text(request, "source_name")?;
    let mut report = json!({"schema":"ailig.graph-diagnostics/0.5","source_name":name,
        "source_sha256":format!("{:x}",Sha256::digest(source.as_bytes())),
        "read_only":true,"status":"rejected","snapshot_sha256":null,"diagnostics":[]});
    let error = if name.is_empty() || name.len() > 4096 || name.contains('\\') {
        Some(("input", "invalid_source_name".to_owned(), 0, 0))
    } else if source.len() > 65536 || forbidden(source) {
        Some(("input", "invalid_source_bounds".to_owned(), 0, 0))
    } else {
        match compile_g_structured_0_3(source) {
            Err(err) => Some(("frontend", err.code, err.line, err.column)),
            Ok(_) => match build_snapshot(source, name) {
                Err(_) => Some(("snapshot", "snapshot_rejected".to_owned(), 0, 0)),
                Ok(snapshot) => {
                    report["status"] = json!("accepted");
                    report["snapshot_sha256"] = snapshot["snapshot_sha256"].clone();
                    None
                }
            },
        }
    };
    if let Some((phase, code, line, column)) = error {
        report["diagnostics"] =
            json!([{"severity":"error","phase":phase,"code":code,"line":line,"column":column}]);
    }
    signed(report, "report_sha256")
}

pub fn verify_diagnostics(request: &Value) -> Result<Value> {
    let report = diagnose(request)?;
    if report != request["report"] {
        return Err("diagnostics replay mismatch".into());
    }
    Ok(report)
}
