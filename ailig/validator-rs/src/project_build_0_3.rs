use std::collections::BTreeMap;

use serde_json::{Value, json};
use sha2::{Digest, Sha256};

use crate::project_build_0_2::execute_compiled_project_values_0_2;
use crate::{
    Result, build_g_module_set_source_map_0_2, canonical_hash, compile_g_module_set_0_2,
    validate_project_build_0_2, validate_project_lock_0_1, validate_project_manifest_0_3,
};

fn combined_sources(
    project: &Value,
    sources: &BTreeMap<String, String>,
    dependencies: &[Value],
) -> Result<BTreeMap<String, String>> {
    let expected = project["sources"]
        .as_array()
        .ok_or("project sources invalid")?
        .iter()
        .map(|item| {
            item.as_str()
                .ok_or_else(|| "project source invalid".to_owned())
                .map(str::to_owned)
        })
        .collect::<Result<Vec<_>>>()?;
    if sources.keys().cloned().collect::<Vec<_>>() != expected
        || sources.keys().any(|path| path.starts_with("deps/"))
    {
        return Err("local source set differs or uses reserved deps prefix".into());
    }
    let mut combined = sources.clone();
    for build in dependencies {
        let name = build["project"]["name"]
            .as_str()
            .ok_or("dependency name missing")?;
        for source in build["sources"]
            .as_array()
            .ok_or("dependency sources missing")?
        {
            let path = source["path"]
                .as_str()
                .ok_or("dependency source path missing")?;
            let text = source["text"]
                .as_str()
                .ok_or("dependency source text missing")?;
            if combined
                .insert(format!("deps/{name}/{path}"), text.to_owned())
                .is_some()
            {
                return Err("dependency source path collision".into());
            }
        }
    }
    Ok(combined)
}

fn validate_dependencies(lock: &Value, dependencies: &[Value]) -> Result<()> {
    let locked = lock["dependencies"]
        .as_array()
        .ok_or("lock dependencies invalid")?;
    if locked.len() != dependencies.len() {
        return Err("dependency build count differs from lock".into());
    }
    for (record, build) in locked.iter().zip(dependencies) {
        validate_project_build_0_2(build)?;
        if build["project"]["name"] != record["name"]
            || build["project"]["version"] != record["version"]
            || build["build_sha256"] != record["build_sha256"]
        {
            return Err("dependency build differs from lock".into());
        }
    }
    Ok(())
}

pub fn build_project_build_0_3(
    project: &Value,
    lock: &Value,
    sources: &BTreeMap<String, String>,
    dependencies: &[Value],
) -> Result<Value> {
    validate_project_manifest_0_3(project)?;
    validate_project_lock_0_1(lock, Some(project))?;
    validate_dependencies(lock, dependencies)?;
    let combined = combined_sources(project, sources, dependencies)?;
    let (interface, bodies, symbols) = compile_g_module_set_0_2(
        &combined,
        project["entry_module"]
            .as_str()
            .ok_or("entry module missing")?,
        project["entrypoint"].as_str().ok_or("entrypoint missing")?,
    )?;
    let source_map = build_g_module_set_source_map_0_2(&combined, &interface, &bodies, &symbols)?;
    let records = project["sources"].as_array().expect("validated").iter().map(|path| {
        let path = path.as_str().expect("validated"); let text = &sources[path];
        json!({"path":path, "text":text, "source_sha256":format!("{:x}", Sha256::digest(text.as_bytes()))})
    }).collect::<Vec<_>>();
    let mut build = json!({"schema":"ailig.project-build/0.3", "project":project, "lock":lock, "sources":records, "dependencies":dependencies, "interface":interface, "bodies":bodies, "symbols":symbols, "source_map":source_map, "read_only":true});
    let hash = canonical_hash(&build)?;
    build
        .as_object_mut()
        .expect("build")
        .insert("build_sha256".into(), Value::String(hash));
    validate_project_build_0_3(&build)?;
    Ok(build)
}

