use ailig_validator::{run_g_structured_transaction_0_3, run_g_structured_transactions_0_3};
use serde_json::{Value, json};

const SOURCE: &str = "ailig 0.3\nmodule tests.transaction-batch\nprofile pure\nexport fn divzero() -> i64\n  block entry()\n    let left:i64 = 7\n    let right:i64 = 0\n    let value:i64 = i64.div.checked left right\n    return value\nend\nexport fn first() -> i64\n  block entry()\n    let value:i64 = 7\n    return value\nend\nexport fn second() -> i64\n  block entry()\n    let value:i64 = 11\n    return value\nend\n";

const INVALID_SOURCE: &str =
    "ailig 0.3\nmodule tests.invalid-transaction-batch\nprofile pure\nexport fn broken() -> i64\n";

fn limits() -> Value {
    json!({
        "schema": "ailig.structured-linked-execution-limits/0.3",
        "max_call_depth": 8,
        "max_operations": 64,
        "max_trace_entries": 64,
        "max_argument_bytes": 256,
        "max_live_value_bytes": 256,
        "read_only": true,
        "limits_sha256": "9f9a5a1d9d31680351b502bc3f8dd4cc101ad568144c9e58fbf840c9c8ad462c"
    })
}

fn singular_transactions(source: &str, entrypoints: &Value) -> Vec<Value> {
    let arguments = json!([]);
    let limits = limits();
    entrypoints
        .as_array()
        .unwrap()
        .iter()
        .map(|entrypoint| {
            run_g_structured_transaction_0_3(
                source,
                "tests/transaction-batch.ailig",
                entrypoint,
                &arguments,
                &limits,
            )
            .expect("singular reference transaction")
        })
        .collect()
}

#[test]
fn singular_api_does_not_implicitly_become_batch() {
    let entrypoints = json!(["first", "second"]);
    let arguments = json!([]);
    let limits = limits();

    let singular = run_g_structured_transaction_0_3(
        SOURCE,
        "tests/transaction-batch.ailig",
        &entrypoints,
        &arguments,
        &limits,
    )
    .expect("singular transaction remains total");

    assert!(
        singular.is_object(),
        "singular API must return one transaction object"
    );
    assert_eq!(singular["schema"], "ailig.g-structured-transaction/0.3");
    assert_eq!(singular["entrypoint"], entrypoints);
    assert_eq!(singular["status"], "failed");
    assert_eq!(
        singular["execution"]["failure"]["code"],
        "invalid_entrypoint"
    );
}

#[test]
fn batch_api_matches_singular_success_and_execution_failure_exactly() {
    let entrypoints = json!(["first", "second", "divzero"]);
    let arguments = json!([]);
    let limits = limits();
    let expected = singular_transactions(SOURCE, &entrypoints);

    let batch = run_g_structured_transactions_0_3(
        SOURCE,
        "tests/transaction-batch.ailig",
        &entrypoints,
        &arguments,
        &limits,
    )
    .expect("batch transaction remains total");

    assert_eq!(batch, Value::Array(expected.clone()));
    assert_eq!(expected[2]["status"], "failed");
    assert_eq!(
        expected[2]["execution"]["failure"]["code"],
        "division_by_zero"
    );
}

#[test]
fn batch_api_matches_singular_compile_failures_exactly() {
    let entrypoints = json!(["broken-a", "broken-b"]);
    let arguments = json!([]);
    let limits = limits();
    let expected = singular_transactions(INVALID_SOURCE, &entrypoints);

    let batch = run_g_structured_transactions_0_3(
        INVALID_SOURCE,
        "tests/transaction-batch.ailig",
        &entrypoints,
        &arguments,
        &limits,
    )
    .expect("compile failures are canonical transactions");

    assert_eq!(batch, Value::Array(expected.clone()));
    assert!(expected.iter().all(|transaction| {
        transaction["status"] == "failed"
            && transaction["compilation"]["status"] == "failed"
            && transaction["execution"]["status"] == "skipped"
    }));
}

#[test]
fn batch_api_rejects_non_array_entrypoints() {
    let error = run_g_structured_transactions_0_3(
        SOURCE,
        "tests/transaction-batch.ailig",
        &json!("first"),
        &json!([]),
        &limits(),
    )
    .expect_err("batch entrypoints must be an array");

    assert_eq!(
        error,
        "structured transaction batch entrypoints must be an array"
    );
}
