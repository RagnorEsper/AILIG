use ailig_validator::{
    compile_g_0_2, execute_typed_function_body, execute_typed_function_body_outcome,
};
use serde_json::Value;

#[test]
fn rust_runtime_conforms_to_every_normative_pure_vector() {
    let vectors: Value =
        serde_json::from_str(include_str!("../../conformance/pure_semantics_0_2.json"))
            .expect("valid conformance vectors");
    assert_eq!(vectors["schema"], "ailig.pure-semantics-vectors/0.2");
    assert_eq!(vectors["cases"].as_array().unwrap().len(), 19);

    for case in vectors["cases"].as_array().unwrap() {
        let id = case["id"].as_str().unwrap();
        let (_, body) = compile_g_0_2(case["source"].as_str().unwrap())
            .unwrap_or_else(|error| panic!("{id}: compile failed: {error}"));
        let result = execute_typed_function_body(&body, &[]);
        if case["status"] == "failed" {
            let outcome = execute_typed_function_body_outcome(&body, &[]).unwrap();
            assert_eq!(outcome["status"], "failed", "{id}: status");
            assert_eq!(
                outcome["failure"]["code"], case["error"],
                "{id}: error code"
            );
            assert!(outcome["receipt"].is_null(), "{id}: success receipt");
            continue;
        }
        let receipt = result.unwrap_or_else(|error| panic!("{id}: execution failed: {error}"));
        let type_id = receipt["result"]["type_sha256"].as_str().unwrap();
        let descriptor = body["interface"]["types"]
            .as_array()
            .unwrap()
            .iter()
            .find(|descriptor| descriptor["type_sha256"] == type_id)
            .unwrap();
        assert_eq!(descriptor["type"]["name"], case["type"], "{id}: type");
        assert_eq!(receipt["result"]["value"], case["value"], "{id}: value");
        assert_eq!(receipt["trace"], case["trace"], "{id}: trace");
        assert_eq!(receipt["effects"], serde_json::json!([]), "{id}: effects");
    }
}
