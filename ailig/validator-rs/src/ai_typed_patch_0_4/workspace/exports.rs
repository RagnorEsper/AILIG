//! Scoped export edits for standalone pure snapshots.
use super::moves::{functions, ranges};
use super::{replay_snapshot, signed, text};
use crate::Result;
use serde_json::{Value, json};

pub fn edit_exports(request: &Value) -> Result<Value> {
    let old = &request["snapshot"];
    let before = replay_snapshot(old)?;
    let revision = text(request, "expected_revision")?;
    if old["snapshot_sha256"] != revision {
        return Err("stale interface".into());
    }
    let changes = request["changes"].as_object().ok_or("invalid changes")?;
    let allowed = request["allowed"].as_object().ok_or("invalid scope")?;
    if !(1..=64).contains(&changes.len()) || allowed.values().any(|v| !v.is_boolean()) {
        return Err("invalid export plan".into());
    }
    let mut expected = functions(&before)?;
    let mut lines: Vec<_> = text(old, "source")?
        .split('\n')
        .map(str::to_owned)
        .collect();
    let positions = ranges(&lines.iter().map(String::as_str).collect::<Vec<_>>())?;
    for (name, flag) in changes {
        let export = flag.as_bool().ok_or("invalid visibility")?;
        if allowed.get(name) != Some(flag) {
            return Err("outside export scope".into());
        }
        let function = expected.get_mut(name).ok_or("unknown function")?;
        if function["signature"]["export"] == *flag {
            return Err("unchanged visibility".into());
        }
        function["signature"]["export"] = flag.clone();
        let line = &mut lines[positions.get(name).ok_or("missing declaration")?.0];
        let start = line.len() - line.trim_start().len();
        if export {
            line.insert_str(start, "export ");
        } else {
            if !line[start..].starts_with("export fn ") {
                return Err("invalid declaration".into());
            }
            line.replace_range(start..start + 7, "");
        }
    }
    let entries = expected
        .iter()
        .filter(|(_, f)| f["signature"]["export"] == true)
        .map(|(k, _)| k)
        .collect::<Vec<_>>();
    if entries.is_empty() {
        return Err("last export".into());
    }
    let (snapshot, after) =
        super::super::compile_snapshot(&lines.join("\n"), text(old, "source_name")?)?;
    if functions(&after)? != expected
        || old["nodes"] != snapshot["nodes"]
        || after["entrypoints"] != json!(entries)
        || before["interface"]["module"] != after["interface"]["module"]
        || before["interface"]["types"] != after["interface"]["types"]
    {
        return Err("interface drift".into());
    }
    let receipt = signed(
        json!({"schema":"ailig.exports/0.5","before":revision,"after":snapshot["snapshot_sha256"],"changes":changes,"previous":before["entrypoints"],"current":entries}),
        "receipt_sha256",
    )?;
    Ok(json!({"snapshot":snapshot,"receipt":receipt}))
}

pub fn verify_exports(request: &Value) -> Result<Value> {
    let expected = edit_exports(request)?;
    if request["report"] != expected {
        return Err("export replay mismatch".into());
    }
    Ok(expected)
}
