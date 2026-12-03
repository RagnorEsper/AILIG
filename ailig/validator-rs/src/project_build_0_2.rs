use std::collections::BTreeMap;

use serde_json::{Value, json};
use sha2::{Digest, Sha256};

use crate::{
    Result, build_g_module_set_source_map_0_2, build_linked_execution_limits_0_2,
    build_linked_execution_requirements_0_2, build_linked_module_0_2, canonical_hash,
    compile_g_module_set_0_2, execute_linked_module_outcome_0_2, validate_project_manifest_0_2,
};

pub fn build_project_build_0_2(
    project: &Value,
    sources: &BTreeMap<String, String>,
) -> Result<Value> {
    validate_project_manifest_0_2(project)?;
    let expected = project["sources"]
        .as_array()
        .ok_or("project sources invalid")?
        .iter()
        .map(|path| {
            path.as_str()
                .ok_or_else(|| "project source path invalid".to_owned())
                .map(str::to_owned)
        })
        .collect::<Result<Vec<_>>>()?;
    if sources.keys().cloned().collect::<Vec<_>>() != expected {
        return Err("source set differs from project manifest".into());
    }
    let entry_module = project["entry_module"]
        .as_str()
        .ok_or("entry module missing")?;
    let entrypoint = project["entrypoint"].as_str().ok_or("entrypoint missing")?;
    let (interface, bodies, symbols) = compile_g_module_set_0_2(sources, entry_module, entrypoint)?;
    let source_map = build_g_module_set_source_map_0_2(sources, &interface, &bodies, &symbols)?;
    let source_records = sources
        .iter()
        .map(|(path, text)| {
            json!({
                "path": path, "text": text,
                "source_sha256": format!("{:x}", Sha256::digest(text.as_bytes())),
            })
        })
        .collect::<Vec<_>>();
    let mut build = json!({
        "schema": "ailig.project-build/0.2", "project": project,
        "sources": source_records, "interface": interface, "bodies": bodies,
        "symbols": symbols, "source_map": source_map, "read_only": true,
    });
    let identity = canonical_hash(&build)?;
    build
        .as_object_mut()
        .expect("build object")
        .insert("build_sha256".into(), Value::String(identity));
    validate_project_build_0_2(&build)?;
    Ok(build)
}

pub fn validate_project_build_0_2(value: &Value) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let fields = [
        "bodies",
        "build_sha256",
        "interface",
        "project",
        "read_only",
        "schema",
        "source_map",
        "sources",
        "symbols",
    ];
    if object.len() != fields.len() || fields.iter().any(|field| !object.contains_key(*field)) {
        return Err("$: invalid project build 0.2 fields".into());
    }
    if value["schema"] != "ailig.project-build/0.2" || value["read_only"] != true {
        return Err("$.schema: unsupported project build 0.2".into());
    }
    validate_project_manifest_0_2(&value["project"])?;
    let records = value["sources"]
        .as_array()
        .ok_or("$.sources: must be an array")?;
    let mut sources = BTreeMap::new();
    let mut order = Vec::new();
    for (index, record) in records.iter().enumerate() {
        let item = record
            .as_object()
            .ok_or_else(|| format!("$.sources[{index}]: invalid source"))?;
        let fields = ["path", "source_sha256", "text"];
        if item.len() != fields.len() || fields.iter().any(|field| !item.contains_key(*field)) {
            return Err(format!("$.sources[{index}]: invalid source fields"));
        }
        let path = record["path"]
            .as_str()
            .ok_or_else(|| format!("$.sources[{index}].path: invalid"))?;
        let text = record["text"]
            .as_str()
            .ok_or_else(|| format!("$.sources[{index}].text: invalid"))?;
        let identity = format!("{:x}", Sha256::digest(text.as_bytes()));
        if record["source_sha256"].as_str() != Some(&identity) {
            return Err(format!("$.sources[{index}].source_sha256: mismatch"));
        }
        if sources.insert(path.to_owned(), text.to_owned()).is_some() {
            return Err(format!("$.sources[{index}].path: duplicate"));
        }
        order.push(path.to_owned());
    }
    let expected = value["project"]["sources"]
        .as_array()
        .ok_or("project sources invalid")?
        .iter()
        .map(|path| path.as_str().unwrap_or("").to_owned())
        .collect::<Vec<_>>();
    if order != expected {
        return Err("$.sources: source order differs from project manifest".into());
    }
    let entry_module = value["project"]["entry_module"]
        .as_str()
        .ok_or("entry module missing")?;
    let entrypoint = value["project"]["entrypoint"]
        .as_str()
        .ok_or("entrypoint missing")?;
    let (interface, bodies, symbols) =
        compile_g_module_set_0_2(&sources, entry_module, entrypoint)?;
    let source_map = build_g_module_set_source_map_0_2(&sources, &interface, &bodies, &symbols)?;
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
        return Err("$.build_sha256: build identity mismatch".into());
    }
    Ok(())
}

