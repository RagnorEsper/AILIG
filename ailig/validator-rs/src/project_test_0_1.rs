use crate::{Result, canonical_hash, run_g_function_values_0_2};
use serde_json::{Value, json};

fn hash(value: &Value, field: &str) -> Result<()> {
    let identity = value[field]
        .as_str()
        .ok_or_else(|| format!("$.{field}: invalid identity"))?;
    if identity.len() != 64
        || !identity
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
    {
        return Err(format!("$.{field}: invalid identity"));
    }
    let mut unsigned = value.as_object().ok_or("$: must be an object")?.clone();
    unsigned.remove(field);
    if identity != canonical_hash(&Value::Object(unsigned))? {
        return Err(format!("$.{field}: identity mismatch"));
    }
    Ok(())
}
fn identifier(value: &Value) -> bool {
    value.as_str().is_some_and(|s| {
        !s.is_empty()
            && s.len() <= 64
            && s.as_bytes()[0].is_ascii_lowercase()
            && s.bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-' || b == b'_')
    })
}
fn scalar(value: &Value) -> bool {
    value.is_boolean() || value.as_i64().is_some()
}

pub fn build_project_test_case_0_1(
    name: &str,
    entrypoint: &str,
    arguments: &[Value],
    expected: Value,
) -> Result<Value> {
    let mut value = json!({"schema":"ailig.test-case/0.1","name":name,"entrypoint":entrypoint,"arguments":arguments,"expected":{"status":"succeeded","value":expected},"read_only":true});
    let identity = canonical_hash(&value)?;
    value
        .as_object_mut()
        .expect("test object")
        .insert("test_sha256".into(), Value::String(identity));
    validate_project_test_case_0_1(&value)?;
    Ok(value)
}
pub fn validate_project_test_case_0_1(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let expected_keys = [
        "arguments",
        "entrypoint",
        "expected",
        "name",
        "read_only",
        "schema",
        "test_sha256",
    ];
    if object.len() != expected_keys.len() || expected_keys.iter().any(|k| !object.contains_key(*k))
    {
        return Err("$: invalid test case fields".into());
    }
    if value["schema"] != "ailig.test-case/0.1"
        || value["read_only"] != true
        || !identifier(&value["name"])
        || !identifier(&value["entrypoint"])
    {
        return Err("$: unsupported or invalid test case".into());
    }
    let arguments = value["arguments"]
        .as_array()
        .ok_or("$.arguments: must be an array")?;
    if !arguments.iter().all(scalar) {
        return Err("$.arguments: arguments must be bool/i64 scalars".into());
    }
    let expected = value["expected"]
        .as_object()
        .ok_or("$.expected: must be an object")?;
    if expected.len() != 2
        || expected.get("status") != Some(&json!("succeeded"))
        || !expected.get("value").is_some_and(scalar)
    {
        return Err("$.expected: invalid scalar expectation".into());
    }
    hash(value, "test_sha256")
}
pub fn validate_project_test_report_0_1(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let keys = [
        "cases",
        "failed",
        "passed",
        "project_sha256",
        "read_only",
        "report_sha256",
        "schema",
        "status",
        "total",
    ];
    if object.len() != keys.len()
        || keys.iter().any(|k| !object.contains_key(*k))
        || value["schema"] != "ailig.test-report/0.1"
        || value["read_only"] != true
    {
        return Err("$: invalid test report fields".into());
    }
    let cases = value["cases"]
        .as_array()
        .filter(|v| !v.is_empty())
        .ok_or("$.cases: must not be empty")?;
    let mut names = Vec::new();
    let mut passed = 0usize;
    for case in cases {
        let item = case.as_object().ok_or("$.cases: invalid result")?;
        let fields = [
            "name",
            "result_sha256",
            "status",
            "test_sha256",
            "transaction_sha256",
        ];
        if item.len() != fields.len() || fields.iter().any(|k| !item.contains_key(*k)) {
            return Err("$.cases: invalid result fields".into());
        }
        names.push(
            case["name"]
                .as_str()
                .ok_or("$.cases.name: invalid")?
                .to_owned(),
        );
        if case["status"] == "passed" {
            passed += 1;
        } else if case["status"] != "failed" {
            return Err("$.cases.status: invalid".into());
        }
        for field in ["test_sha256", "result_sha256", "transaction_sha256"] {
            let s = case[field].as_str().unwrap_or("");
            if s.len() != 64
                || !s
                    .bytes()
                    .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
            {
                return Err("$.cases: invalid identity".into());
            }
        }
    }
    let mut sorted = names.clone();
    sorted.sort();
    sorted.dedup();
    if sorted != names {
        return Err("$.cases: cases must be unique and sorted".into());
    }
    let total = cases.len();
    let failed = total - passed;
    if value["total"].as_u64() != Some(total as u64)
        || value["passed"].as_u64() != Some(passed as u64)
        || value["failed"].as_u64() != Some(failed as u64)
        || value["status"] != if failed == 0 { "passed" } else { "failed" }
    {
        return Err("$.total: report summary mismatch".into());
    }
    hash(value, "report_sha256")
}
pub fn run_project_tests_0_1(
    source: &str,
    source_name: &str,
    project_sha256: &str,
    tests: &[Value],
) -> Result<Value> {
    if tests.is_empty() {
        return Err("project has no tests".into());
    }
    let mut ordered = tests.to_vec();
    ordered.sort_by(|a, b| a["name"].as_str().cmp(&b["name"].as_str()));
    let mut results = Vec::new();
    let mut passed = 0usize;
    for test in &ordered {
        validate_project_test_case_0_1(test)?;
        let args = test["arguments"].as_array().unwrap();
        let result = run_g_function_values_0_2(
            source,
            source_name,
            test["entrypoint"].as_str().unwrap(),
            args,
        )?;
        let transaction = &result["transaction"];
        let actual = &transaction["outcome"]["receipt"]["result"]["value"];
        let ok =
            transaction["outcome"]["status"] == "succeeded" && actual == &test["expected"]["value"];
        if ok {
            passed += 1;
        }
        results.push(json!({"name":test["name"],"test_sha256":test["test_sha256"],"status":if ok{"passed"}else{"failed"},"result_sha256":result["result_sha256"],"transaction_sha256":transaction["transaction_sha256"]}));
    }
    let total = results.len();
    let failed = total - passed;
    let mut report = json!({"schema":"ailig.test-report/0.1","project_sha256":project_sha256,"status":if failed==0{"passed"}else{"failed"},"total":total,"passed":passed,"failed":failed,"cases":results,"read_only":true});
    let identity = canonical_hash(&report)?;
    report
        .as_object_mut()
        .unwrap()
        .insert("report_sha256".into(), Value::String(identity));
    validate_project_test_report_0_1(&report)?;
    Ok(report)
}
