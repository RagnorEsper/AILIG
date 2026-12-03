use ailig_validator::{compile_g_bounded_0_3, execute_typed_function_body_0_3};
use serde_json::Value;
use std::collections::BTreeSet;

#[test]
fn rust_runtime_conforms_to_every_pure_freeze_vector() {
    let vectors: Value =
        serde_json::from_str(include_str!("../../conformance/pure_freeze_0_3.json"))
            .expect("valid pure freeze vectors");
    assert_eq!(
        vectors["schema"],
        "ailig.pure-freeze-conformance-vectors/0.3"
    );
    assert_eq!(vectors["cases"].as_array().unwrap().len(), 5);
    let mut coverage = BTreeSet::new();
    for case in vectors["cases"].as_array().unwrap() {
        let id = case["id"].as_str().unwrap();
        for item in case["covers"].as_array().unwrap() {
            coverage.insert(item.as_str().unwrap().to_owned());
        }
        let (interface, bodies) = compile_g_bounded_0_3(case["source"].as_str().unwrap())
            .unwrap_or_else(|error| panic!("{id}: compile failed: {error}"));
        let body = bodies.get(case["function"].as_str().unwrap()).unwrap();
        let receipt =
            execute_typed_function_body_0_3(body, case["arguments"].as_array().unwrap(), 1_048_576)
                .unwrap_or_else(|error| panic!("{id}: execution failed: {error}"));
        let descriptor = interface["types"]
            .as_array()
            .unwrap()
            .iter()
            .find(|item| item["type_sha256"] == receipt["result"]["type_sha256"])
            .unwrap();
        let type_node = &descriptor["type"];
        let actual_type = if type_node["kind"] == "primitive" {
            type_node["name"].as_str().unwrap()
        } else {
            type_node["kind"].as_str().unwrap()
        };
        assert_eq!(actual_type, case["expected"]["type"], "{id}: type");
        assert_eq!(
            receipt["result"]["value"], case["expected"]["value"],
            "{id}: value"
        );
        let trace: Vec<Value> = receipt["trace"]
            .as_array()
            .unwrap()
            .iter()
            .map(|entry| entry["operation"].clone())
            .collect();
        assert_eq!(
            Value::Array(trace),
            case["expected"]["trace_ops"],
            "{id}: trace"
        );
    }
    assert_eq!(
        coverage,
        [
            "constructor:bytes",
            "constructor:function",
            "constructor:string",
            "primitive:bool",
            "primitive:i64",
            "primitive:u64",
        ]
        .into_iter()
        .map(str::to_owned)
        .collect()
    );
}
