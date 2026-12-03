//! Locked multi-package structured project build and test workflow 0.3.
use crate::{
    Result, canonical_hash, execute_structured_linked_module_outcome_0_3,
    link_g_structured_packages_0_3, validate_structured_package_lock_0_3,
    validate_structured_project_manifest_0_3,
};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
pub fn build_locked_structured_project_0_3(
    manifest: &Value,
    source: &str,
    lock: &Value,
    resolved: &BTreeMap<String, Value>,
) -> Result<Value> {
    validate_structured_project_manifest_0_3(manifest)?;
    validate_structured_package_lock_0_3(lock)?;
    if lock["root_manifest_sha256"] != manifest["manifest_sha256"] {
        return Err("lock belongs to another root manifest".into());
    }
    let actual = format!("{:x}", Sha256::digest(source.as_bytes()));
    if manifest["source_sha256"] != actual {
        return Err("root source identity mismatch".into());
    }
    let link = link_g_structured_packages_0_3(source, lock, resolved)?;
    if !link["linked"]["entrypoints"]
        .as_array()
        .unwrap()
        .contains(&manifest["entrypoint"])
    {
        return Err("root entrypoint is not exported".into());
    }
    let mut value = json!({"schema":"ailig.locked-structured-project-build/0.3","manifest_sha256":manifest["manifest_sha256"],"source_sha256":actual,"lock_sha256":lock["lock_sha256"],"link":link,"entrypoint":manifest["entrypoint"],"limits":manifest["limits"],"read_only":true});
    value["build_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_locked_structured_project_build_0_3(
    value: &Value,
    manifest: &Value,
    source: &str,
    lock: &Value,
    resolved: &BTreeMap<String, Value>,
) -> Result<()> {
    if value != &build_locked_structured_project_0_3(manifest, source, lock, resolved)? {
        return Err("locked structured project build mismatch".into());
    }
    Ok(())
}
pub fn run_locked_structured_project_tests_0_3(build: &Value, manifest: &Value) -> Result<Value> {
    validate_structured_project_manifest_0_3(manifest)?;
    if build["manifest_sha256"] != manifest["manifest_sha256"] {
        return Err("build and root manifest differ".into());
    }
    let mut results = Vec::new();
    for test in manifest["tests"].as_array().unwrap() {
        let outcome = execute_structured_linked_module_outcome_0_3(
            &build["link"]["linked"],
            &build["entrypoint"],
            &test["arguments"],
            &build["limits"],
        )?;
        let mut observed = json!({"status":outcome["status"]});
        if outcome["status"] == "succeeded" {
            observed["value"] = outcome["receipt"]["result"]["value"].clone()
        } else {
            observed["failure_code"] = outcome["failure"]["code"].clone()
        }
        results.push(json!({"name":test["name"],"passed":observed==test["expected"],"expected":test["expected"],"observed":observed,"outcome_sha256":outcome["outcome_sha256"]}));
    }
    let passed = results.iter().all(|v| v["passed"] == true);
    let mut value = json!({"schema":"ailig.locked-structured-project-test-report/0.3","build_sha256":build["build_sha256"],"passed":passed,"results":results,"read_only":true});
    value["report_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
