use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Value, json};
use sha2::{Digest, Sha256};

use crate::project_build_0_2::execute_compiled_project_values_0_2;
use crate::{
    Result, build_g_module_set_source_map_0_2, canonical_hash, compile_g_module_set_0_2,
    validate_project_build_0_2, validate_project_build_0_3, validate_project_lock_0_1,
    validate_project_manifest_0_3,
};

const MAX_PACKAGES: usize = 256;
const MAX_DEPTH: usize = 32;

fn children(build: &Value) -> Result<&[Value]> {
    if build["schema"] == "ailig.project-build/0.2" {
        Ok(&[])
    } else {
        build["dependencies"]
            .as_array()
            .map(Vec::as_slice)
            .ok_or_else(|| "dependency build children invalid".to_owned())
    }
}

fn validate_supported(build: &Value, depth: usize) -> Result<()> {
    if depth > MAX_DEPTH {
        return Err("dependency graph exceeds maximum depth".into());
    }
    match build["schema"].as_str() {
        Some("ailig.project-build/0.2") => validate_project_build_0_2(build),
        Some("ailig.project-build/0.3") => validate_project_build_0_3(build),
        Some("ailig.project-build/0.4") => validate_project_build_0_4_depth(build, depth),
        _ => Err("unsupported dependency build schema".into()),
    }
}

type SeenPackages<'a> = BTreeMap<String, (String, &'a Value, bool)>;

fn visit<'a>(
    build: &'a Value,
    root: &str,
    stack: &mut Vec<String>,
    direct: bool,
    depth: usize,
    seen: &mut SeenPackages<'a>,
) -> Result<()> {
    validate_supported(build, depth)?;
    let name = build["project"]["name"]
        .as_str()
        .ok_or("dependency name missing")?;
    let identity = build["build_sha256"]
        .as_str()
        .ok_or("dependency identity missing")?;
    if name == root || stack.iter().any(|item| item == name) {
        return Err(format!("dependency cycle through {name}"));
    }
    if let Some((previous, _, was_direct)) = seen.get_mut(name) {
        if previous != identity {
            return Err(format!("conflicting builds for package {name}"));
        }
        *was_direct |= direct;
        return Ok(());
    }
    if seen.len() >= MAX_PACKAGES {
        return Err("dependency graph exceeds package limit".into());
    }
    seen.insert(name.to_owned(), (identity.to_owned(), build, direct));
    stack.push(name.to_owned());
    for child in children(build)? {
        visit(child, root, stack, false, depth + 1, seen)?;
    }
    stack.pop();
    Ok(())
}

fn inventory<'a>(root: &str, dependencies: &'a [Value]) -> Result<(Vec<Value>, SeenPackages<'a>)> {
    let mut seen = BTreeMap::new();
    for dependency in dependencies {
        visit(dependency, root, &mut Vec::new(), true, 1, &mut seen)?;
    }
    let packages = seen.iter().map(|(name, (identity, build, direct))| {
        let mut dependency_names = children(build)?.iter().map(|child| child["project"]["name"].as_str().ok_or_else(|| "child name missing".to_owned()).map(str::to_owned)).collect::<Result<Vec<_>>>()?;
        dependency_names.sort();
        Ok(json!({"name":name, "version":build["project"]["version"], "build_sha256":identity, "direct":direct, "dependencies":dependency_names}))
    }).collect::<Result<Vec<_>>>()?;
    Ok((packages, seen))
}

fn combined_sources(
    project: &Value,
    sources: &BTreeMap<String, String>,
    dependencies: &[Value],
    seen: &SeenPackages<'_>,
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
    let mut emitted = BTreeSet::new();
    fn emit(
        build: &Value,
        seen: &SeenPackages<'_>,
        emitted: &mut BTreeSet<String>,
        combined: &mut BTreeMap<String, String>,
    ) -> Result<()> {
        let name = build["project"]["name"]
            .as_str()
            .ok_or("dependency name missing")?;
        if !emitted.insert(name.to_owned()) {
            return Ok(());
        }
        if seen.get(name).map(|item| item.0.as_str()) != build["build_sha256"].as_str() {
            return Err("package inventory identity mismatch".into());
        }
        for source in build["sources"]
            .as_array()
            .ok_or("dependency sources missing")?
        {
            let path = format!(
                "deps/{name}/{}",
                source["path"].as_str().ok_or("dependency path missing")?
            );
            let text = source["text"]
                .as_str()
                .ok_or("dependency text missing")?
                .to_owned();
            if combined.insert(path, text).is_some() {
                return Err("dependency source path collision".into());
            }
        }
        for child in children(build)? {
            emit(child, seen, emitted, combined)?;
        }
        Ok(())
    }
    for dependency in dependencies {
        emit(dependency, seen, &mut emitted, &mut combined)?;
    }
    Ok(combined)
}

