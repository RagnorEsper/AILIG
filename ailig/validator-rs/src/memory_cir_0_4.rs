//! Versioned structured memory modules and lexical unsafe control-flow admission.
use crate::{Result, canonical_hash, memory_operations_0_4 as operations};
use serde_json::{Value, json};
use std::collections::BTreeMap;

fn text(v: &Value) -> Result<&str> {
    v.as_str().ok_or_else(|| "string required".into())
}
fn array(v: &Value) -> Result<&Vec<Value>> {
    v.as_array().ok_or_else(|| "array required".into())
}
fn exact(v: &Value, keys: &[&str]) -> Result<()> {
    let o = v.as_object().ok_or("object required")?;
    if o.len() != keys.len() || keys.iter().any(|k| !o.contains_key(*k)) {
        return Err("memory module members differ".into());
    }
    Ok(())
}

pub(crate) fn unsafe_requirement(
    operation: &Value,
    descriptors: &BTreeMap<String, Value>,
) -> Result<Option<&'static str>> {
    let op = text(&operation["op"])?;
    Ok(match op {
        "ptr.load" | "ptr.store" | "ptr.to-reference" => Some("memory.pointer-dereference"),
        "ptr.cast" | "ptr.with-address" | "ptr.from-address" | "ref.to-raw"
        | "mem.alloc-uninit" => Some("memory.raw-cast"),
        "mem.alloc" | "mem.free" => {
            let port = if op == "mem.alloc" {
                &operation["outputs"][0]
            } else {
                &operation["inputs"][0]
            };
            if descriptors[text(&port["type_sha256"])?]["kind"] == "pointer" {
                Some("memory.raw-cast")
            } else {
                None
            }
        }
        _ => None,
    })
}

fn unsafe_flow(body: &Value, descriptors: &BTreeMap<String, Value>) -> Result<()> {
    let blocks = array(&body["blocks"])?
        .iter()
        .map(|b| Ok((text(&b["name"])?.to_owned(), b)))
        .collect::<Result<BTreeMap<_, _>>>()?;
    let mut edges = BTreeMap::new();
    for (name, block) in &blocks {
        let term = &block["terminator"];
        let next = match text(&term["kind"])? {
            "return" => vec![],
            "jump" => vec![text(&term["target"])?.to_owned()],
            _ => vec![
                text(&term["true_target"])?.to_owned(),
                text(&term["false_target"])?.to_owned(),
            ],
        };
        edges.insert(name.clone(), next);
    }
    type Stack = Vec<(String, String, Vec<String>)>;
    let mut incoming =
        BTreeMap::<String, Stack>::from([(text(&body["entry_block"])?.to_owned(), Vec::new())]);
    for name in crate::graph_order_0_4::order(&edges, "$.blocks", "memory unsafe flow")?
        .into_iter()
        .rev()
    {
        let mut stack = incoming
            .get(&name)
            .ok_or("unreachable unsafe block")?
            .clone();
        for operation in array(&blocks[&name]["operations"])? {
            match text(&operation["op"])? {
                "unsafe.begin" => {
                    if stack.len() >= 16 {
                        return Err("unsafe nesting exceeds policy".into());
                    }
                    let ops = array(&operation["operations"])?
                        .iter()
                        .map(|o| Ok(text(o)?.to_owned()))
                        .collect::<Result<Vec<_>>>()?;
                    stack.push((name.clone(), text(&operation["id"])?.to_owned(), ops));
                }
                "unsafe.end" => {
                    if stack.pop().is_none() {
                        return Err("unsafe end without begin".into());
                    }
                }
                _ => {
                    if let Some(required) = unsafe_requirement(operation, descriptors)?
                        && stack
                            .last()
                            .is_none_or(|s| !s.2.iter().any(|o| o == required))
                    {
                        return Err("raw operation lacks lexical unsafe obligation".into());
                    }
                }
            }
        }
        if edges[&name].is_empty() && !stack.is_empty() {
            return Err("unsafe scope remains open at return".into());
        }
        for target in &edges[&name] {
            if incoming.get(target).is_some_and(|s| *s != stack) {
                return Err("unsafe scopes differ at control-flow join".into());
            }
            incoming.insert(target.clone(), stack.clone());
        }
    }
    Ok(())
}

pub fn validate_body(value: &Value) -> Result<()> {
    crate::memory_json_0_4::bounded(value, 8 * 1048576)?;
    crate::structured_control_flow_0_3::validate_structured_memory_function_body_0_4(value)?;
    let descriptors = array(&value["interface"]["types"])?
        .iter()
        .map(|t| Ok((text(&t["type_sha256"])?.to_owned(), t["type"].clone())))
        .collect::<Result<BTreeMap<_, _>>>()?;
    unsafe_flow(value, &descriptors)
}
pub fn build_body(
    interface: &Value,
    function: &str,
    entry: &str,
    blocks: &[Value],
) -> Result<Value> {
    let mut value = json!({"schema":"ailig.structured-memory-function-body/0.4","interface":interface,"function":function,"entry_block":entry,"blocks":blocks,"read_only":true});
    crate::memory_json_0_4::bounded(&value, 8 * 1048576)?;
    value["body_sha256"] = json!(canonical_hash(&value)?);
    validate_body(&value)?;
    Ok(value)
}

