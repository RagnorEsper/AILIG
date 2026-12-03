use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

fn document(path: &str) -> Value {
    match path {
        "matrix" => serde_json::from_str(include_str!(
            "../../spec/PROFILE_COMPATIBILITY_MATRIX_0_3.json"
        ))
        .unwrap(),
        "profiles" => serde_json::from_str(include_str!(
            "../../spec/LANGUAGE_PROFILE_REGISTRY_0_2.json"
        ))
        .unwrap(),
        "types" => serde_json::from_str(include_str!("../../spec/LANGUAGE_TYPE_REGISTRY_0_3.json"))
            .unwrap(),
        "operations" => {
            serde_json::from_str(include_str!("../../spec/OPERATION_REGISTRY_0_3.json")).unwrap()
        }
        _ => unreachable!(),
    }
}

fn strings(value: &Value) -> Vec<String> {
    value
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item.as_str().unwrap().to_string())
        .collect()
}

#[test]
fn four_profile_freeze_is_derived_from_live_authorities() {
    let matrix = document("matrix");
    let profiles = document("profiles");
    let types = document("types");
    let operations = document("operations");

    assert_eq!(matrix["schema"], "ailig.profile-compatibility-matrix/0.3");
    assert_eq!(matrix["status"], "frozen");
    assert_eq!(
        matrix["authorities"]["profile_registry"],
        profiles["schema"]
    );
    assert_eq!(matrix["authorities"]["type_registry"], types["schema"]);
    assert_eq!(
        matrix["authorities"]["operation_registry"],
        operations["schema"]
    );

    let profile_ids = profiles["profiles"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item["id"].as_str().unwrap().to_string())
        .collect::<Vec<_>>();
    assert_eq!(
        profile_ids,
        vec!["pure", "hosted", "systems", "freestanding"]
    );
    let all_profiles = profile_ids.iter().cloned().collect::<BTreeSet<_>>();

    let core_primitives = strings(&matrix["shared_core"]["primitive_types"]);
    assert_eq!(
        core_primitives,
        vec![
            "bool", "u8", "u16", "u32", "u64", "u128", "i8", "i16", "i32", "i64", "i128"
        ]
    );
    let primitive_by_id = types["primitive_types"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["id"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    for identity in &core_primitives {
        let declared = strings(&primitive_by_id[identity.as_str()]["profiles"])
            .into_iter()
            .collect::<BTreeSet<_>>();
        assert_eq!(declared, all_profiles);
    }

    let core_constructors = strings(&matrix["shared_core"]["constructors"]);
    assert_eq!(
        core_constructors,
        vec![
            "array", "bytes", "string", "tuple", "record", "variant", "option", "result",
            "function"
        ]
    );
    let constructor_by_id = types["constructors"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["id"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    for identity in &core_constructors {
        let declared = strings(&constructor_by_id[identity.as_str()]["profiles"])
            .into_iter()
            .collect::<BTreeSet<_>>();
        assert_eq!(declared, all_profiles);
    }

    let mut expected_core = BTreeSet::new();
    for admission in ["structured_block_0_3", "structured_terminator_0_3"] {
        for name in operations["admission_sets"][admission].as_array().unwrap() {
            expected_core.insert(name.as_str().unwrap().to_string());
        }
    }
    assert_eq!(expected_core.len(), 141);
    let observed_core = strings(&matrix["shared_core"]["operations"])
        .into_iter()
        .collect::<BTreeSet<_>>();
    assert_eq!(observed_core, expected_core);
    for name in &observed_core {
        let definition = &operations["operations"][name];
        assert!(definition["effects"].as_array().unwrap().is_empty());
        let declared = strings(&definition["profiles"])
            .into_iter()
            .collect::<BTreeSet<_>>();
        assert_eq!(declared, all_profiles);
    }
}

#[test]
fn profile_rows_partition_declared_but_unfrozen_operations() {
    let matrix = document("matrix");
    let profiles = document("profiles");
    let operations = document("operations");
    let core = strings(&matrix["shared_core"]["operations"])
        .into_iter()
        .collect::<BTreeSet<_>>();

    for (index, profile) in profiles["profiles"].as_array().unwrap().iter().enumerate() {
        let id = profile["id"].as_str().unwrap();
        let row = &matrix["profiles"][index];
        assert_eq!(row["id"], id);
        assert_eq!(row["requires"], profile["requires"]);
        assert_eq!(row["ambient_authority"], profile["ambient_authority"]);
        assert_eq!(row["os_required"], profile["os_required"]);
        assert_eq!(row["unsafe_allowed"], profile["unsafe_allowed"]);
        for key in ["primitive_types", "constructors", "operations", "effects"] {
            assert!(row["frozen_extensions"][key].as_array().unwrap().is_empty());
        }

        let expected_deferred = operations["operations"]
            .as_object()
            .unwrap()
            .iter()
            .filter(|(name, definition)| {
                strings(&definition["profiles"])
                    .iter()
                    .any(|profile| profile == id)
                    && !core.contains(*name)
            })
            .map(|(name, _)| name.clone())
            .collect::<BTreeSet<_>>();
        let observed_deferred = strings(&row["deferred_operations"])
            .into_iter()
            .collect::<BTreeSet<_>>();
        assert_eq!(observed_deferred, expected_deferred);
    }
}

#[test]
fn embedding_matches_transitive_profile_requirements() {
    let matrix = document("matrix");
    let profiles = document("profiles");
    let rows = profiles["profiles"].as_array().unwrap();
    let by_id = rows
        .iter()
        .map(|item| (item["id"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();

    for embedding in matrix["embedding"].as_array().unwrap() {
        let source = embedding["source"].as_str().unwrap();
        let mut expected = Vec::new();
        for target in by_id.keys() {
            let mut seen = BTreeSet::from([*target]);
            let mut pending = vec![*target];
            while let Some(current) = pending.pop() {
                for required in by_id[current]["requires"].as_array().unwrap() {
                    let required = required.as_str().unwrap();
                    if seen.insert(required) {
                        pending.push(required);
                    }
                }
            }
            if seen.contains(source) {
                expected.push((*target).to_string());
            }
        }
        expected.sort_by_key(|item| {
            ["pure", "hosted", "systems", "freestanding"]
                .iter()
                .position(|candidate| candidate == item)
                .unwrap()
        });
        assert_eq!(strings(&embedding["targets"]), expected);
    }
}