fn validate_direct(lock: &Value, dependencies: &[Value], depth: usize) -> Result<()> {
    let locked = lock["dependencies"]
        .as_array()
        .ok_or("lock dependencies invalid")?;
    if locked.len() != dependencies.len() {
        return Err("direct dependency count differs from lock".into());
    }
    for (record, build) in locked.iter().zip(dependencies) {
        validate_supported(build, depth)?;
        if build["project"]["name"] != record["name"]
            || build["project"]["version"] != record["version"]
            || build["build_sha256"] != record["build_sha256"]
        {
            return Err("direct dependency differs from lock".into());
        }
    }
    Ok(())
}

pub fn build_project_build_0_4(
    project: &Value,
    lock: &Value,
    sources: &BTreeMap<String, String>,
    dependencies: &[Value],
) -> Result<Value> {
    validate_project_manifest_0_3(project)?;
    validate_project_lock_0_1(lock, Some(project))?;
    validate_direct(lock, dependencies, 1)?;
    let (packages, seen) = inventory(
        project["name"].as_str().ok_or("project name missing")?,
        dependencies,
    )?;
    let combined = combined_sources(project, sources, dependencies, &seen)?;
    let (interface, bodies, symbols) = compile_g_module_set_0_2(
        &combined,
        project["entry_module"]
            .as_str()
            .ok_or("entry module missing")?,
        project["entrypoint"].as_str().ok_or("entrypoint missing")?,
    )?;
    let source_map = build_g_module_set_source_map_0_2(&combined, &interface, &bodies, &symbols)?;
    let records = project["sources"].as_array().expect("validated").iter().map(|path| { let path = path.as_str().expect("validated"); let text = &sources[path]; json!({"path":path, "text":text, "source_sha256":format!("{:x}", Sha256::digest(text.as_bytes()))}) }).collect::<Vec<_>>();
    let mut build = json!({"schema":"ailig.project-build/0.4", "project":project, "lock":lock, "sources":records, "dependencies":dependencies, "packages":packages, "interface":interface, "bodies":bodies, "symbols":symbols, "source_map":source_map, "read_only":true});
    let hash = canonical_hash(&build)?;
    build
        .as_object_mut()
        .expect("build")
        .insert("build_sha256".into(), Value::String(hash));
    validate_project_build_0_4(&build)?;
    Ok(build)
}

fn validate_project_build_0_4_depth(value: &Value, depth: usize) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let fields = [
        "bodies",
        "build_sha256",
        "dependencies",
        "interface",
        "lock",
        "packages",
        "project",
        "read_only",
        "schema",
        "source_map",
        "sources",
        "symbols",
    ];
    if object.len() != fields.len()
        || fields.iter().any(|field| !object.contains_key(*field))
        || value["schema"] != "ailig.project-build/0.4"
        || value["read_only"] != true
    {
        return Err("$: invalid project build 0.4 fields".into());
    }
    validate_project_manifest_0_3(&value["project"])?;
    validate_project_lock_0_1(&value["lock"], Some(&value["project"]))?;
    let mut sources = BTreeMap::new();
    for source in value["sources"].as_array().ok_or("$.sources: invalid")? {
        let item = source.as_object().ok_or("$.sources: invalid source")?;
        if item.len() != 3
            || !item.contains_key("path")
            || !item.contains_key("text")
            || !item.contains_key("source_sha256")
        {
            return Err("$.sources: invalid source fields".into());
        }
        let path = source["path"].as_str().ok_or("source path invalid")?;
        let text = source["text"].as_str().ok_or("source text invalid")?;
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
    validate_direct(&value["lock"], dependencies, depth + 1)?;
    let (packages, seen) = inventory(
        value["project"]["name"]
            .as_str()
            .ok_or("project name missing")?,
        dependencies,
    )?;
    if value["packages"] != json!(packages) {
        return Err("$.packages: package inventory mismatch".into());
    }
    let combined = combined_sources(&value["project"], &sources, dependencies, &seen)?;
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

pub fn validate_project_build_0_4(value: &Value) -> Result<()> {
    validate_project_build_0_4_depth(value, 0)
}
pub fn execute_project_build_values_0_4(build: &Value, values: &[Value]) -> Result<Value> {
    validate_project_build_0_4(build)?;
    execute_compiled_project_values_0_2(build, values)
}
