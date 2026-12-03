use ailig_validator::{
    char_from_u32_0_3, char_to_u32_0_3, compare_char_0_3, is_unicode_scalar_0_3,
    validate_char_conformance_vectors_0_3, validate_char_value_0_3,
};
use serde_json::{Value, json};

fn vectors() -> Value {
    serde_json::from_str(include_str!("../../conformance/char_semantics_0_3.json"))
        .expect("char vectors")
}

#[test]
fn shared_char_vectors_match_the_normative_scalar_domain() {
    let vectors = vectors();
    validate_char_conformance_vectors_0_3(&vectors).unwrap();
    for vector in vectors["valid"].as_array().unwrap() {
        let value = &vector["value"];
        let code_point = vector["code_point"].as_u64().unwrap() as u32;
        validate_char_value_0_3(value, "$").unwrap();
        assert_eq!(char_to_u32_0_3(value, "$").unwrap(), code_point);
        assert_eq!(
            char_from_u32_0_3(&Value::from(code_point), "$").unwrap(),
            json!({"case":"some","value":value})
        );
        assert!(is_unicode_scalar_0_3(code_point));
    }
    for value in vectors["invalid_code_points"].as_array().unwrap() {
        let code_point = value.as_u64().unwrap() as u32;
        assert_eq!(
            char_from_u32_0_3(value, "$").unwrap(),
            json!({"case":"none"})
        );
        assert!(!is_unicode_scalar_0_3(code_point));
    }
}

#[test]
fn shared_comparisons_are_unicode_scalar_order() {
    for vector in vectors()["comparisons"].as_array().unwrap() {
        for suffix in ["eq", "lt", "le", "gt", "ge"] {
            assert_eq!(
                compare_char_0_3(
                    &format!("char.{suffix}"),
                    &vector["left"],
                    &vector["right"],
                    "$",
                )
                .unwrap(),
                vector[suffix].as_bool().unwrap()
            );
        }
    }
}

#[test]
fn runtime_value_must_contain_exactly_one_scalar() {
    for value in [json!(""), json!("ab")] {
        assert!(validate_char_value_0_3(&value, "$").is_err());
    }
    assert!(char_from_u32_0_3(&json!(-1), "$").is_err());
    assert!(char_from_u32_0_3(&json!(4294967296u64), "$").is_err());
}
