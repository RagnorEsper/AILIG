//! Typed, lock-fed multi-package linker for structured AILIG-G 0.3.
use crate::g_bounded_parser_0_3::parse_type;
use crate::{
    Result, build_typed_module_interface_0_3, canonical_hash, compile_g_structured_0_3,
    validate_structured_function_body_0_3, validate_structured_linked_module_0_3,
    validate_structured_package_lock_0_3,
};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone)]
struct Import {
    line: usize,
    package: String,
    function: String,
    parameters: Vec<Value>,
    result: Value,
}
type SourceSections = (Vec<String>, Vec<(String, Vec<String>)>);
fn type_text(node: &Value) -> Result<String> {
    if node["kind"] == "primitive" && matches!(node["name"].as_str(), Some("bool" | "u64")) {
        return Ok(node["name"].as_str().unwrap().into());
    }
    if node["kind"] == "bytes" {
        return Ok(format!("bytes<{}>", node["max_bytes"]));
    }
    if node["kind"] == "string" {
        return Ok(format!("string<{}>", node["max_utf8_bytes"]));
    }
    Err("imported signature uses unsupported source type".into())
}
fn default_value(kind: &str) -> &'static str {
    if kind == "bool" {
        "false"
    } else if kind == "u64" {
        "0"
    } else if kind.starts_with("bytes<") {
        "bytes\"\""
    } else {
        "\"\""
    }
}
fn parse_import(text: &str, line: usize) -> Result<Option<Import>> {
    let Some(text) = text.strip_prefix("import ") else {
        return Ok(None);
    };
    let Some((head, result)) = text.split_once(") -> ") else {
        return Err("invalid import declaration".into());
    };
    let Some((symbol, raw)) = head.split_once('(') else {
        return Err("invalid import declaration".into());
    };
    let Some((package, function)) = symbol.rsplit_once('.') else {
        return Err("invalid import symbol".into());
    };
    let mut parameters = Vec::new();
    if !raw.trim().is_empty() {
        for item in raw.split(',') {
            let Some((_, kind)) = item.trim().split_once(':') else {
                return Err("invalid import parameter".into());
            };
            parameters.push(parse_type(kind, line).map_err(|v| v.to_string())?);
        }
    }
    Ok(Some(Import {
        line,
        package: package.into(),
        function: function.into(),
        parameters,
        result: parse_type(result, line).map_err(|v| v.to_string())?,
    }))
}
fn source_sections(source: &str) -> Result<SourceSections> {
    let lines = source.lines().map(str::to_owned).collect::<Vec<_>>();
    if lines.len() < 3 {
        return Err("invalid root source".into());
    }
    let mut sections = Vec::new();
    let mut index = 3;
    while index < lines.len() {
        if lines[index].trim().is_empty() {
            index += 1;
            continue;
        }
        let header = lines[index].trim();
        let declaration = header
            .strip_prefix("export fn ")
            .or_else(|| header.strip_prefix("fn "))
            .ok_or_else(|| format!("unexpected root declaration: {header}"))?;
        let name = declaration
            .split_once('(')
            .ok_or("invalid function declaration")?
            .0
            .to_owned();
        let mut end = index + 1;
        while end < lines.len() && lines[end].trim() != "end" {
            end += 1
        }
        if end == lines.len() {
            return Err("root function has no end".into());
        }
        sections.push((name, lines[index..=end].to_vec()));
        index = end + 1;
    }
    Ok((lines[..3].to_vec(), sections))
}
fn rebind(body: &Value, interface: &Value, name: &str, package: Option<&str>) -> Result<Value> {
    let mut value = body.clone();
    value["interface"] = interface.clone();
    value["function"] = json!(name);
    if let Some(package) = package {
        for block in value["blocks"].as_array_mut().unwrap() {
            for operation in block["operations"].as_array_mut().unwrap() {
                if operation["op"] == "call.pure" {
                    operation["callee"] = json!(format!(
                        "{package}.{}",
                        operation["callee"].as_str().unwrap()
                    ));
                } else if operation["op"] == "call.table" {
                    let names = crate::indirect_call_0_4::targets(operation)?
                        .into_iter()
                        .map(|callee| format!("{package}.{callee}"))
                        .collect::<Vec<_>>();
                    operation["callees"] = json!(names);
                }
            }
        }
    }
    value.as_object_mut().unwrap().remove("body_sha256");
    value["body_sha256"] = json!(canonical_hash(&value)?);
    validate_structured_function_body_0_3(&value)?;
    Ok(value)
}

