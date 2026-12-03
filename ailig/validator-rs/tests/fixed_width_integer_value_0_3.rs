use ailig_validator::{semantic_runtime_width_0_3, validate_typed_runtime_value_0_3};
use serde_json::{Value, json};

fn exact_integer(value: &Value) -> Value {
    match value {
        Value::String(text) => serde_json::from_str::<Value>(text).unwrap(),
        _ => value.clone(),
    }
}

fn type_node(name: &str) -> Value {
    json!({"kind":"primitive","name":name})
}

#[test]
fn shared_fixed_width_boundaries_are_exact() {
    let vectors: Value = serde_json::from_str(include_str!(
        "../../conformance/fixed_width_integers_0_3.json"
    ))
    .unwrap();
    for vector in vectors["valid"].as_array().unwrap() {
        let value = exact_integer(&vector["value"]);
        validate_typed_runtime_value_0_3(&value, &type_node(vector["type"].as_str().unwrap()))
            .unwrap();
    }
    for vector in vectors["aggregates"].as_array().unwrap() {
        assert_eq!(
            semantic_runtime_width_0_3(&vector["type"]),
            vector["expected_width"].as_u64(),
            "semantic width differed: {}",
            vector["id"]
        );
        let result = validate_typed_runtime_value_0_3(&vector["value"], &vector["type"]);
        assert_eq!(
            result.is_ok(),
            vector["valid"].as_bool().unwrap(),
            "aggregate vector differed: {}",
            vector["id"]
        );
    }
    for vector in vectors["invalid"].as_array().unwrap() {
        let value = exact_integer(&vector["value"]);
        assert!(
            validate_typed_runtime_value_0_3(&value, &type_node(vector["type"].as_str().unwrap()),)
                .is_err(),
            "invalid vector unexpectedly passed: {}",
            vector["id"]
        );
    }
}
