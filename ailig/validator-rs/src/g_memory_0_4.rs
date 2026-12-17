//! Independent lossless typed memory source compiler.
use crate::{Result, canonical_hash, memory_cir_0_4 as cir};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
fn text(v: &Value) -> Result<&str> {
    v.as_str().ok_or_else(|| "string required".into())
}
fn arr(v: &Value) -> Result<&Vec<Value>> {
    v.as_array().ok_or_else(|| "array required".into())
}
fn wire(v: &Value) -> Result<String> {
    serde_json::to_string(v).map_err(|e| e.to_string())
}
fn payload(s: &str) -> Result<Value> {
    let value: Value = serde_json::from_str(s).map_err(|e| e.to_string())?;
    crate::memory_json_0_4::bounded(&value, 1048576)?;
    if wire(&value)? != s {
        return Err("statement JSON must be canonical".into());
    }
    Ok(value)
}
fn exact(v: &Value, keys: &[&str]) -> Result<()> {
    let o = v.as_object().ok_or("object required")?;
    if o.len() != keys.len() || keys.iter().any(|k| !o.contains_key(*k)) {
        return Err("statement fields differ".into());
    }
    Ok(())
}
fn pair(s: &str) -> Result<(&str, &str)> {
    s.split_once(" = ")
        .ok_or_else(|| "expected declaration = payload".into())
}
fn port(v: &Value, aliases: &BTreeMap<String, Value>) -> Result<Value> {
    let o = v.as_object().ok_or("port requires object")?;
    if !o.contains_key("type") || o.contains_key("type_sha256") {
        return Err("port requires type alias".into());
    }
    let mut p = o.clone();
    let alias = text(&p.remove("type").unwrap())?.to_owned();
    p.insert(
        "type_sha256".into(),
        aliases.get(&alias).ok_or("unknown type alias")?["type_sha256"].clone(),
    );
    Ok(Value::Object(p))
}

