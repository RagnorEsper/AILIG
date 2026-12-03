use ailig_validator::ai_typed_patch_0_4 as graph;
use serde_json::json;

#[test]
fn typed_patch_preserves_identity_and_rejects_stale_or_out_of_scope_edits() {
    let source = include_str!("../../examples/soft_float_structured.ailig");
    let snapshot = graph::build_snapshot(source, "module.ailig").unwrap();
    assert_eq!(graph::project(&snapshot).unwrap(), source);
    let node = snapshot["nodes"]
        .as_array()
        .unwrap()
        .iter()
        .find(|n| n["operation"] == "doubled")
        .unwrap();
    let id = node["node_id"].as_str().unwrap();
    let patch = graph::build_patch(
        &snapshot,
        &json!({id:"let doubled:f32 = float.soft.f32.neg value"}),
    )
    .unwrap();
    let result = graph::apply(&snapshot, &patch, &json!([id])).unwrap();
    assert_ne!(
        snapshot["snapshot_sha256"],
        result["snapshot"]["snapshot_sha256"]
    );
    assert_eq!(
        graph::select(&snapshot, &json!([id])).unwrap()["nodes"][0]["node_id"],
        id
    );
    assert!(graph::apply(&result["snapshot"], &patch, &json!([id])).is_err());
    assert!(graph::apply(&snapshot, &patch, &json!(["0".repeat(64)])).is_err());
    let bad = graph::build_patch(
        &snapshot,
        &json!({id:"let doubled:f32 = float.soft.f32.neg unknown"}),
    )
    .unwrap();
    assert!(graph::apply(&snapshot, &bad, &json!([id])).is_err());
    assert_eq!(
        graph::repair(&snapshot, &json!([bad, patch]), &json!([id])).unwrap()["status"],
        "structurally-valid"
    );
}

#[test]
fn malformed_snapshots_and_hashes_fail_closed() {
    let source = include_str!("../../examples/soft_float_structured.ailig");
    let mut snapshot = graph::build_snapshot(source, "module.ailig").unwrap();
    snapshot["source"] = json!("ailig 0.3");
    assert!(graph::validate_snapshot(&snapshot).is_err());
    assert!(graph::build_snapshot(&source.replace('\n', "\r\n"), "module.ailig").is_err());
    assert!(graph::build_snapshot(&"#".repeat(65537), "module.ailig").is_err());
}
