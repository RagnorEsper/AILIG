//! Independent experimental four-profile source projection of value computation.
use crate::{Result, canonical_hash, compile_g_structured_0_3, format_g_structured_0_3};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
type Compilation = (Value, BTreeMap<String, Value>, Value);

fn split(source: &str) -> Result<(String, String)> {
    if source.len() > 1048576 {
        return Err("profile source exceeds policy".into());
    }
    if !crate::source_alias_0_4::valid_lines(source) {
        return Err("expected LF or CRLF statement boundaries".into());
    }
    let mut lines = source
        .split_inclusive('\n')
        .map(str::to_owned)
        .collect::<Vec<_>>();
    let meaningful = lines
        .iter()
        .enumerate()
        .filter(|(_, s)| !s.trim().is_empty() && !s.trim().starts_with('#'))
        .map(|(i, s)| (i, s.trim()))
        .collect::<Vec<_>>();
    if meaningful.len() < 3
        || meaningful[0].1 != "ailig 0.4"
        || ![
            "profile pure",
            "profile hosted",
            "profile systems",
            "profile freestanding",
        ]
        .contains(&meaningful[2].1)
    {
        return Err("expected ailig 0.4 and an explicit supported profile".into());
    }
    let profile = meaningful[2].1[8..].to_owned();
    for (index, text) in [
        (meaningful[0].0, "ailig 0.3"),
        (meaningful[2].0, "profile pure"),
    ] {
        let ending = if lines[index].ends_with("\r\n") {
            "\r\n"
        } else {
            "\n"
        };
        lines[index] = text.to_owned() + ending;
    }
    Ok((lines.concat(), profile))
}

fn ports(value: &Value, identities: &BTreeMap<String, String>) -> Result<Value> {
    match value {
        Value::Object(object) => {
            let mut result = serde_json::Map::new();
            for (key, item) in object {
                result.insert(
                    key.clone(),
                    if key == "type_sha256" {
                        json!(
                            identities
                                .get(item.as_str().ok_or("invalid port type")?)
                                .ok_or("unknown port type")?
                        )
                    } else if key == "literal" {
                        item.clone()
                    } else {
                        ports(item, identities)?
                    },
                );
            }
            Ok(Value::Object(result))
        }
        Value::Array(items) => Ok(Value::Array(
            items
                .iter()
                .map(|i| ports(i, identities))
                .collect::<Result<Vec<_>>>()?,
        )),
        _ => Ok(value.clone()),
    }
}

pub(crate) fn compile(source: &str) -> Result<Compilation> {
    let (body, profile) = split(source)?;
    let (original, bodies, linked) =
        compile_g_structured_0_3(&body).map_err(|e| format!("{e:?}"))?;
    if profile == "pure" {
        return Ok((original, bodies, linked));
    }
    let mut types = Vec::new();
    let mut identities = BTreeMap::new();
    for old in original["types"].as_array().unwrap() {
        let new = crate::build_language_type_descriptor_0_3(&profile, old["type"].clone())?;
        identities.insert(
            old["type_sha256"].as_str().unwrap().to_owned(),
            new["type_sha256"].as_str().unwrap().to_owned(),
        );
        types.push(new);
    }
    types.sort_by(|a, b| a["type_sha256"].as_str().cmp(&b["type_sha256"].as_str()));
    let functions = ports(&original["functions"], &identities)?;
    let interface = crate::build_typed_module_interface_0_3(
        original["module"].as_str().unwrap(),
        &profile,
        &types,
        functions.as_array().unwrap(),
    )?;
    let mut converted = BTreeMap::new();
    for (name, old) in bodies {
        let mut value = old;
        value.as_object_mut().unwrap().remove("body_sha256");
        value["blocks"] = ports(&value["blocks"], &identities)?;
        value["interface"] = interface.clone();
        value["body_sha256"] = json!(canonical_hash(&value)?);
        crate::validate_structured_function_body_0_3(&value)?;
        converted.insert(name, value);
    }
    let mut module = linked;
    module.as_object_mut().unwrap().remove("linked_sha256");
    module["interface"] = interface.clone();
    module["bodies"] = json!(converted.values().collect::<Vec<_>>());
    module["linked_sha256"] = json!(canonical_hash(&module)?);
    crate::validate_structured_linked_module_0_3(&module)?;
    Ok((interface, converted, module))
}

pub(crate) fn format(source: &str) -> Result<String> {
    compile(source)?;
    let (body, profile) = split(source)?;
    let formatted = format_g_structured_0_3(&body).map_err(|e| format!("{e:?}"))?;
    let mut lines = formatted.lines().map(str::to_owned).collect::<Vec<_>>();
    lines[0] = "ailig 0.4".into();
    lines[2] = "profile ".to_owned() + &profile;
    let formatted = lines.join("\n") + "\n";
    if formatted.len() > 1048576 {
        crate::source_alias_0_4::compact(source).map_err(|e| format!("{e:?}"))
    } else {
        Ok(formatted)
    }
}

pub(crate) fn source_map(source: &str, name: &str) -> Result<Value> {
    let (interface, _, module) = compile(source)?;
    let (body, profile) = split(source)?;
    let mut value = crate::build_g_structured_source_map_0_3(&body, name)?;
    value.as_object_mut().unwrap().remove("source_map_sha256");
    value["schema"] = json!("ailig.g-profile-source-map/0.4");
    value["profile"] = json!(profile);
    value["source_sha256"] = json!(format!("{:x}", Sha256::digest(source.as_bytes())));
    value["module_sha256"] = interface["module_sha256"].clone();
    value["linked_sha256"] = module["linked_sha256"].clone();
    value["source_map_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
