//! One-shot resolve, build and test workflow for structured AILIG packages 0.4.
use crate::{
    Result, StructuredPackageStore03, build_locked_structured_project_0_3, canonical_hash,
    flatten_structured_package_lock_0_4, resolve_structured_package_lock_0_3,
    run_locked_structured_project_tests_0_3, solve_structured_package_lock_0_4,
    validate_structured_project_manifest_0_3, validate_trusted_structured_release_registry_0_4,
};
use serde_json::{Value, json};
pub fn build_resolved_structured_project_0_4(
    manifest: &Value,
    source: &str,
    requirements: &Value,
    releases: &Value,
    store: &StructuredPackageStore03,
) -> Result<Value> {
    validate_structured_project_manifest_0_3(manifest)?;
    let lock = solve_structured_package_lock_0_4(
        manifest["manifest_sha256"].as_str().unwrap_or(""),
        requirements,
        releases,
    )?;
    let flat = flatten_structured_package_lock_0_4(&lock, releases)?;
    let resolved = resolve_structured_package_lock_0_3(&flat, store)?;
    let build = build_locked_structured_project_0_3(manifest, source, &flat, &resolved)?;
    let mut value = json!({"schema":"ailig.resolved-structured-project-build/0.4","manifest_sha256":manifest["manifest_sha256"],"lock":lock,"build":build,"read_only":true});
    value["resolved_build_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn build_trusted_resolved_structured_project_0_4(
    manifest: &Value,
    source: &str,
    requirements: &Value,
    registry: &Value,
    policy: &Value,
    store: &StructuredPackageStore03,
) -> Result<Value> {
    validate_trusted_structured_release_registry_0_4(registry, policy)?;
    let build = build_resolved_structured_project_0_4(
        manifest,
        source,
        requirements,
        &registry["releases"],
        store,
    )?;
    let mut value = json!({"schema":"ailig.trusted-resolved-structured-project-build/0.4","registry_sha256":registry["registry_sha256"],"policy_sha256":policy["policy_sha256"],"resolved_build":build,"read_only":true});
    value["trusted_build_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_resolved_structured_project_build_0_4(
    value: &Value,
    manifest: &Value,
    source: &str,
    requirements: &Value,
    releases: &Value,
    store: &StructuredPackageStore03,
) -> Result<()> {
    if value
        != &build_resolved_structured_project_0_4(manifest, source, requirements, releases, store)?
    {
        return Err("resolved structured project build mismatch".into());
    }
    Ok(())
}
pub fn run_resolved_structured_project_tests_0_4(value: &Value, manifest: &Value) -> Result<Value> {
    if value["schema"] != "ailig.resolved-structured-project-build/0.4" {
        return Err("invalid resolved structured project build".into());
    }
    let report = run_locked_structured_project_tests_0_3(&value["build"], manifest)?;
    let passed = report["passed"].clone();
    let mut result = json!({"schema":"ailig.resolved-structured-project-test-report/0.4","resolved_build_sha256":value["resolved_build_sha256"],"report":report,"passed":passed,"read_only":true});
    result["resolved_report_sha256"] = json!(canonical_hash(&result)?);
    Ok(result)
}
