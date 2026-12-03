//! Hermetic structured AILIG-G project builds and declarative tests 0.3.
use crate::{
    Result, build_g_structured_source_map_0_3, build_structured_runtime_artifact_0_3,
    canonical_hash, compile_g_structured_0_3, execute_structured_linked_module_outcome_0_3,
    validate_structured_linked_execution_limits_0_3,
};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeSet;

pub fn build_structured_project_manifest_0_3(
    name: &str,
    source_path: &str,
    source_sha256: &str,
    entrypoint: &str,
    limits: &Value,
    tests: &Value,
) -> Result<Value> {
    if name.is_empty() || source_path.is_empty() || source_path.contains('\\') {
        return Err("invalid structured project identity".into());
    }
    if source_sha256.len() != 64 {
        return Err("invalid source identity".into());
    }
    validate_structured_linked_execution_limits_0_3(limits)?;
    let Some(tests) = tests.as_array() else {
        return Err("invalid declarative tests".into());
    };
    let mut names = Vec::new();
    for test in tests {
        let Some(object) = test.as_object() else {
            return Err("invalid declarative tests".into());
        };
        let members = object.keys().map(String::as_str).collect::<BTreeSet<_>>();
        if members != BTreeSet::from(["arguments", "expected", "name"]) {
            return Err("invalid declarative tests".into());
        }
        let Some(test_name) = test["name"].as_str() else {
            return Err("invalid declarative tests".into());
        };
        names.push(test_name.to_owned());
    }
    let canonical = names
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if names != canonical {
        return Err("test names must be unique and sorted".into());
    }
    let mut value = json!({"schema":"ailig.structured-project-manifest/0.3","name":name,"source_path":source_path,"source_sha256":source_sha256,"entrypoint":entrypoint,"limits":limits,"tests":tests,"read_only":true});
    value["manifest_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_structured_project_manifest_0_3(value: &Value) -> Result<()> {
    let expected = build_structured_project_manifest_0_3(
        value["name"].as_str().unwrap_or(""),
        value["source_path"].as_str().unwrap_or(""),
        value["source_sha256"].as_str().unwrap_or(""),
        value["entrypoint"].as_str().unwrap_or(""),
        &value["limits"],
        &value["tests"],
    )?;
    if value != &expected {
        return Err("structured project manifest mismatch".into());
    }
    Ok(())
}
pub fn build_structured_project_0_3(manifest: &Value, source: &str) -> Result<Value> {
    validate_structured_project_manifest_0_3(manifest)?;
    let actual = format!("{:x}", Sha256::digest(source.as_bytes()));
    if manifest["source_sha256"] != actual {
        return Err("project source identity mismatch".into());
    }
    let (interface, bodies, linked) =
        compile_g_structured_0_3(source).map_err(|v| v.to_string())?;
    let source_map =
        build_g_structured_source_map_0_3(source, manifest["source_path"].as_str().unwrap())?;
    if !linked["entrypoints"]
        .as_array()
        .unwrap()
        .contains(&manifest["entrypoint"])
    {
        return Err("project entrypoint is not exported".into());
    }
    let mut value = json!({"schema":"ailig.structured-project-build/0.3","manifest_sha256":manifest["manifest_sha256"],"source_sha256":actual,"interface":interface,"bodies":bodies,"linked":linked,"source_map":source_map,"entrypoint":manifest["entrypoint"],"limits":manifest["limits"],"read_only":true});
    value["build_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_structured_project_build_0_3(
    value: &Value,
    manifest: &Value,
    source: &str,
) -> Result<()> {
    if value != &build_structured_project_0_3(manifest, source)? {
        return Err("structured project build mismatch".into());
    }
    Ok(())
}
pub fn run_structured_project_tests_0_3(build: &Value, manifest: &Value) -> Result<Value> {
    validate_structured_project_manifest_0_3(manifest)?;
    let fields = [
        "schema",
        "manifest_sha256",
        "source_sha256",
        "interface",
        "bodies",
        "linked",
        "source_map",
        "entrypoint",
        "limits",
        "read_only",
        "build_sha256",
    ];
    if !build.as_object().is_some_and(|object| {
        object.len() == fields.len() && fields.iter().all(|field| object.contains_key(*field))
    }) || build["schema"] != "ailig.structured-project-build/0.3"
        || build["read_only"] != true
    {
        return Err("invalid structured project build fields".into());
    }
    let mut unsigned = build.clone();
    unsigned.as_object_mut().unwrap().remove("build_sha256");
    if build["build_sha256"] != canonical_hash(&unsigned)? {
        return Err("structured project build identity mismatch".into());
    }
    if ["manifest_sha256", "source_sha256", "entrypoint", "limits"]
        .iter()
        .any(|field| build[*field] != manifest[*field])
    {
        return Err("build and manifest differ".into());
    }
    build_structured_runtime_artifact_0_3(build)?;
    let linked_bodies: Map<String, Value> = build["linked"]["bodies"]
        .as_array()
        .unwrap()
        .iter()
        .map(|body| (body["function"].as_str().unwrap().to_owned(), body.clone()))
        .collect();
    if build["source_map"]["source_name"] != manifest["source_path"]
        || build["interface"] != build["linked"]["interface"]
        || build["bodies"] != Value::Object(linked_bodies)
    {
        return Err("structured project build components differ".into());
    }
    let mut results = Vec::new();
    for test in manifest["tests"].as_array().unwrap() {
        let outcome = execute_structured_linked_module_outcome_0_3(
            &build["linked"],
            &build["entrypoint"],
            &test["arguments"],
            &build["limits"],
        )?;
        let mut observed = Map::new();
        observed.insert("status".into(), outcome["status"].clone());
        if outcome["status"] == "succeeded" {
            observed.insert(
                "value".into(),
                outcome["receipt"]["result"]["value"].clone(),
            );
        } else {
            observed.insert("failure_code".into(), outcome["failure"]["code"].clone());
        }
        let observed = Value::Object(observed);
        results.push(json!({"name":test["name"],"passed":observed==test["expected"],"expected":test["expected"],"observed":observed,"outcome_sha256":outcome["outcome_sha256"]}));
    }
    let passed = results.iter().all(|v| v["passed"] == true);
    let mut value = json!({"schema":"ailig.structured-project-test-report/0.3","build_sha256":build["build_sha256"],"passed":passed,"results":results,"read_only":true});
    value["report_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