pub fn validate(module: &Value) -> Result<()> {
    crate::memory_json_0_4::bounded(module, 8 * 1048576)?;
    exact(
        module,
        &[
            "schema",
            "interface",
            "bodies",
            "entrypoints",
            "statics",
            "read_only",
            "memory_module_sha256",
        ],
    )?;
    if module["schema"] != "ailig.structured-memory-module/0.4" || module["read_only"] != true {
        return Err("unsupported memory module".into());
    }
    let interface = &module["interface"];
    if interface["schema"] != "ailig.typed-module-interface/0.3" {
        return Err("memory module requires interface 0.3".into());
    }
    crate::validate_typed_module_interface_0_3(interface)?;
    let functions = array(&interface["functions"])?;
    let types = array(&interface["types"])?;
    if functions.is_empty() || functions.len() > 64 || types.len() > 4096 {
        return Err("memory interface exceeds bootstrap policy".into());
    }
    let descriptors = types
        .iter()
        .map(|t| Ok((text(&t["type_sha256"])?.to_owned(), t["type"].clone())))
        .collect::<Result<BTreeMap<_, _>>>()?;
    let bodies = array(&module["bodies"])?;
    let expected = functions
        .iter()
        .map(|f| text(&f["name"]))
        .collect::<Result<Vec<_>>>()?;
    if bodies.len() != functions.len()
        || bodies
            .iter()
            .map(|b| b["function"].as_str())
            .ne(expected.iter().map(|s| Some(*s)))
    {
        return Err("memory bodies must cover declarations in order".into());
    }
    let exports = functions
        .iter()
        .filter(|f| f["export"] == true)
        .map(|f| text(&f["name"]))
        .collect::<Result<Vec<_>>>()?;
    let entries = array(&module["entrypoints"])?
        .iter()
        .map(text)
        .collect::<Result<Vec<_>>>()?;
    if entries.is_empty()
        || entries.windows(2).any(|w| w[0] >= w[1])
        || entries.iter().any(|e| !exports.contains(e))
    {
        return Err("invalid memory entrypoints".into());
    }
    let statics = array(&module["statics"])?;
    if statics.len() > 64 {
        return Err("too many static objects".into());
    }
    let mut names = Vec::new();
    let mut static_table = BTreeMap::new();
    for object in statics {
        exact(object, &["name", "region", "type_sha256", "value"])?;
        if !operations::identifier(&object["name"]) || !operations::identifier(&object["region"]) {
            return Err("invalid static identity/region".into());
        }
        let identity = text(&object["type_sha256"])?;
        let node = descriptors.get(identity).ok_or("unknown static type")?;
        crate::memory_values_0_4::validate(node, &object["value"], None, true, true, 64)?;
        let name = text(&object["name"])?;
        names.push(name);
        static_table.insert(name, object);
    }
    if names.windows(2).any(|w| w[0] >= w[1]) {
        return Err("static names must be unique sorted".into());
    }
    let mut edges = expected
        .iter()
        .map(|s| (s.to_string(), Vec::<String>::new()))
        .collect::<BTreeMap<_, _>>();
    let (mut block_count, mut operation_count) = (0, 0);
    for body in bodies {
        if body["interface"] != *interface {
            return Err("memory body interface differs".into());
        }
        let function = text(&body["function"])?;
        let declaration = functions
            .iter()
            .find(|f| f["name"] == function)
            .ok_or("unknown body function")?;
        let signature = &descriptors[text(&declaration["type_sha256"])?];
        if array(&signature["parameters"])?.len() > 64 {
            return Err("too many function parameters".into());
        }
        let effects = array(&signature["effects"])?;
        if effects.contains(&json!("memory.unsafe")) && !effects.contains(&json!("memory")) {
            return Err("unsafe effect requires memory effect".into());
        }
        validate_body(body)?;
        block_count += array(&body["blocks"])?.len();
        for block in array(&body["blocks"])? {
            operation_count += array(&block["operations"])?.len();
            for operation in array(&block["operations"])? {
                match text(&operation["op"])? {
                    "call.pure" | "call.memory" => edges
                        .get_mut(function)
                        .unwrap()
                        .push(text(&operation["callee"])?.to_owned()),
                    "call.table" => edges.get_mut(function).unwrap().extend(
                        crate::indirect_call_0_4::targets(operation)?
                            .into_iter()
                            .map(str::to_owned),
                    ),
                    "mem.static" => {
                        let object = static_table
                            .get(text(&operation["static"])?)
                            .ok_or("unknown static declaration")?;
                        let out = &descriptors[text(&operation["outputs"][0]["type_sha256"])?];
                        if out["region"] != object["region"]
                            || out["target"] != descriptors[text(&object["type_sha256"])?]
                        {
                            return Err("static reference type differs".into());
                        }
                    }
                    _ => (),
                }
            }
        }
    }
    if block_count > 4096 || operation_count > 10000 {
        return Err("memory code exceeds bootstrap policy".into());
    }
    for children in edges.values_mut() {
        children.sort();
        children.dedup();
    }
    let mut depths = BTreeMap::<String, u64>::new();
    for name in crate::graph_order_0_4::order(&edges, "$.bodies", "structured call graph")? {
        let depth = 1 + edges[&name].iter().map(|n| depths[n]).max().unwrap_or(0);
        if depth > 64 {
            return Err("reference interpreter call depth exceeds 64".into());
        }
        depths.insert(name, depth);
    }
    let mut unsigned = module.clone();
    unsigned
        .as_object_mut()
        .unwrap()
        .remove("memory_module_sha256");
    if module["memory_module_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("memory module identity differs".into());
    }
    Ok(())
}
pub fn build(
    interface: &Value,
    bodies: &[Value],
    entrypoints: &[Value],
    statics: &[Value],
) -> Result<Value> {
    let mut value = json!({"schema":"ailig.structured-memory-module/0.4","interface":interface,"bodies":bodies,"entrypoints":entrypoints,"statics":statics,"read_only":true});
    crate::memory_json_0_4::bounded(&value, 8 * 1048576)?;
    value["memory_module_sha256"] = json!(canonical_hash(&value)?);
    validate(&value)?;
    Ok(value)
}
