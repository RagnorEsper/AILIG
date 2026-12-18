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

#[test]
fn oversized_decimal_literals_report_the_declared_type() {
    for (kind, literal) in [
        ("i128", "-170141183460469231731687303715884105729"),
        ("u128", "340282366920938463463374607431768211456"),
    ] {
        let source = format!(
            "ailig 0.3\nmodule test.range\nprofile pure\nexport fn main() -> {kind}\n  block entry()\n    let value:{kind} = {literal}\n    return value\nend\n"
        );
        let error = ailig_validator::compile_g_structured_0_3(&source).unwrap_err();
        assert_eq!(error.code, "invalid_semantics");
        assert_eq!(
            error.message,
            format!("$.blocks[0].operations[0]: integer outside {kind}")
        );
    }
}
