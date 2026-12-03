//! Bounded physical data layouts, independently derived from typed descriptors.
use crate::{Result, canonical_hash};
use serde_json::{Value, json};

const MAX_SIZE: u64 = 1048576;

fn exact(value: &Value, names: &[&str]) -> Result<()> {
    let object = value.as_object().ok_or("layout requires an object")?;
    if object.len() != names.len() || names.iter().any(|name| !object.contains_key(*name)) {
        return Err("layout members differ".into());
    }
    Ok(())
}

pub(crate) fn target_contract(target: &Value) -> Result<()> {
    exact(target, &["pointer_bits", "endianness", "maximum_alignment"])?;
    if !matches!(target["pointer_bits"].as_u64(), Some(32 | 64))
        || !matches!(target["endianness"].as_str(), Some("little" | "big"))
        || !matches!(
            target["maximum_alignment"].as_u64(),
            Some(1 | 2 | 4 | 8 | 16)
        )
    {
        return Err("unsupported physical target".into());
    }
    Ok(())
}

fn bounded(size: u64) -> Result<u64> {
    if size > MAX_SIZE {
        return Err("layout size exceeds 1 MiB".into());
    }
    Ok(size)
}

fn aligned(size: u64, alignment: u64) -> Result<u64> {
    bounded(size.div_ceil(alignment) * alignment)
}

fn preflight(value: &Value, depth: usize, count: &mut usize) -> Result<()> {
    *count += 1;
    if depth > 64 || *count > 8192 {
        return Err("type structure exceeds physical layout policy".into());
    }
    if let Some(object) = value.as_object() {
        for child in object.values() {
            preflight(child, depth + 1, count)?;
        }
    } else if let Some(array) = value.as_array() {
        for child in array {
            preflight(child, depth + 1, count)?;
        }
    }
    Ok(())
}

struct Layout {
    word: u64,
    maximum: u64,
    packed: bool,
}
impl Layout {
    fn scalar(&self, kind: &str, size: u64, alignment: u64) -> Result<Value> {
        Ok(json!({"kind":kind, "size_bytes":bounded(size)?,
            "alignment":if self.packed {1} else {alignment.min(self.maximum)}}))
    }
    fn node(&self, node: &Value, depth: usize) -> Result<Value> {
        if depth > 32 {
            return Err("layout nesting exceeds 32".into());
        }
        let kind = node["kind"].as_str().ok_or("missing physical kind")?;
        match kind {
            "graph-ref" => self.scalar(kind, 4, 4),
            "graph" => {
                let child = self.node(&crate::recursive_graph_0_4::view_type(node)?, depth + 1)?;
                let alignment = child["alignment"].as_u64().unwrap().max(if self.packed {
                    1
                } else {
                    4.min(self.maximum)
                });
                let payload = aligned(4, alignment)?;
                let stride = aligned(
                    child["size_bytes"].as_u64().unwrap(),
                    child["alignment"].as_u64().unwrap(),
                )?;
                let capacity = node["capacity"].as_u64().ok_or("graph capacity required")?;
                let mut result = self.scalar(
                    kind,
                    aligned(bounded(payload + stride * capacity)?, alignment)?,
                    alignment,
                )?;
                result["length_bytes"] = json!(4);
                result["capacity"] = json!(capacity);
                result["payload_offset_bytes"] = json!(payload);
                result["stride_bytes"] = json!(stride);
                result["element"] = child;
                Ok(result)
            }
            "primitive" => {
                let name = node["name"].as_str().ok_or("missing primitive name")?;
                let size = match name {
                    "unit" => 0,
                    "bool" => 1,
                    "char" => 4,
                    "address" => self.word,
                    _ => {
                        name[1..]
                            .parse::<u64>()
                            .map_err(|_| "invalid primitive width")?
                            / 8
                    }
                };
                self.scalar(kind, size, size.max(1))
            }
            "reference" | "pointer" => self.scalar(kind, self.word, self.word),
            "slice" => self.scalar(kind, 2 * self.word, self.word),
            "bytes" | "string" => {
                let key = if kind == "bytes" {
                    "max_bytes"
                } else {
                    "max_utf8_bytes"
                };
                let capacity = node[key].as_u64().ok_or("invalid buffer capacity")?;
                let mut result = self.scalar(
                    kind,
                    self.word
                        .checked_add(capacity)
                        .ok_or("buffer size overflow")?,
                    self.word,
                )?;
                result["length_bytes"] = json!(self.word);
                result["capacity_bytes"] = json!(capacity);
                result["size_bytes"] = json!(aligned(
                    result["size_bytes"].as_u64().unwrap(),
                    result["alignment"].as_u64().unwrap()
                )?);
                Ok(result)
            }
            "array" => {
                let child = self.node(&node["element"], depth + 1)?;
                let alignment = child["alignment"].as_u64().unwrap();
                let stride = aligned(child["size_bytes"].as_u64().unwrap(), alignment)?;
                let length = node["length"].as_u64().ok_or("invalid array length")?;
                if length > MAX_SIZE {
                    return Err("array count exceeds physical layout policy".into());
                }
                let mut result = self.scalar(
                    kind,
                    stride.checked_mul(length).ok_or("array size overflow")?,
                    alignment,
                )?;
                result["stride_bytes"] = json!(stride);
                result["length"] = json!(length);
                result["element"] = child;
                Ok(result)
            }
            "record" | "tuple" => {
                let fields: Vec<Value> = if kind == "record" {
                    node["fields"]
                        .as_array()
                        .ok_or("invalid record fields")?
                        .clone()
                } else {
                    node["elements"]
                        .as_array()
                        .ok_or("invalid tuple elements")?
                        .iter()
                        .enumerate()
                        .map(|(i, t)| json!({"name":i.to_string(),"type":t}))
                        .collect()
                };
                if fields.len() > 64 {
                    return Err("too many physical fields".into());
                }
                let (mut offset, mut alignment) = (0, 1);
                let mut entries = Vec::new();
                for field in fields {
                    let child = self.node(&field["type"], depth + 1)?;
                    let a = child["alignment"].as_u64().unwrap();
                    offset = aligned(offset, a)?;
                    entries
                        .push(json!({"name":field["name"],"offset_bytes":offset,"layout":child}));
                    offset = bounded(offset + child["size_bytes"].as_u64().unwrap())?;
                    alignment = alignment.max(a);
                }
                let mut result = self.scalar(kind, aligned(offset, alignment)?, alignment)?;
                result["fields"] = json!(entries);
                Ok(result)
            }
            "variant" | "option" | "result" => {
                let cases = match kind {
                    "variant" => node["cases"].as_array().ok_or("invalid cases")?.clone(),
                    "option" => vec![
                        json!({"name":"none","type":{"kind":"primitive","name":"unit"}}),
                        json!({"name":"some","type":node["value"]}),
                    ],
                    _ => vec![
                        json!({"name":"error","type":node["error"]}),
                        json!({"name":"ok","type":node["ok"]}),
                    ],
                };
                if cases.is_empty() || cases.len() > 64 {
                    return Err("physical variant requires 1..64 cases".into());
                }
                let mut entries = Vec::new();
                let mut alignment = if self.packed { 1 } else { 4.min(self.maximum) };
                let mut maximum_size = 0;
                for case in cases {
                    let child = self.node(&case["type"], depth + 1)?;
                    alignment = alignment.max(child["alignment"].as_u64().unwrap());
                    maximum_size = maximum_size.max(child["size_bytes"].as_u64().unwrap());
                    entries.push(json!({"name":case["name"],"layout":child}));
                }
                let payload = aligned(4, alignment)?;
                let size = aligned(bounded(payload + maximum_size)?, alignment)?;
                let mut result = self.scalar(kind, size, alignment)?;
                result["tag_bytes"] = json!(4);
                result["payload_offset_bytes"] = json!(payload);
                result["cases"] = json!(entries);
                Ok(result)
            }
            _ => Err("type has no physical layout in this contract".into()),
        }
    }
}

