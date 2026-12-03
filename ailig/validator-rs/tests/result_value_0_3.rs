use ailig_validator::{
    build_result_error_0_3, build_result_ok_0_3, match_result_0_3, validate_result_value_0_3,
};
use serde_json::{Value, json};

#[test]
fn shared_result_value_vectors_have_identical_rust_semantics() {
    let vectors: Value =
        serde_json::from_str(include_str!("../../conformance/result_values_0_3.json")).unwrap();
    let result_type = &vectors["type"];
    for case in vectors["valid"].as_array().unwrap() {
        validate_result_value_0_3(&case["value"], result_type)
            .unwrap_or_else(|error| panic!("{}: {error}", case["id"]));
        let (tag, payload) = match_result_0_3(&case["value"], result_type).unwrap();
        assert_eq!(tag, case["value"]["case"]);
        assert_eq!(payload, case["value"]["value"]);
    }
    for case in vectors["invalid"].as_array().unwrap() {
        assert!(
            validate_result_value_0_3(&case["value"], result_type).is_err(),
            "{} unexpectedly validated",
            case["id"]
        );
    }
}

#[test]
fn constructors_and_recursive_result_values_are_total() {
    let result_type = json!({
        "kind":"result",
        "ok":{"kind":"primitive","name":"u64"},
        "error":{"kind":"string","max_utf8_bytes":16,"normalization":"none"}
    });
    assert_eq!(
        build_result_ok_0_3(json!(42), &result_type).unwrap(),
        json!({"case":"ok","value":42})
    );
    assert_eq!(
        build_result_error_0_3(json!("falha"), &result_type).unwrap(),
        json!({"case":"error","value":"falha"})
    );
    assert!(build_result_ok_0_3(json!(-1), &result_type).is_err());
    let nested =
        json!({"kind":"result","ok":result_type,"error":{"kind":"primitive","name":"bool"}});
    validate_result_value_0_3(
        &json!({"case":"ok","value":{"case":"error","value":"falha"}}),
        &nested,
    )
    .unwrap();
}
