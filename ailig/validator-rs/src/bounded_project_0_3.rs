//! Independent deterministic project/build/test contracts for bounded AILIG 0.3.
use crate::{
    Result, build_g_bounded_source_map_0_3, canonical_hash, compile_g_bounded_0_3,
    execute_typed_function_body_outcome_0_3,
};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
fn object(value: &Value) -> Result<&Map<String, Value>> {
    value.as_object().ok_or_else(|| "must be object".into())
}
fn exact(value: &Value, names: &[&str]) -> bool {
    value.as_object().is_some_and(|item| {
        item.len() == names.len() && names.iter().all(|name| item.contains_key(*name))
    })
}
fn hash(value: &Value, field: &str) -> Result<()> {
    let mut unsigned = object(value)?.clone();
    let identity = unsigned
        .remove(field)
        .and_then(|item| item.as_str().map(str::to_owned))
        .ok_or_else(|| format!("missing {field}"))?;
    if identity != canonical_hash(&Value::Object(unsigned))? {
        return Err(format!("{field} identity mismatch"));
    }
    Ok(())
}
fn package_name(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
        && !value.starts_with('-')
        && !value.ends_with('-')
}
fn semver(value: &str) -> bool {
    let parts: Vec<_> = value.split('.').collect();
    parts.len() == 3
        && parts.iter().all(|part| {
            !part.is_empty()
                && part.bytes().all(|b| b.is_ascii_digit())
                && (part == &"0" || !part.starts_with('0'))
        })
}
fn source_path(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 4096
        && !value.contains('\\')
        && !value.starts_with('/')
        && !value
            .split('/')
            .any(|part| part.is_empty() || part == "." || part == "..")
        && value.ends_with(".ailig")
}
fn identifier(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 96
        && value.chars().enumerate().all(|(index, c)| {
            matches!(c, '_' | '.' | '-')
                || c.is_ascii_alphanumeric() && (index > 0 || !c.is_ascii_digit())
        })
}
pub fn validate_bounded_project_manifest_0_3(value: &Value) -> Result<()> {
    let fields = [
        "schema",
        "name",
        "version",
        "language",
        "profile",
        "source",
        "entrypoint",
        "max_live_capacity_bytes",
        "read_only",
        "project_sha256",
    ];
    if !exact(value, &fields)
        || value["schema"] != "ailig.bounded-project/0.3"
        || value["language"] != "0.3"
        || value["profile"] != "pure"
        || value["read_only"] != true
    {
        return Err("invalid bounded project 0.3 contract".into());
    }
    if !value["name"].as_str().is_some_and(package_name)
        || !value["version"].as_str().is_some_and(semver)
    {
        return Err("invalid project name or version".into());
    }
    if !value["source"].as_str().is_some_and(source_path) {
        return Err("source must be one safe normalized AILIG path".into());
    }
    if !value["entrypoint"].as_str().is_some_and(identifier) {
        return Err("invalid entrypoint".into());
    }
    if !value["max_live_capacity_bytes"]
        .as_u64()
        .is_some_and(|limit| limit > 0 && limit <= i64::MAX as u64)
    {
        return Err("invalid bounded execution limit".into());
    }
    hash(value, "project_sha256")
}
pub fn build_bounded_project_0_3(project: &Value, source: &str) -> Result<Value> {
    validate_bounded_project_manifest_0_3(project)?;
    let (interface, bodies) = compile_g_bounded_0_3(source).map_err(|value| value.to_string())?;
    let entrypoint = project["entrypoint"].as_str().unwrap();
    if !bodies.contains_key(entrypoint) {
        return Err("entrypoint is not defined".into());
    }
    let path = project["source"].as_str().unwrap();
    let source_map = build_g_bounded_source_map_0_3(source, path, Some(&interface), Some(&bodies))?;
    let mut unsigned = Map::new();
    unsigned.insert("schema".into(), json!("ailig.bounded-project-build/0.3"));
    unsigned.insert("project".into(), project.clone());
    unsigned.insert("source".into(),json!({"path":path,"text":source,"source_sha256":format!("{:x}",Sha256::digest(source.as_bytes()))}));
    unsigned.insert("interface".into(), interface);
    unsigned.insert("bodies".into(), json!(bodies));
    unsigned.insert("source_map".into(), source_map);
    unsigned.insert("read_only".into(), json!(true));
    let identity = canonical_hash(&Value::Object(unsigned.clone()))?;
    unsigned.insert("build_sha256".into(), json!(identity));
    let result = Value::Object(unsigned);
    validate_bounded_project_build_0_3(&result)?;
    Ok(result)
}
pub fn validate_bounded_project_build_0_3(value: &Value) -> Result<()> {
    let fields = [
        "schema",
        "project",
        "source",
        "interface",
        "bodies",
        "source_map",
        "read_only",
        "build_sha256",
    ];
    if !exact(value, &fields)
        || value["schema"] != "ailig.bounded-project-build/0.3"
        || value["read_only"] != true
    {
        return Err("invalid bounded project build 0.3 fields".into());
    }
    validate_bounded_project_manifest_0_3(&value["project"])?;
    let record = &value["source"];
    if !exact(record, &["path", "text", "source_sha256"])
        || record["path"] != value["project"]["source"]
    {
        return Err("invalid source record".into());
    }
    let source = record["text"].as_str().ok_or("invalid source record")?;
    if record["source_sha256"] != format!("{:x}", Sha256::digest(source.as_bytes())) {
        return Err("invalid source record".into());
    }
    let (interface, bodies) = compile_g_bounded_0_3(source).map_err(|value| value.to_string())?;
    let map = build_g_bounded_source_map_0_3(
        source,
        record["path"].as_str().unwrap(),
        Some(&interface),
        Some(&bodies),
    )?;
    let entry = value["project"]["entrypoint"].as_str().unwrap();
    if !bodies.contains_key(entry)
        || value["interface"] != interface
        || value["bodies"] != json!(bodies)
        || value["source_map"] != map
    {
        return Err("build compilation members mismatch".into());
    }
    hash(value, "build_sha256")
}
pub fn execute_bounded_project_0_3(build: &Value, arguments: &Value) -> Result<Value> {
    validate_bounded_project_build_0_3(build)?;
    let entry = build["project"]["entrypoint"].as_str().unwrap();
    execute_typed_function_body_outcome_0_3(
        &build["bodies"][entry],
        arguments,
        &build["project"]["max_live_capacity_bytes"],
    )
}
fn build_test(name: &str, arguments: &Value, expected: &Value) -> Result<Value> {
    if !package_name(name) {
        return Err("invalid test name".into());
    }
    let unsigned = json!({"schema":"ailig.bounded-test-case/0.3","name":name,"arguments":arguments,"expected":expected,"read_only":true});
    let mut result = object(&unsigned)?.clone();
    result.insert("test_sha256".into(), json!(canonical_hash(&unsigned)?));
    Ok(Value::Object(result))
}
pub fn run_bounded_project_tests_0_3(build: &Value, tests: &Value) -> Result<Value> {
    validate_bounded_project_build_0_3(build)?;
    let mut tests = tests
        .as_array()
        .filter(|items| !items.is_empty())
        .ok_or("project tests must be a non-empty array")?
        .clone();
    tests.sort_by_key(|test| test["name"].as_str().unwrap_or("").to_owned());
    let mut names = Vec::new();
    let mut results = Vec::new();
    let mut passed = 0usize;
    for test in tests {
        let name = test["name"].as_str().ok_or("invalid bounded test case")?;
        if test != build_test(name, &test["arguments"], &test["expected"])? {
            return Err("test case identity mismatch".into());
        }
        names.push(name.to_owned());
        let outcome = execute_bounded_project_0_3(build, &test["arguments"])?;
        let ok = outcome["status"] == "succeeded"
            && outcome["receipt"]["result"]["value"] == test["expected"];
        if ok {
            passed += 1;
        }
        results.push(json!({"name":name,"test_sha256":test["test_sha256"],"status":if ok{"passed"}else{"failed"},"outcome_sha256":outcome["outcome_sha256"]}));
    }
    let mut unique = names.clone();
    unique.sort();
    unique.dedup();
    if names != unique {
        return Err("test names must be unique".into());
    }
    let mut unsigned = Map::new();
    unsigned.insert("schema".into(), json!("ailig.bounded-test-report/0.3"));
    unsigned.insert(
        "project_sha256".into(),
        build["project"]["project_sha256"].clone(),
    );
    unsigned.insert("build_sha256".into(), build["build_sha256"].clone());
    unsigned.insert(
        "status".into(),
        json!(if passed == results.len() {
            "passed"
        } else {
            "failed"
        }),
    );
    unsigned.insert("total".into(), json!(results.len()));
    unsigned.insert("passed".into(), json!(passed));
    unsigned.insert("failed".into(), json!(results.len() - passed));
    unsigned.insert("cases".into(), Value::Array(results));
    unsigned.insert("read_only".into(), json!(true));
    let identity = canonical_hash(&Value::Object(unsigned.clone()))?;
    unsigned.insert("report_sha256".into(), json!(identity));
    Ok(Value::Object(unsigned))
}
