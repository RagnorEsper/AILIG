use serde_json::{Value, json};

use crate::{
    Result, canonical_hash, execute_project_build_values_0_2, execute_project_build_values_0_3,
    execute_project_build_values_0_4, validate_project_build_0_2, validate_project_build_0_3,
    validate_project_build_0_4, validate_project_test_case_0_1,
};

fn valid_hash(value: &Value) -> bool {
    value.as_str().is_some_and(|text| {
        text.len() == 64
            && text
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    })
}

pub fn validate_project_test_report_0_2(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let fields = [
        "build_sha256",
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
    if object.len() != fields.len() || fields.iter().any(|field| !object.contains_key(*field)) {
        return Err("$: invalid test report 0.2 fields".into());
    }
    if value["schema"] != "ailig.test-report/0.2"
        || value["read_only"] != true
        || !valid_hash(&value["project_sha256"])
        || !valid_hash(&value["build_sha256"])
    {
        return Err("$: unsupported or invalid test report 0.2".into());
    }
    let cases = value["cases"]
        .as_array()
        .filter(|items| !items.is_empty())
        .ok_or("$.cases: must not be empty")?;
    let mut names = Vec::new();
    let mut passed = 0usize;
    for case in cases {
        let item = case.as_object().ok_or("$.cases: invalid result")?;
        let fields = ["name", "outcome_sha256", "status", "test_sha256"];
        if item.len() != fields.len()
            || fields.iter().any(|field| !item.contains_key(*field))
            || !valid_hash(&case["test_sha256"])
            || !valid_hash(&case["outcome_sha256"])
        {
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
    }
    let mut sorted = names.clone();
    sorted.sort();
    sorted.dedup();
    if names != sorted {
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
    if !valid_hash(&value["report_sha256"]) {
        return Err("$.report_sha256: invalid identity".into());
    }
    let mut unsigned = object.clone();
    unsigned.remove("report_sha256");
    if value["report_sha256"].as_str() != Some(&canonical_hash(&Value::Object(unsigned))?) {
        return Err("$.report_sha256: identity mismatch".into());
    }
    Ok(())
}

pub fn run_project_tests_0_2(build: &Value, tests: &[Value]) -> Result<Value> {
    validate_project_build_0_2(build)?;
    run_project_tests_with_executor(build, tests, execute_project_build_values_0_2)
}

pub fn run_project_tests_0_3(build: &Value, tests: &[Value]) -> Result<Value> {
    validate_project_build_0_3(build)?;
    run_project_tests_with_executor(build, tests, execute_project_build_values_0_3)
}

pub fn run_project_tests_0_4(build: &Value, tests: &[Value]) -> Result<Value> {
    validate_project_build_0_4(build)?;
    run_project_tests_with_executor(build, tests, execute_project_build_values_0_4)
}

fn run_project_tests_with_executor(
    build: &Value,
    tests: &[Value],
    execute: fn(&Value, &[Value]) -> Result<Value>,
) -> Result<Value> {
    if tests.is_empty() {
        return Err("project has no tests".into());
    }
    let entrypoint = build["project"]["entrypoint"]
        .as_str()
        .ok_or("project entrypoint missing")?;
    let mut ordered = tests.to_vec();
    ordered.sort_by(|left, right| left["name"].as_str().cmp(&right["name"].as_str()));
    let mut cases = Vec::new();
    let mut passed = 0usize;
    for test in &ordered {
        validate_project_test_case_0_1(test)?;
        if test["entrypoint"].as_str() != Some(entrypoint) {
            return Err("test entrypoint differs from project entrypoint".into());
        }
        let outcome = execute(build, test["arguments"].as_array().expect("validated"))?;
        let ok = outcome["status"] == "succeeded"
            && outcome["receipt"]["result"]["value"] == test["expected"]["value"];
        if ok {
            passed += 1;
        }
        cases.push(json!({"name":test["name"], "test_sha256":test["test_sha256"], "status":if ok{"passed"}else{"failed"}, "outcome_sha256":outcome["outcome_sha256"]}));
    }
    let total = cases.len();
    let failed = total - passed;
    let mut report = json!({"schema":"ailig.test-report/0.2", "project_sha256":build["project"]["project_sha256"], "build_sha256":build["build_sha256"], "status":if failed==0{"passed"}else{"failed"}, "total":total, "passed":passed, "failed":failed, "cases":cases, "read_only":true});
    let hash = canonical_hash(&report)?;
    report
        .as_object_mut()
        .expect("report")
        .insert("report_sha256".to_owned(), Value::String(hash));
    validate_project_test_report_0_2(&report)?;
    Ok(report)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeMap;
    #[test]
    fn runs_multisource_build() {
        let paths = vec!["src/answer.ailig".to_owned(), "src/main.ailig".to_owned()];
        let project =
            crate::build_project_manifest_0_2("tested", "1.0.0", &paths, "app.tested", "main")
                .unwrap();
        let sources = BTreeMap::from([
            (paths[0].clone(), "ailig 0.2\nmodule library.answer\nprofile pure\nexport fn answer() -> i64\n  let value:i64 = 42\n  return value\nend\n".to_owned()),
            (paths[1].clone(), "ailig 0.2\nmodule app.tested\nimport library.answer::answer as answer\nprofile pure\nexport fn main() -> i64\n  let value:i64 = call answer\n  return value\nend\n".to_owned()),
        ]);
        let build = crate::build_project_build_0_2(&project, &sources).unwrap();
        let case =
            crate::build_project_test_case_0_1("returns_42", "main", &[], json!(42)).unwrap();
        let report = run_project_tests_0_2(&build, &[case]).unwrap();
        assert_eq!(report["status"], "passed");
        assert_eq!(report["build_sha256"], build["build_sha256"]);
    }
}
