use ailig_validator::ai_typed_patch_0_4 as graph;
use std::io::{Read, Write};
fn main() {
    let result = (|| -> Result<serde_json::Value, String> {
        let mut input = String::new();
        std::io::stdin()
            .take(4194305)
            .read_to_string(&mut input)
            .map_err(|e| e.to_string())?;
        if input.len() > 4194304 {
            return Err("input limit exceeded".into());
        }
        let value: serde_json::Value = serde_json::from_str(&input).map_err(|e| e.to_string())?;
        match value["command"].as_str() {
            Some("replay_renames") => graph::replay_renames(
                &value["original"],
                &value["current"],
                &value["receipts"],
                &value["plan"],
            ),
            Some("rollback_renames") => graph::rollback_renames(
                &value["original"],
                &value["current"],
                &value["receipts"],
                &value["plan"],
            ),
            Some("edit_linked_exports") => graph::workspace::exports::edit_linked_exports(&value),
            Some("verify_linked_exports") => {
                graph::workspace::exports::verify_linked_exports(&value)
            }
            Some("edit_exports") => graph::workspace::exports::edit_exports(&value),
            Some("verify_exports") => graph::workspace::exports::verify_exports(&value),
            Some("move_private") => graph::workspace::moves::move_private(&value),
            Some("verify_move") => graph::workspace::moves::verify_move(&value),
            Some("apply_linked") => graph::workspace::apply_linked(&value),
            Some("repair_linked") => graph::workspace::repair_linked(&value),
            Some("verify_linked_repair") => graph::workspace::verify_linked_repair(&value),
            Some("repair_cfg") => graph::workspace::repair_cfg(&value),
            Some("verify_cfg_repair") => graph::workspace::verify_cfg_repair(&value),
            Some("apply_cfg") => graph::workspace::apply_cfg(&value),
            Some("link_workspace") => graph::workspace::link_workspace(&value),
            Some("rename") => graph::rename_private(
                &value["snapshot"],
                &value["expected_revision"],
                &value["names"],
                &value["allowed"],
            ),
            Some("snapshot") => graph::build_snapshot(
                value["source"].as_str().ok_or("missing source")?,
                value["source_name"].as_str().ok_or("missing source name")?,
            ),
            Some("audit_projection") => {
                graph::audit_projection(&value["snapshot"], &value["node_ids"])
            }
            Some("verify_projection") => graph::verify_projection(&value),
            Some("diagnose") => graph::diagnose(&value),
            Some("verify_diagnostics") => graph::verify_diagnostics(&value),
            Some("project") => graph::project(&value["snapshot"]),
            Some("select") => graph::select(&value["snapshot"], &value["node_ids"]),
            Some("patch") => graph::build_patch(&value["snapshot"], &value["replacements"]),
            Some("apply") => graph::apply(
                &value["snapshot"],
                &value["patch"],
                &value["allowed_node_ids"],
            ),
            Some("repair") => graph::repair(
                &value["snapshot"],
                &value["candidates"],
                &value["allowed_node_ids"],
            ),
            _ => Err("unknown graph command".into()),
        }
    })();
    match result {
        Ok(value) => {
            std::io::stdout()
                .write_all(&serde_json::to_vec(&value).unwrap())
                .unwrap();
        }
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(1);
        }
    }
}
