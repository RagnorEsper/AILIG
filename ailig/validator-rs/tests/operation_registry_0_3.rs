use std::collections::BTreeSet;

use ailig_validator::{
    MEMORY_TEMPORAL_OPERATIONS_0_3, MEMORY_UNSAFE_OPERATIONS_0_3, STRUCTURED_OPERATIONS_0_3,
};
use serde_json::Value;

fn strings(value: &Value) -> BTreeSet<&str> {
    value
        .as_array()
        .expect("registry array")
        .iter()
        .map(|item| item.as_str().expect("registry string"))
        .collect()
}

#[test]
fn rust_admission_sets_match_operation_registry_0_3() {
    let registry: Value =
        serde_json::from_str(include_str!("../../spec/OPERATION_REGISTRY_0_3.json"))
            .expect("operation registry 0.3");
    assert_eq!(registry["schema"], "ailig.operation-registry/0.3");
    assert_eq!(
        strings(&registry["admission_sets"]["structured_memory_0_4"]),
        ailig_validator::memory_operations_0_4::OPERATIONS
            .iter()
            .copied()
            .collect()
    );
    let structured = strings(&registry["admission_sets"]["structured_block_0_3"])
        .union(&strings(&registry["admission_sets"]["char_semantics_0_3"]))
        .copied()
        .chain(strings(
            &registry["admission_sets"]["soft_float_structured_0_4"],
        ))
        .chain(strings(&registry["admission_sets"]["systems_integer_0_4"]))
        .chain(strings(&registry["admission_sets"]["indirect_call_0_4"]))
        .chain(strings(&registry["admission_sets"]["recursive_graph_0_4"]))
        .collect::<BTreeSet<_>>();
    assert_eq!(
        structured,
        STRUCTURED_OPERATIONS_0_3.iter().copied().collect()
    );
    assert_eq!(
        strings(&registry["admission_sets"]["memory_unsafe_0_3"]),
        MEMORY_UNSAFE_OPERATIONS_0_3.iter().copied().collect()
    );
    assert_eq!(
        strings(&registry["admission_sets"]["memory_temporal_0_3"]),
        MEMORY_TEMPORAL_OPERATIONS_0_3.iter().copied().collect()
    );
}