pub fn execute_project_build_values_0_2(build: &Value, values: &[Value]) -> Result<Value> {
    validate_project_build_0_2(build)?;
    execute_compiled_project_values_0_2(build, values)
}

pub(crate) fn execute_compiled_project_values_0_2(
    build: &Value,
    values: &[Value],
) -> Result<Value> {
    let project = &build["project"];
    let qualified = format!(
        "{}::{}",
        project["entry_module"]
            .as_str()
            .ok_or("entry module missing")?,
        project["entrypoint"].as_str().ok_or("entrypoint missing")?,
    );
    let entrypoint = build["symbols"][&qualified]
        .as_str()
        .ok_or("entrypoint symbol missing")?;
    let body = &build["bodies"][entrypoint];
    let parameters = body["parameters"]
        .as_array()
        .ok_or("body parameters invalid")?;
    let arguments = values
        .iter()
        .enumerate()
        .map(|(index, value)| {
            let (name, identity) = parameters.get(index).map_or_else(
                || (format!("extra-{index:03}"), "0".repeat(64)),
                |parameter| {
                    (
                        parameter["name"].as_str().unwrap_or("").to_owned(),
                        parameter["type_sha256"].as_str().unwrap_or("").to_owned(),
                    )
                },
            );
            json!({"name": name, "type_sha256": identity, "value": value})
        })
        .collect::<Vec<_>>();
    let bodies = build["bodies"]
        .as_object()
        .ok_or("build bodies invalid")?
        .iter()
        .map(|(name, body)| (name.clone(), body.clone()))
        .collect();
    let selected = [entrypoint.to_owned()];
    let linked = build_linked_module_0_2(&build["interface"], &bodies, Some(&selected))?;
    let requirements = build_linked_execution_requirements_0_2(&linked)?;
    let requirement = requirements["entrypoints"]
        .as_array()
        .and_then(|items| items.iter().find(|item| item["name"] == entrypoint))
        .ok_or("entrypoint requirement absent")?;
    let number = |name: &str| {
        requirement[name]
            .as_u64()
            .ok_or_else(|| format!("invalid requirement {name}"))
    };
    let limits = build_linked_execution_limits_0_2(
        number("call_depth")?,
        number("operations")?,
        number("trace_entries")?,
        number("argument_bytes")?,
        number("peak_live_value_bytes")?,
    )?;
    execute_linked_module_outcome_0_2(&linked, entrypoint, &arguments, &limits)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn builds_and_executes_self_contained_multisource_project() {
        let paths = vec!["src/main.ailig".to_owned(), "src/math.ailig".to_owned()];
        let project =
            crate::build_project_manifest_0_2("multicalc", "1.0.0", &paths, "app.main", "main")
                .unwrap();
        let mut sources = BTreeMap::new();
        sources.insert(
            paths[0].clone(),
            "ailig 0.2\nmodule app.main\nimport library.math::add as add\nprofile pure\nexport fn main() -> i64\nlet left:i64 = 20\nlet right:i64 = 22\nlet answer:i64 = call add left right\nreturn answer\nend\n".to_owned(),
        );
        sources.insert(
            paths[1].clone(),
            "ailig 0.2\nmodule library.math\nprofile pure\nexport fn add(left:i64, right:i64) -> i64\nlet answer:i64 = arith.add left right\nreturn answer\nend\n".to_owned(),
        );
        let build = build_project_build_0_2(&project, &sources).unwrap();
        assert_eq!(build["sources"].as_array().unwrap().len(), 2);
        assert_eq!(build["source_map"]["sources"].as_array().unwrap().len(), 2);
        let outcome = execute_project_build_values_0_2(&build, &[]).unwrap();
        assert_eq!(outcome["receipt"]["result"]["value"], 42);
    }
}
