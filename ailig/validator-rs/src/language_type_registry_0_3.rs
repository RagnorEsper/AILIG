//! Independent semantic validator for the AILIG language type registry 0.3.

use std::collections::BTreeSet;

use serde_json::{Value, json};

use crate::Result;

fn expect_equal(observed: &Value, expected: Value, path: &str) -> Result<()> {
    if observed != &expected {
        return Err(format!(
            "{path}: value does not match the normative registry contract"
        ));
    }
    Ok(())
}

pub fn validate_language_type_registry_0_3(value: &Value) -> Result<()> {
    let item = value
        .as_object()
        .ok_or_else(|| "$: expected object".to_string())?;
    let actual_keys = item.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let expected_keys = BTreeSet::from([
        "schema",
        "supersedes",
        "integer_semantics",
        "primitive_types",
        "constructors",
        "layout",
        "floating_point",
        "limits",
        "freeze_candidate",
    ]);
    if actual_keys != expected_keys {
        return Err("$: registry keys do not match the 0.3 contract".into());
    }
    if value["schema"] != "ailig.language-type-registry/0.3" {
        return Err("$.schema: unsupported language type registry".into());
    }
    if value["supersedes"] != "ailig.language-type-registry/0.2" {
        return Err("$.supersedes: registry must explicitly supersede 0.2".into());
    }

    expect_equal(
        &value["integer_semantics"],
        json!({
            "default_overflow": "checked",
            "explicit_modes": ["checked", "saturating", "wrapping"],
            "implicit_numeric_conversion": false
        }),
        "$.integer_semantics",
    )?;
    expect_equal(
        &value["primitive_types"],
        json!([
            {"id":"unit","class":"unit","bits":0,"signed":false,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"bool","class":"boolean","bits":1,"signed":false,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"u8","class":"integer","bits":8,"signed":false,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"u16","class":"integer","bits":16,"signed":false,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"u32","class":"integer","bits":32,"signed":false,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"u64","class":"integer","bits":64,"signed":false,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"u128","class":"integer","bits":128,"signed":false,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"i8","class":"integer","bits":8,"signed":true,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"i16","class":"integer","bits":16,"signed":true,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"i32","class":"integer","bits":32,"signed":true,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"i64","class":"integer","bits":64,"signed":true,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"i128","class":"integer","bits":128,"signed":true,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"f32","class":"float","bits":32,"signed":true,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"f64","class":"float","bits":64,"signed":true,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"char","class":"unicode-scalar","bits":32,"signed":false,"profiles":["pure","hosted","systems","freestanding"]},
            {"id":"address","class":"target-address","bits":null,"signed":false,"profiles":["systems","freestanding"]}
        ]),
        "$.primitive_types",
    )?;
    expect_equal(
        &value["constructors"],
        json!([
            {"id":"array","profiles":["pure","hosted","systems","freestanding"],"parameters":["element:type","length:u64"],"sized":true},
            {"id":"slice","profiles":["hosted","systems","freestanding"],"parameters":["element:type"],"sized":false},
            {"id":"bytes","profiles":["pure","hosted","systems","freestanding"],"parameters":["max_bytes:u64"],"sized":true,"resource_bound":"declared-capacity"},
            {"id":"string","profiles":["pure","hosted","systems","freestanding"],"parameters":["max_utf8_bytes:u64","normalization:none"],"sized":true,"resource_bound":"declared-capacity"},
            {"id":"tuple","profiles":["pure","hosted","systems","freestanding"],"parameters":["elements:type-list"],"sized":true},
            {"id":"record","profiles":["pure","hosted","systems","freestanding"],"parameters":["fields:named-type-list"],"sized":true},
            {"id":"variant","profiles":["pure","hosted","systems","freestanding"],"parameters":["cases:named-type-list"],"sized":true},
            {"id":"option","profiles":["pure","hosted","systems","freestanding"],"parameters":["value:type"],"sized":true},
            {"id":"result","profiles":["pure","hosted","systems","freestanding"],"parameters":["ok:type","error:type"],"sized":true},
            {"id":"reference","profiles":["pure","hosted","systems","freestanding"],"parameters":["region:region","access:shared-or-unique","target:type"],"sized":true},
            {"id":"pointer","profiles":["systems","freestanding"],"parameters":["address_space:address-space","mutable:bool","target:type"],"sized":true},
            {"id":"function","profiles":["pure","hosted","systems","freestanding"],"parameters":["parameters:type-list","result:type","effects:effect-list","abi:abi"],"sized":true},
            {"id":"graph","profiles":["pure","hosted","systems","freestanding"],"parameters":["name:identifier","capacity:u32","body:recursive-graph-body"],"sized":true},
            {"id":"graph-ref","profiles":["pure","hosted","systems","freestanding"],"parameters":["name:identifier","capacity:u32","body:recursive-graph-body"],"sized":true}
        ]),
        "$.constructors",
    )?;
    expect_equal(
        &value["layout"],
        json!({
            "default_record_layout": "semantic",
            "explicit_layout_profiles": ["systems", "freestanding"],
            "endianness": "target-explicit-at-boundary",
            "packing": "explicit-only",
            "uninitialized_values": "forbidden-by-default"
        }),
        "$.layout",
    )?;
    expect_equal(
        &value["floating_point"],
        json!({
            "portable_default": "forbidden",
            "required_modes": ["strict-ieee", "reproducible-soft", "target-native"],
            "nan_payload_identity": false
        }),
        "$.floating_point",
    )?;
    expect_equal(
        &value["limits"],
        json!({
            "maximum_type_depth": 128,
            "maximum_record_fields": 65536,
            "maximum_variant_cases": 65536,
            "maximum_tuple_elements": 65536,
            "maximum_array_length": 18446744073709551615u64,
            "maximum_bounded_bytes": 1048576,
            "maximum_bounded_string_utf8_bytes": 1048576
        }),
        "$.limits",
    )?;
    expect_equal(
        &value["freeze_candidate"],
        json!({
            "profile": "pure",
            "status": "ready",
            "executable": {
                "primitive_types": ["bool", "u64", "i64"],
                "constructors": ["bytes", "string", "function"]
            },
            "not_frozen": {
                "primitive_types": [
                    "unit", "u8", "u16", "u32", "u128", "i8", "i16", "i32", "i128",
                    "f32", "f64", "char", "address"
                ],
                "constructors": [
                    "array", "slice", "tuple", "record", "variant", "option",
                    "result", "reference", "pointer", "graph", "graph-ref"
                ]
            }
        }),
        "$.freeze_candidate",
    )?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn embedded_registry_matches_the_independent_contract() {
        let value: Value =
            serde_json::from_str(include_str!("../../spec/LANGUAGE_TYPE_REGISTRY_0_3.json"))
                .expect("language type registry 0.3");
        validate_language_type_registry_0_3(&value).unwrap();
    }

    #[test]
    fn undeclared_ambient_conversion_is_rejected() {
        let mut value: Value =
            serde_json::from_str(include_str!("../../spec/LANGUAGE_TYPE_REGISTRY_0_3.json"))
                .expect("language type registry 0.3");
        value
            .as_object_mut()
            .unwrap()
            .insert("ambient_conversion".into(), Value::Bool(true));
        assert!(validate_language_type_registry_0_3(&value).is_err());
    }
}