pub fn validate_project_build_0_3(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let fields = [
        "bodies",
        "build_sha256",
        "dependencies",
        "interface",
        "lock",
        "project",
        "read_only",
        "schema",
        "source_map",
        "sources",
        "symbols",
    ];
    if object.len() != fields.len()
        || fields.iter().any(|field| !object.contains_key(*field))
        || value["schema"] != "ailig.project-build/0.3"
        || value["read_only"] != true
    {
        return Err("$: invalid project build 0.3 fields".into());
    }
    validate_project_manifest_0_3(&value["project"])?;
    validate_project_lock_0_1(&value["lock"], Some(&value["project"]))?;
    let mut sources = BTreeMap::new();
    for source in value["sources"].as_array().ok_or("$.sources: invalid")? {
        let item = source
            .as_object()
            .ok_or("$.sources: invalid local source")?;
        if item.len() != 3
            || !item.contains_key("path")
            || !item.contains_key("text")
            || !item.contains_key("source_sha256")
        {
            return Err("$.sources: invalid local source fields".into());
        }
        let path = source["path"].as_str().ok_or("$.sources.path: invalid")?;
        let text = source["text"].as_str().ok_or("$.sources.text: invalid")?;
        if source["source_sha256"].as_str()
            != Some(&format!("{:x}", Sha256::digest(text.as_bytes())))
            || sources.insert(path.to_owned(), text.to_owned()).is_some()
        {
            return Err("$.sources: source identity mismatch or duplicate".into());
        }
    }
    let dependencies = value["dependencies"]
        .as_array()
        .ok_or("$.dependencies: invalid")?;
    validate_dependencies(&value["lock"], dependencies)?;
    let combined = combined_sources(&value["project"], &sources, dependencies)?;
    let (interface, bodies, symbols) = compile_g_module_set_0_2(
        &combined,
        value["project"]["entry_module"]
            .as_str()
            .ok_or("entry module missing")?,
        value["project"]["entrypoint"]
            .as_str()
            .ok_or("entrypoint missing")?,
    )?;
    let source_map = build_g_module_set_source_map_0_2(&combined, &interface, &bodies, &symbols)?;
    if value["interface"] != interface
        || value["bodies"] != json!(bodies)
        || value["symbols"] != json!(symbols)
        || value["source_map"] != source_map
    {
        return Err("$.interface: build compilation members mismatch".into());
    }
    let identity = value["build_sha256"]
        .as_str()
        .ok_or("$.build_sha256: invalid")?;
    if identity.len() != 64
        || !identity
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err("$.build_sha256: invalid identity".into());
    }
    let mut unsigned = object.clone();
    unsigned.remove("build_sha256");
    if identity != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.build_sha256: identity mismatch".into());
    }
    Ok(())
}

pub fn execute_project_build_values_0_3(build: &Value, values: &[Value]) -> Result<Value> {
    validate_project_build_0_3(build)?;
    execute_compiled_project_values_0_2(build, values)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn executes_import_from_exact_locked_build() {
        let dependency_sources = BTreeMap::from([("src/answer.ailig".to_owned(), "ailig 0.2\nmodule math.api\nprofile pure\nexport fn answer() -> i64\n  let value:i64 = 42\n  return value\nend\n".to_owned())]);
        let dependency_project = crate::build_project_manifest_0_2(
            "math",
            "1.2.0",
            &dependency_sources.keys().cloned().collect::<Vec<_>>(),
            "math.api",
            "answer",
        )
        .unwrap();
        let dependency =
            crate::build_project_build_0_2(&dependency_project, &dependency_sources).unwrap();
        let sources = BTreeMap::from([("src/main.ailig".to_owned(), "ailig 0.2\nmodule application.main\nimport math.api::answer as answer\nprofile pure\nexport fn main() -> i64\n  let value:i64 = call answer\n  return value\nend\n".to_owned())]);
        let requirements = vec![json!({"name":"math", "requirement":"^1.0.0"})];
        let project = crate::build_project_manifest_0_3(
            "application",
            "1.0.0",
            &sources.keys().cloned().collect::<Vec<_>>(),
            "application.main",
            "main",
            &requirements,
        )
        .unwrap();
        let lock =
            crate::build_project_lock_0_1(&project, std::slice::from_ref(&dependency)).unwrap();
        let build = build_project_build_0_3(&project, &lock, &sources, &[dependency]).unwrap();
        assert_eq!(
            execute_project_build_values_0_3(&build, &[]).unwrap()["receipt"]["result"]["value"],
            42
        );
    }
}