fn compile_spans(source: &str) -> Result<(Value, Vec<Value>)> {
    if source.len() > 1048576 {
        return Err("memory source exceeds 1 MiB".into());
    }
    if !crate::source_alias_0_4::valid_lines(source) {
        return Err("expected LF or CRLF statement boundaries".into());
    }
    let lines = source
        .lines()
        .enumerate()
        .map(|(i, l)| (i + 1, l.trim()))
        .filter(|(_, l)| !l.is_empty() && !l.starts_with('#'))
        .collect::<Vec<_>>();
    if lines.len() < 4 || lines[0].1 != "ailig memory 0.4" {
        return Err("expected memory source version".into());
    }
    let module = lines[1]
        .1
        .strip_prefix("module ")
        .ok_or("expected module")?;
    let profile = lines[2]
        .1
        .strip_prefix("profile ")
        .ok_or("expected profile")?;
    let mut aliases = BTreeMap::<String, Value>::new();
    let mut types = BTreeMap::<String, Value>::new();
    let mut declarations = Vec::<Value>::new();
    let mut specs = Vec::<Value>::new();
    let mut statics = Vec::<Value>::new();
    let mut function: Option<Value> = None;
    let mut block: Option<Value> = None;
    let mut spans = Vec::new();
    for (number, line) in &lines[3..] {
        if let Some(rest) = line.strip_prefix("type ").filter(|_| function.is_none()) {
            let (name, s) = pair(rest)?;
            if !crate::memory_operations_0_4::identifier(&json!(name)) || aliases.contains_key(name)
            {
                return Err("invalid or duplicate alias".into());
            }
            let d = crate::build_language_type_descriptor_0_3(profile, payload(s)?)?;
            types.insert(text(&d["type_sha256"])?.to_owned(), d.clone());
            aliases.insert(name.to_owned(), d);
        } else if let Some(rest) = line.strip_prefix("static ").filter(|_| function.is_none()) {
            let (name, s) = pair(rest)?;
            let d = payload(s)?;
            exact(&d, &["region", "type", "value"])?;
            statics.push(json!({"name":name,"region":d["region"],"type_sha256":aliases.get(text(&d["type"])?).ok_or("unknown static type")?["type_sha256"],"value":d["value"]}));
        } else if let Some(rest) = line.strip_prefix("fn ").filter(|_| function.is_none()) {
            let (name, s) = pair(rest)?;
            let d = payload(s)?;
            exact(&d, &["parameters", "result", "effects", "export", "entry"])?;
            let parameters = arr(&d["parameters"])?
                .iter()
                .map(|t| {
                    aliases
                        .get(text(t)?)
                        .map(|d| d["type"].clone())
                        .ok_or_else(|| "unknown parameter alias".into())
                })
                .collect::<Result<Vec<_>>>()?;
            let result = &aliases
                .get(text(&d["result"])?)
                .ok_or("unknown result alias")?["type"];
            let signature = crate::build_language_type_descriptor_0_3(
                profile,
                json!({"kind":"function","parameters":parameters,"result":result,"effects":d["effects"],"abi":"ailig"}),
            )?;
            types.insert(
                text(&signature["type_sha256"])?.to_owned(),
                signature.clone(),
            );
            declarations.push(
                json!({"name":name,"type_sha256":signature["type_sha256"],"export":d["export"]}),
            );
            function = Some(json!({"name":name,"entry":d["entry"],"blocks":[]}));
            spans.push(json!({"line":number,"kind":"function","function":name}));
        } else if let Some(rest) = line
            .strip_prefix("block ")
            .filter(|_| function.is_some() && block.is_none())
        {
            let (name, s) = pair(rest)?;
            let params = arr(&payload(s)?)?
                .iter()
                .map(|p| port(p, &aliases))
                .collect::<Result<Vec<_>>>()?;
            block = Some(json!({"name":name,"parameters":params,"operations":[]}));
            spans.push(json!({"line":number,"kind":"block","function":function.as_ref().unwrap()["name"],"block":name}));
        } else if let Some(rest) = line.strip_prefix("let ").filter(|_| {
            block
                .as_ref()
                .is_some_and(|b| b.get("terminator").is_none())
        }) {
            let (left, right) = pair(rest)?;
            let (name, alias) = left.split_once(':').ok_or("expected output type")?;
            let (opcode, s) = right.split_once(' ').ok_or("expected operation payload")?;
            let mut d = payload(s)?;
            let obj = d.as_object_mut().ok_or("operation requires object")?;
            if !obj.contains_key("inputs")
                || !obj.contains_key("effects")
                || ["id", "op", "outputs"].iter().any(|k| obj.contains_key(*k))
            {
                return Err("operation fields differ".into());
            }
            let inputs = arr(&obj["inputs"])?
                .iter()
                .map(|p| port(p, &aliases))
                .collect::<Result<Vec<_>>>()?;
            d["inputs"] = json!(inputs);
            d["id"] = json!(name);
            d["op"] = json!(opcode);
            d["outputs"] = json!([{"name":"value","type_sha256":aliases.get(alias).ok_or("unknown output alias")?["type_sha256"]}]);
            let b = block.as_mut().unwrap();
            b["operations"].as_array_mut().unwrap().push(d);
            spans.push(json!({"line":number,"kind":"operation","function":function.as_ref().unwrap()["name"],"block":b["name"],"operation":name}));
        } else if ["return ", "jump ", "branch "]
            .iter()
            .any(|k| line.starts_with(k))
            && block
                .as_ref()
                .is_some_and(|b| b.get("terminator").is_none())
        {
            let (kind, s) = line.split_once(' ').unwrap();
            let mut d = payload(s)?;
            if !d.is_object() || d.get("kind").is_some() {
                return Err("terminator fields differ".into());
            }
            d["kind"] = json!(kind);
            match kind {
                "return" => d["value"] = port(&d["value"], &aliases)?,
                "jump" => {
                    d["arguments"] = json!(
                        arr(&d["arguments"])?
                            .iter()
                            .map(|p| port(p, &aliases))
                            .collect::<Result<Vec<_>>>()?
                    )
                }
                _ => {
                    d["condition"] = port(&d["condition"], &aliases)?;
                    for key in ["true_arguments", "false_arguments"] {
                        d[key] = json!(
                            arr(&d[key])?
                                .iter()
                                .map(|p| port(p, &aliases))
                                .collect::<Result<Vec<_>>>()?
                        );
                    }
                }
            }
            block.as_mut().unwrap()["terminator"] = d;
        } else if *line == "endblock"
            && block
                .as_ref()
                .is_some_and(|b| b.get("terminator").is_some())
        {
            function.as_mut().unwrap()["blocks"]
                .as_array_mut()
                .unwrap()
                .push(block.take().unwrap());
        } else if *line == "end"
            && function
                .as_ref()
                .is_some_and(|f| f["blocks"].as_array().is_some_and(|b| !b.is_empty()))
            && block.is_none()
        {
            specs.push(function.take().unwrap());
        } else {
            return Err(format!("line {number}: statement unavailable in scope"));
        }
    }
    if function.is_some() || block.is_some() {
        return Err("unclosed function or block".into());
    }
    declarations.sort_by_key(|d| d["name"].as_str().unwrap_or("").to_owned());
    specs.sort_by_key(|d| d["name"].as_str().unwrap_or("").to_owned());
    statics.sort_by_key(|d| d["name"].as_str().unwrap_or("").to_owned());
    let interface = crate::build_typed_module_interface_0_3(
        module,
        profile,
        &types.into_values().collect::<Vec<_>>(),
        &declarations,
    )?;
    let bodies = specs
        .iter()
        .map(|f| {
            cir::build_body(
                &interface,
                text(&f["name"])?,
                text(&f["entry"])?,
                arr(&f["blocks"])?,
            )
        })
        .collect::<Result<Vec<_>>>()?;
    let exports = declarations
        .iter()
        .filter(|d| d["export"] == true)
        .map(|d| d["name"].clone())
        .collect::<Vec<_>>();
    Ok((cir::build(&interface, &bodies, &exports, &statics)?, spans))
}
pub fn compile(source: &str) -> Result<Value> {
    Ok(compile_spans(source)?.0)
}
fn source_port(p: &Value, aliases: &BTreeMap<String, String>) -> Result<Value> {
    let mut out = p.as_object().ok_or("port requires object")?.clone();
    let id = out.remove("type_sha256").ok_or("port requires identity")?;
    out.insert(
        "type".into(),
        json!(aliases.get(text(&id)?).ok_or("type alias absent")?),
    );
    Ok(Value::Object(out))
}
pub fn format_module(module: &Value) -> Result<String> {
    cir::validate(module)?;
    let interface = &module["interface"];
    let types = arr(&interface["types"])?;
    let aliases = types
        .iter()
        .enumerate()
        .map(|(n, t)| Ok((text(&t["type_sha256"])?.to_owned(), format!("t{n:04}"))))
        .collect::<Result<BTreeMap<_, _>>>()?;
    let descriptors = types
        .iter()
        .map(|t| Ok((text(&t["type_sha256"])?.to_owned(), &t["type"])))
        .collect::<Result<BTreeMap<_, _>>>()?;
    let by_node = types
        .iter()
        .map(|t| Ok((wire(&t["type"])?, text(&t["type_sha256"])?.to_owned())))
        .collect::<Result<BTreeMap<_, _>>>()?;
    let mut lines = vec![
        "ailig memory 0.4".to_owned(),
        format!("module {}", text(&interface["module"])?),
        format!("profile {}", text(&interface["profile"])?),
    ];
    for t in types {
        lines.push(format!(
            "type {} = {}",
            aliases[text(&t["type_sha256"])?],
            wire(&t["type"])?
        ));
    }
    for s in arr(&module["statics"])? {
        lines.push(format!("static {} = {}",text(&s["name"])?,wire(&json!({"region":s["region"],"type":aliases[text(&s["type_sha256"])?],"value":s["value"]}))?));
    }
    for (declaration, body) in arr(&interface["functions"])?
        .iter()
        .zip(arr(&module["bodies"])?)
    {
        let signature = descriptors[text(&declaration["type_sha256"])?];
        let params = arr(&signature["parameters"])?
            .iter()
            .map(|t| Ok(json!(aliases[&by_node[&wire(t)?]])))
            .collect::<Result<Vec<_>>>()?;
        let data = json!({"entry":body["entry_block"],"parameters":params,"result":aliases[&by_node[&wire(&signature["result"])?]],"effects":signature["effects"],"export":declaration["export"]});
        lines.push(format!(
            "fn {} = {}",
            text(&declaration["name"])?,
            wire(&data)?
        ));
        for block in arr(&body["blocks"])? {
            let params = arr(&block["parameters"])?
                .iter()
                .map(|p| source_port(p, &aliases))
                .collect::<Result<Vec<_>>>()?;
            lines.push(format!(
                "block {} = {}",
                text(&block["name"])?,
                wire(&json!(params))?
            ));
            for op in arr(&block["operations"])? {
                let mut d = op.as_object().unwrap().clone();
                for k in ["id", "op", "outputs", "inputs"] {
                    d.remove(k);
                }
                d.insert(
                    "inputs".into(),
                    json!(
                        arr(&op["inputs"])?
                            .iter()
                            .map(|p| source_port(p, &aliases))
                            .collect::<Result<Vec<_>>>()?
                    ),
                );
                lines.push(format!(
                    "let {}:{} = {} {}",
                    text(&op["id"])?,
                    aliases[text(&op["outputs"][0]["type_sha256"])?],
                    text(&op["op"])?,
                    wire(&Value::Object(d))?
                ));
            }
            let t = &block["terminator"];
            let mut d = t.clone();
            d.as_object_mut().unwrap().remove("kind");
            match text(&t["kind"])? {
                "return" => d["value"] = source_port(&d["value"], &aliases)?,
                "jump" => {
                    d["arguments"] = json!(
                        arr(&d["arguments"])?
                            .iter()
                            .map(|p| source_port(p, &aliases))
                            .collect::<Result<Vec<_>>>()?
                    )
                }
                _ => {
                    d["condition"] = source_port(&d["condition"], &aliases)?;
                    for k in ["true_arguments", "false_arguments"] {
                        d[k] = json!(
                            arr(&d[k])?
                                .iter()
                                .map(|p| source_port(p, &aliases))
                                .collect::<Result<Vec<_>>>()?
                        );
                    }
                }
            }
            lines.extend([
                format!("{} {}", text(&t["kind"])?, wire(&d)?),
                "endblock".into(),
            ]);
        }
        lines.push("end".into());
    }
    let result = lines.join("\n") + "\n";
    if result.len() > 1048576 {
        return Err("formatted memory source exceeds 1 MiB".into());
    }
    Ok(result)
}
pub fn format(source: &str) -> Result<String> {
    format_module(&compile(source)?)
}
pub fn source_map(source: &str, name: &str) -> Result<Value> {
    let (module, spans) = compile_spans(source)?;
    if name.is_empty() || name.chars().count() > 256 {
        return Err("invalid source name".into());
    }
    let mut value = json!({"schema":"ailig.g-memory-source-map/0.4","source_name":name,"source_sha256":format!("{:x}",Sha256::digest(source.as_bytes())),"memory_module_sha256":module["memory_module_sha256"],"spans":spans,"read_only":true});
    value["source_map_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