fn value_slots(shape: &Value) -> Result<u64> {
    let cost = match shape["kind"].as_str().unwrap() {
        "graph" => 1 + shape["capacity"].as_u64().unwrap() * value_slots(&shape["element"])?,
        "array" => 1 + shape["length"].as_u64().unwrap() * value_slots(&shape["element"])?,
        "record" | "tuple" => {
            let mut count = 1;
            for field in shape["fields"].as_array().unwrap() {
                count += value_slots(&field["layout"])?;
            }
            count
        }
        "variant" | "option" | "result" => {
            let mut count = 0;
            for case in shape["cases"].as_array().unwrap() {
                count = count.max(value_slots(&case["layout"])?);
            }
            1 + count
        }
        _ => 1,
    };
    if cost > 131072 {
        return Err("expanded value slots exceed physical layout policy".into());
    }
    Ok(cost)
}

pub fn build(request: &Value) -> Result<Value> {
    exact(request, &["profile", "target", "type", "representation"])?;
    target_contract(&request["target"])?;
    let profile = request["profile"]
        .as_str()
        .ok_or("invalid layout profile")?;
    if !matches!(profile, "pure" | "hosted" | "systems" | "freestanding") {
        return Err("invalid layout profile".into());
    }
    let repr = request["representation"]
        .as_str()
        .ok_or("invalid representation")?;
    if !matches!(repr, "native" | "packed") {
        return Err("unsupported physical representation".into());
    }
    if repr == "packed" && !matches!(profile, "systems" | "freestanding") {
        return Err("packed layout requires a systems profile".into());
    }
    preflight(&request["type"], 0, &mut 0)?;
    let descriptor = crate::build_language_type_descriptor_0_3(profile, request["type"].clone())?;
    let builder = Layout {
        word: request["target"]["pointer_bits"].as_u64().unwrap() / 8,
        maximum: request["target"]["maximum_alignment"].as_u64().unwrap(),
        packed: repr == "packed",
    };
    let shape = builder.node(&request["type"], 0)?;
    let slots = value_slots(&shape)?;
    let mut result = json!({"schema":"ailig.physical-layout/0.4","profile":profile,
        "target":request["target"],"type":request["type"],"representation":repr,
        "type_sha256":descriptor["type_sha256"],"layout":shape,"value_slots":slots,
        "unsafe_required":repr=="packed","read_only":true});
    if serde_json::to_vec(&result)
        .map_err(|e| e.to_string())?
        .len()
        > MAX_SIZE as usize
    {
        return Err("layout artifact exceeds 1 MiB".into());
    }
    result["layout_sha256"] = json!(canonical_hash(&result)?);
    Ok(result)
}

pub fn validate(value: &Value) -> Result<()> {
    exact(
        value,
        &[
            "schema",
            "profile",
            "target",
            "type",
            "representation",
            "type_sha256",
            "layout",
            "value_slots",
            "unsafe_required",
            "read_only",
            "layout_sha256",
        ],
    )?;
    let request = json!({"profile":value["profile"],"target":value["target"],"type":value["type"],"representation":value["representation"]});
    if *value != build(&request)? {
        return Err("layout artifact differs from derived layout".into());
    }
    Ok(())
}
