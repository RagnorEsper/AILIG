use ailig_validator::{build_language_type_descriptor_0_3, validate_language_type_registry_0_3};
use serde_json::{Value, json};

fn registry() -> Value {
    serde_json::from_str(include_str!("../../spec/LANGUAGE_TYPE_REGISTRY_0_3.json"))
        .expect("language type registry 0.3")
}

#[test]
fn registry_supersedes_0_2_and_closes_bounded_type_authority() {
    let value = registry();
    validate_language_type_registry_0_3(&value).unwrap();
    assert_eq!(
        value["supersedes"],
        Value::String("ailig.language-type-registry/0.2".into())
    );
    let constructors = value["constructors"].as_array().unwrap();
    for identity in ["bytes", "string"] {
        let constructor = constructors
            .iter()
            .find(|item| item["id"] == identity)
            .expect("bounded constructor");
        assert_eq!(constructor["resource_bound"], "declared-capacity");
    }
    build_language_type_descriptor_0_3("pure", json!({"kind":"bytes","max_bytes":1048576}))
        .unwrap();
    build_language_type_descriptor_0_3(
        "pure",
        json!({
            "kind":"string",
            "max_utf8_bytes":1048576,
            "normalization":"none"
        }),
    )
    .unwrap();
}

#[test]
fn noncanonical_registry_vectors_are_rejected() {
    let mut extra = registry();
    extra
        .as_object_mut()
        .unwrap()
        .insert("ambient_conversion".into(), Value::Bool(true));
    assert!(validate_language_type_registry_0_3(&extra).is_err());

    let mut missing_bound = registry();
    missing_bound["constructors"]
        .as_array_mut()
        .unwrap()
        .iter_mut()
        .find(|item| item["id"] == "bytes")
        .unwrap()
        .as_object_mut()
        .unwrap()
        .remove("resource_bound");
    assert!(validate_language_type_registry_0_3(&missing_bound).is_err());

    let mut wrong_limit = registry();
    wrong_limit["limits"]["maximum_bounded_bytes"] = Value::from(1_048_577u64);
    assert!(validate_language_type_registry_0_3(&wrong_limit).is_err());

    let mut incomplete = registry();
    let constructors = incomplete["freeze_candidate"]["not_frozen"]["constructors"]
        .as_array_mut()
        .unwrap();
    constructors.retain(|item| item != "result");
    assert!(validate_language_type_registry_0_3(&incomplete).is_err());
}
