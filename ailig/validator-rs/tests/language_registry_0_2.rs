use serde_json::Value;
use std::collections::BTreeSet;

#[test]
fn profile_and_type_registries_are_closed_and_safe_by_default() {
    let profiles: Value = serde_json::from_str(include_str!(
        "../../spec/LANGUAGE_PROFILE_REGISTRY_0_2.json"
    ))
    .expect("profile registry");
    let types: Value =
        serde_json::from_str(include_str!("../../spec/LANGUAGE_TYPE_REGISTRY_0_2.json"))
            .expect("type registry");
    let known: BTreeSet<_> = profiles["profiles"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item["id"].as_str().unwrap())
        .collect();
    assert_eq!(
        known,
        BTreeSet::from(["freestanding", "hosted", "pure", "systems"])
    );
    let mut ids = BTreeSet::new();
    for primitive in types["primitive_types"].as_array().unwrap() {
        assert!(ids.insert(primitive["id"].as_str().unwrap()));
        for profile in primitive["profiles"].as_array().unwrap() {
            assert!(known.contains(profile.as_str().unwrap()));
        }
    }
    let address = types["primitive_types"]
        .as_array()
        .unwrap()
        .iter()
        .find(|item| item["id"] == "address")
        .unwrap();
    assert_eq!(
        address["profiles"],
        serde_json::json!(["systems", "freestanding"])
    );
    let pointer = types["constructors"]
        .as_array()
        .unwrap()
        .iter()
        .find(|item| item["id"] == "pointer")
        .unwrap();
    assert_eq!(
        pointer["profiles"],
        serde_json::json!(["systems", "freestanding"])
    );
    assert_eq!(types["integer_semantics"]["default_overflow"], "checked");
    assert_eq!(
        types["integer_semantics"]["implicit_numeric_conversion"],
        false
    );
}