pub fn link_g_structured_packages_0_3(
    source: &str,
    lock: &Value,
    resolved: &BTreeMap<String, Value>,
) -> Result<Value> {
    validate_structured_package_lock_0_3(lock)?;
    let expected = lock["dependencies"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v["name"].as_str().unwrap().to_owned())
        .collect::<BTreeSet<_>>();
    if resolved.keys().cloned().collect::<BTreeSet<_>>() != expected {
        return Err("resolved package inventory differs from lock".into());
    }
    for item in lock["dependencies"].as_array().unwrap() {
        let name = item["name"].as_str().unwrap();
        if resolved[name]["artifact_sha256"] != item["artifact_sha256"] {
            return Err("resolved package identity differs from lock".into());
        }
    }
    let mut imports = Vec::new();
    let mut kept = Vec::new();
    for (index, line) in source.lines().enumerate() {
        if let Some(import) = parse_import(line.trim(), index + 1)? {
            if !resolved.contains_key(&import.package) {
                return Err(format!("import package is not locked: {}", import.package));
            }
            imports.push(import)
        } else {
            kept.push(line.to_owned())
        }
    }
    if imports.is_empty() {
        return Err("multi-package source has no imports".into());
    }
    let clean = kept.join("\n") + if source.ends_with('\n') { "\n" } else { "" };
    let (preamble, root_sections) = source_sections(&clean)?;
    for import in &imports {
        let symbol = format!("{}.{}", import.package, import.function);
        let linked = &resolved[&import.package]["linked"];
        if !linked["entrypoints"]
            .as_array()
            .unwrap()
            .iter()
            .any(|v| v == &import.function)
        {
            return Err(format!("import is not exported: {symbol}"));
        }
        let declaration = linked["interface"]["functions"]
            .as_array()
            .unwrap()
            .iter()
            .find(|v| v["name"] == import.function)
            .unwrap();
        let types = linked["interface"]["types"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| (v["type_sha256"].as_str().unwrap(), &v["type"]))
            .collect::<BTreeMap<_, _>>();
        let signature = types[declaration["type_sha256"].as_str().unwrap()];
        if signature["parameters"] != json!(import.parameters)
            || signature["result"] != import.result
        {
            return Err(format!("import signature mismatch: {symbol}"));
        }
    }
    let mut dependency_bodies = BTreeMap::<(String, String), Value>::new();
    let mut stubs = Vec::new();
    for (package, artifact) in resolved {
        let linked = &artifact["linked"];
        let types = linked["interface"]["types"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| (v["type_sha256"].as_str().unwrap(), &v["type"]))
            .collect::<BTreeMap<_, _>>();
        for body in linked["bodies"].as_array().unwrap() {
            let function = body["function"].as_str().unwrap();
            let qualified = format!("{package}.{function}");
            let entry = body["blocks"]
                .as_array()
                .unwrap()
                .iter()
                .find(|v| v["name"] == body["entry_block"])
                .unwrap();
            let parameters = entry["parameters"]
                .as_array()
                .unwrap()
                .iter()
                .map(|v| {
                    Ok(format!(
                        "{}:{}",
                        v["name"].as_str().unwrap(),
                        type_text(types[v["type_sha256"].as_str().unwrap()])?
                    ))
                })
                .collect::<Result<Vec<_>>>()?
                .join(", ");
            let declaration = linked["interface"]["functions"]
                .as_array()
                .unwrap()
                .iter()
                .find(|v| v["name"] == function)
                .unwrap();
            let result = type_text(&types[declaration["type_sha256"].as_str().unwrap()]["result"])?;
            stubs.push((
                qualified.clone(),
                vec![
                    format!("fn {qualified}({parameters}) -> {result}"),
                    format!("  block entry({parameters})"),
                    format!(
                        "    let linked-default:{result} = {}",
                        default_value(&result)
                    ),
                    "    return linked-default".into(),
                    "end".into(),
                ],
            ));
            dependency_bodies.insert((package.clone(), function.into()), body.clone());
        }
    }
    let mut all = root_sections.clone();
    all.extend(stubs);
    let names = all.iter().map(|v| v.0.clone()).collect::<Vec<_>>();
    if names.len() != names.iter().collect::<BTreeSet<_>>().len() {
        return Err("imported symbol collides with root function".into());
    }
    all.sort_by_key(|v| v.0.clone());
    let generated = preamble
        .into_iter()
        .chain(all.iter().flat_map(|v| v.1.clone()))
        .collect::<Vec<_>>()
        .join("\n")
        + "\n";
    let (interface, bodies, _) = compile_g_structured_0_3(&generated).map_err(|v| v.to_string())?;
    let mut descriptors = interface["types"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| (v["type_sha256"].as_str().unwrap().to_owned(), v.clone()))
        .collect::<BTreeMap<_, _>>();
    for artifact in resolved.values() {
        for descriptor in artifact["linked"]["interface"]["types"].as_array().unwrap() {
            descriptors.insert(
                descriptor["type_sha256"].as_str().unwrap().to_owned(),
                descriptor.clone(),
            );
        }
    }
    let expanded = build_typed_module_interface_0_3(
        interface["module"].as_str().unwrap(),
        "pure",
        &descriptors.values().cloned().collect::<Vec<_>>(),
        interface["functions"].as_array().unwrap(),
    )?;
    let root_names = root_sections
        .iter()
        .map(|v| v.0.clone())
        .collect::<BTreeSet<_>>();
    let declared = imports
        .iter()
        .map(|item| format!("{}.{}", item.package, item.function))
        .collect::<BTreeSet<_>>();
    for name in &root_names {
        for block in bodies[name]["blocks"].as_array().unwrap() {
            for operation in block["operations"].as_array().unwrap() {
                let calls = match operation["op"].as_str() {
                    Some("call.pure") => vec![operation["callee"].as_str().unwrap()],
                    Some("call.table") => crate::indirect_call_0_4::targets(operation)?,
                    _ => continue,
                };
                for callee in calls {
                    if !root_names.contains(callee) && !declared.contains(callee) {
                        return Err(format!("undeclared package call: {callee}"));
                    }
                }
            }
        }
    }
    let mut final_bodies = BTreeMap::new();
    for (name, body) in &bodies {
        if root_names.contains(name) {
            final_bodies.insert(name.clone(), rebind(body, &expanded, name, None)?);
        }
    }
    for ((package, function), body) in dependency_bodies {
        let name = format!("{package}.{function}");
        final_bodies.insert(
            name.clone(),
            rebind(&body, &expanded, &name, Some(&package))?,
        );
    }
    let declarations = expanded["functions"].as_array().unwrap();
    let body_values = declarations
        .iter()
        .map(|v| final_bodies[v["name"].as_str().unwrap()].clone())
        .collect::<Vec<_>>();
    let entrypoints = declarations
        .iter()
        .filter(|v| v["export"] == true && root_names.contains(v["name"].as_str().unwrap()))
        .map(|v| v["name"].clone())
        .collect::<Vec<_>>();
    let mut linked = json!({"schema":"ailig.structured-linked-module/0.3","interface":expanded,"bodies":body_values,"entrypoints":entrypoints,"read_only":true});
    linked["linked_sha256"] = json!(canonical_hash(&linked)?);
    validate_structured_linked_module_0_3(&linked)?;
    let bindings=imports.iter().map(|v|json!({"package":v.package,"function":v.function,"symbol":format!("{}.{}",v.package,v.function),"artifact_sha256":resolved[&v.package]["artifact_sha256"],"line":v.line})).collect::<Vec<_>>();
    let mut value = json!({"schema":"ailig.structured-package-link/0.3","source_sha256":format!("{:x}",Sha256::digest(source.as_bytes())),"lock_sha256":lock["lock_sha256"],"imports":bindings,"linked":linked,"read_only":true});
    value["link_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}

pub(crate) fn imported_packages(source: &str) -> Result<BTreeSet<String>> {
    let mut packages = BTreeSet::new();
    for (index, line) in source.lines().enumerate() {
        if let Some(import) = parse_import(line.trim(), index + 1)? {
            packages.insert(import.package);
        }
    }
    Ok(packages)
}
