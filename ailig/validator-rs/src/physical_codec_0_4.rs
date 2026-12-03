//! Canonical byte codecs with an explicit read-only provenance validation hook.
use crate::bounded_executor_0_3::encode_base64url;
use crate::typed_function_body_0_3::decode_base64url;
use crate::{Result, physical_layout_0_4};
use serde_json::{Value, json};
use std::collections::BTreeMap;

pub type HandleCheck<'a> = Option<&'a dyn Fn(&Value, &Value, Option<u64>) -> Result<()>>;

fn put_number(number: u64, width: usize, endian: &str) -> Vec<u8> {
    let bytes = if endian == "little" {
        number.to_le_bytes()
    } else {
        number.to_be_bytes()
    };
    if endian == "little" {
        bytes[..width].to_vec()
    } else {
        bytes[8 - width..].to_vec()
    }
}
fn number(bytes: &[u8], endian: &str) -> u64 {
    if endian == "little" {
        bytes.iter().rev().fold(0, |a, b| a * 256 + u64::from(*b))
    } else {
        bytes.iter().fold(0, |a, b| a * 256 + u64::from(*b))
    }
}
fn exact(value: &Value, keys: &[&str]) -> Result<()> {
    let object = value.as_object().ok_or("codec requires object")?;
    if object.len() != keys.len() || keys.iter().any(|key| !object.contains_key(*key)) {
        return Err("codec members differ".into());
    }
    Ok(())
}
fn branches(node: &Value) -> Vec<Value> {
    match node["kind"].as_str().unwrap() {
        "variant" => node["cases"].as_array().unwrap().clone(),
        "option" => vec![
            json!({"name":"none","type":{"kind":"primitive","name":"unit"}}),
            json!({"name":"some","type":node["value"]}),
        ],
        _ => vec![
            json!({"name":"error","type":node["error"]}),
            json!({"name":"ok","type":node["ok"]}),
        ],
    }
}

struct Writer<'a> {
    endian: &'a str,
    word: usize,
    data: Vec<u8>,
    relocations: Vec<Value>,
    checker: HandleCheck<'a>,
}
impl Writer<'_> {
    fn write(&mut self, node: &Value, shape: &Value, current: &Value, base: usize) -> Result<()> {
        let kind = node["kind"].as_str().unwrap();
        let size = shape["size_bytes"].as_u64().unwrap() as usize;
        match kind {
            "graph" | "graph-ref" => {
                crate::recursive_graph_0_4::validate_value(current, node)?;
                let n = if kind == "graph-ref" {
                    current["index"].as_u64().unwrap()
                } else {
                    current["nodes"].as_array().unwrap().len() as u64
                };
                self.data[base..base + 4].copy_from_slice(&put_number(n, 4, self.endian));
                if kind == "graph" {
                    let view = crate::recursive_graph_0_4::view_type(node)?;
                    for (i, item) in current["nodes"].as_array().unwrap().iter().enumerate() {
                        self.write(
                            &view,
                            &shape["element"],
                            item,
                            base + shape["payload_offset_bytes"].as_u64().unwrap() as usize
                                + i * shape["stride_bytes"].as_u64().unwrap() as usize,
                        )?;
                    }
                }
            }
            "primitive" => {
                let raw = match node["name"].as_str().unwrap() {
                    "unit" => {
                        if !current.is_null() {
                            return Err("unit value must be null".into());
                        }
                        Vec::new()
                    }
                    "address" => {
                        let n = current.as_u64().ok_or("invalid address")?;
                        if self.word == 4 && n > u64::from(u32::MAX) {
                            return Err("address exceeds target width".into());
                        }
                        put_number(n, self.word, self.endian)
                    }
                    _ => crate::memory_value_program_0_3::encode_value(
                        node,
                        self.endian,
                        current,
                        "$.value",
                    )?,
                };
                self.data[base..base + size].copy_from_slice(&raw);
            }
            "reference" | "pointer" | "slice" => {
                let checker = self
                    .checker
                    .ok_or("provenance-bearing codec requires an execution context")?;
                let (handle, extent) =
                    if kind == "slice" {
                        exact(current, &["pointer", "length"])?;
                        let length = current["length"].as_u64().ok_or("invalid slice length")?;
                        if length > 1048576 {
                            return Err("slice length exceeds policy".into());
                        }
                        self.data[base + self.word..base + 2 * self.word]
                            .copy_from_slice(&put_number(length, self.word, self.endian));
                        (&current["pointer"], Some(length))
                    } else {
                        (current, None)
                    };
                checker(node, handle, extent)?;
                let address = handle["address"].as_u64().ok_or("invalid handle address")?;
                if self.word == 4 && address > u64::from(u32::MAX) {
                    return Err("handle address exceeds target width".into());
                }
                self.data[base..base + self.word].copy_from_slice(&put_number(
                    address,
                    self.word,
                    self.endian,
                ));
                if self.relocations.len() >= 8192 {
                    return Err("too many provenance sidecars".into());
                }
                self.relocations
                    .push(json!({"offset_bytes":base,"handle":handle}));
            }
            "bytes" | "string" => {
                let raw = if kind == "string" {
                    current
                        .as_str()
                        .ok_or("string value required")?
                        .as_bytes()
                        .to_vec()
                } else {
                    exact(current, &["bytes"])?;
                    let text = current["bytes"].as_str().ok_or("invalid bytes value")?;
                    let bytes = decode_base64url(text)?;
                    if encode_base64url(&bytes) != text {
                        return Err("noncanonical base64url".into());
                    }
                    bytes
                };
                if raw.len() > shape["capacity_bytes"].as_u64().unwrap() as usize {
                    return Err("buffer exceeds capacity".into());
                }
                self.data[base..base + self.word].copy_from_slice(&put_number(
                    raw.len() as u64,
                    self.word,
                    self.endian,
                ));
                self.data[base + self.word..base + self.word + raw.len()].copy_from_slice(&raw);
            }
            "array" => {
                let values = current.as_array().ok_or("array value required")?;
                if values.len() != node["length"].as_u64().unwrap() as usize {
                    return Err("array value length differs".into());
                }
                let stride = shape["stride_bytes"].as_u64().unwrap() as usize;
                for (i, value) in values.iter().enumerate() {
                    self.write(
                        &node["element"],
                        &shape["element"],
                        value,
                        base + i * stride,
                    )?;
                }
            }
            "record" | "tuple" => {
                let fields = shape["fields"].as_array().unwrap();
                if kind == "record" {
                    let names: Vec<&str> =
                        fields.iter().map(|f| f["name"].as_str().unwrap()).collect();
                    exact(current, &names)?;
                } else if current.as_array().is_none_or(|a| a.len() != fields.len()) {
                    return Err("tuple length differs".into());
                }
                for (i, field) in fields.iter().enumerate() {
                    let (child, value) = if kind == "record" {
                        (
                            &node["fields"][i]["type"],
                            &current[field["name"].as_str().unwrap()],
                        )
                    } else {
                        (&node["elements"][i], &current[i])
                    };
                    self.write(
                        child,
                        &field["layout"],
                        value,
                        base + field["offset_bytes"].as_u64().unwrap() as usize,
                    )?;
                }
            }
            "variant" | "option" | "result" => {
                let case = current["case"].as_str().ok_or("tagged value required")?;
                let cases = branches(node);
                let index = cases
                    .iter()
                    .position(|c| c["name"] == case)
                    .ok_or("unknown discriminant")?;
                let none = kind == "option" && case == "none";
                exact(current, if none { &["case"] } else { &["case", "value"] })?;
                self.data[base..base + 4].copy_from_slice(&put_number(
                    index as u64,
                    4,
                    self.endian,
                ));
                self.write(
                    &cases[index]["type"],
                    &shape["cases"][index]["layout"],
                    if none {
                        &Value::Null
                    } else {
                        &current["value"]
                    },
                    base + shape["payload_offset_bytes"].as_u64().unwrap() as usize,
                )?;
            }
            _ => return Err("unsupported codec type".into()),
        }
        Ok(())
    }
}

pub fn encode(layout: &Value, value: &Value, checker: HandleCheck<'_>) -> Result<Value> {
    physical_layout_0_4::validate(layout)?;
    let mut writer = Writer {
        endian: layout["target"]["endianness"].as_str().unwrap(),
        word: layout["target"]["pointer_bits"].as_u64().unwrap() as usize / 8,
        data: vec![0; layout["layout"]["size_bytes"].as_u64().unwrap() as usize],
        relocations: Vec::new(),
        checker,
    };
    writer.write(&layout["type"], &layout["layout"], value, 0)?;
    let text: String = writer.data.iter().map(|b| format!("{b:02x}")).collect();
    Ok(json!({"bytes_hex":text,"relocations":writer.relocations}))
}

struct Reader<'a> {
    endian: &'a str,
    word: usize,
    data: Vec<u8>,
    sidecars: BTreeMap<usize, Value>,
    checker: HandleCheck<'a>,
}
impl Reader<'_> {
    fn read(&self, node: &Value, shape: &Value, base: usize) -> Result<Value> {
        let kind = node["kind"].as_str().unwrap();
        let raw = &self.data[base..base + shape["size_bytes"].as_u64().unwrap() as usize];
        match kind {
            "graph" | "graph-ref" => {
                let n = number(&raw[..4], self.endian);
                let value = if kind == "graph-ref" {
                    json!({"index":n})
                } else {
                    if n > shape["capacity"].as_u64().unwrap() {
                        return Err("stored graph length exceeds capacity".into());
                    }
                    let view = crate::recursive_graph_0_4::view_type(node)?;
                    let mut nodes = Vec::new();
                    for i in 0..n {
                        nodes.push(self.read(
                            &view,
                            &shape["element"],
                            base + shape["payload_offset_bytes"].as_u64().unwrap() as usize
                                + i as usize * shape["stride_bytes"].as_u64().unwrap() as usize,
                        )?);
                    }
                    json!({"nodes":nodes})
                };
                crate::recursive_graph_0_4::validate_value(&value, node)?;
                Ok(value)
            }
            "primitive" => match node["name"].as_str().unwrap() {
                "unit" => Ok(Value::Null),
                "address" => Ok(json!(number(raw, self.endian))),
                _ => {
                    crate::memory_value_program_0_3::decode_value(node, self.endian, raw, "$.bytes")
                }
            },
            "reference" | "pointer" | "slice" => {
                let checker = self.checker.ok_or("missing execution context")?;
                let handle = self
                    .sidecars
                    .get(&base)
                    .ok_or("missing provenance sidecar")?;
                let extent = if kind == "slice" {
                    Some(number(&raw[self.word..2 * self.word], self.endian))
                } else {
                    None
                };
                checker(node, handle, extent)?;
                if handle["address"].as_u64() != Some(number(&raw[..self.word], self.endian)) {
                    return Err("pointer bits differ from provenance".into());
                }
                Ok(if let Some(length) = extent {
                    json!({"pointer":handle,"length":length})
                } else {
                    handle.clone()
                })
            }
            "bytes" | "string" => {
                let length = number(&raw[..self.word], self.endian);
                if length > shape["capacity_bytes"].as_u64().unwrap() {
                    return Err("stored buffer length exceeds capacity".into());
                }
                let value = &raw[self.word..self.word + length as usize];
                if kind == "bytes" {
                    Ok(json!({"bytes":encode_base64url(value)}))
                } else {
                    Ok(json!(
                        std::str::from_utf8(value).map_err(|_| "invalid UTF-8")?
                    ))
                }
            }
            "array" => {
                let stride = shape["stride_bytes"].as_u64().unwrap() as usize;
                (0..node["length"].as_u64().unwrap() as usize)
                    .map(|i| self.read(&node["element"], &shape["element"], base + i * stride))
                    .collect::<Result<Vec<_>>>()
                    .map(Value::Array)
            }
            "record" | "tuple" => {
                let mut values = Vec::new();
                let mut record = serde_json::Map::new();
                for (i, field) in shape["fields"].as_array().unwrap().iter().enumerate() {
                    let child = if kind == "record" {
                        &node["fields"][i]["type"]
                    } else {
                        &node["elements"][i]
                    };
                    let value = self.read(
                        child,
                        &field["layout"],
                        base + field["offset_bytes"].as_u64().unwrap() as usize,
                    )?;
                    if kind == "record" {
                        record.insert(field["name"].as_str().unwrap().to_owned(), value);
                    } else {
                        values.push(value);
                    }
                }
                Ok(if kind == "record" {
                    Value::Object(record)
                } else {
                    Value::Array(values)
                })
            }
            "variant" | "option" | "result" => {
                let tag = number(&raw[..4], self.endian) as usize;
                let cases = branches(node);
                let case = cases.get(tag).ok_or("stored tag is invalid")?;
                let value = self.read(
                    &case["type"],
                    &shape["cases"][tag]["layout"],
                    base + shape["payload_offset_bytes"].as_u64().unwrap() as usize,
                )?;
                Ok(if kind == "option" && case["name"] == "none" {
                    json!({"case":"none"})
                } else {
                    json!({"case":case["name"],"value":value})
                })
            }
            _ => Err("unsupported codec type".into()),
        }
    }
}

pub fn decode(layout: &Value, payload: &Value, checker: HandleCheck<'_>) -> Result<Value> {
    physical_layout_0_4::validate(layout)?;
    exact(payload, &["bytes_hex", "relocations"])?;
    let text = payload["bytes_hex"].as_str().ok_or("invalid hex payload")?;
    let size = layout["layout"]["size_bytes"].as_u64().unwrap() as usize;
    if text.len() != size * 2
        || !text
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("encoded hex differs from canonical storage".into());
    }
    let data = (0..text.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&text[i..i + 2], 16).map_err(|_| "invalid hex".to_owned()))
        .collect::<Result<Vec<_>>>()?;
    let entries = payload["relocations"]
        .as_array()
        .ok_or("invalid provenance sidecars")?;
    if entries.len() > 8192 {
        return Err("too many provenance sidecars".into());
    }
    let mut sidecars = BTreeMap::new();
    let mut previous = None;
    for entry in entries {
        exact(entry, &["offset_bytes", "handle"])?;
        let offset = entry["offset_bytes"]
            .as_u64()
            .ok_or("invalid sidecar offset")?;
        if offset >= size as u64 || previous.is_some_and(|p| p >= offset) {
            return Err("sidecars must have unique sorted in-bounds offsets".into());
        }
        previous = Some(offset);
        sidecars.insert(offset as usize, entry["handle"].clone());
    }
    let reader = Reader {
        endian: layout["target"]["endianness"].as_str().unwrap(),
        word: layout["target"]["pointer_bits"].as_u64().unwrap() as usize / 8,
        data,
        sidecars,
        checker,
    };
    let value = reader.read(&layout["type"], &layout["layout"], 0)?;
    if encode(layout, &value, checker)? != *payload {
        return Err("noncanonical padding, inactive payload or provenance sidecar".into());
    }
    Ok(value)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn reference_layout(slice: bool) -> Value {
        let node = if slice {
            json!({"kind":"slice","element":{"kind":"primitive","name":"u64"}})
        } else {
            json!({"kind":"reference","region":"arena","access":"shared","target":{"kind":"primitive","name":"u64"}})
        };
        physical_layout_0_4::build(&json!({"profile":"systems","target":{"pointer_bits":64,"endianness":"little","maximum_alignment":16},"type":node,"representation":"native"})).unwrap()
    }
    #[test]
    fn reference_sidecar_is_required_even_when_bits_match() {
        let layout = reference_layout(false);
        let handle = json!({"allocation":"a","generation":1,"address":4096,"offset_bytes":0,"lower_bytes":0,"upper_bytes":8,"loan":"l","address_space":"ram"});
        let check = |_: &Value, value: &Value, extent: Option<u64>| -> Result<()> {
            if *value != handle || extent.is_some() {
                return Err("untrusted handle".into());
            }
            Ok(())
        };
        assert!(encode(&layout, &handle, None).is_err());
        let payload = encode(&layout, &handle, Some(&check)).unwrap();
        assert_eq!(payload["bytes_hex"], "0010000000000000");
        assert_eq!(decode(&layout, &payload, Some(&check)).unwrap(), handle);
        assert!(decode(&layout, &payload, None).is_err());
        let mut missing = payload.clone();
        missing["relocations"] = json!([]);
        assert!(decode(&layout, &missing, Some(&check)).is_err());
        let mut corrupt = payload.clone();
        corrupt["bytes_hex"] = json!("0810000000000000");
        assert!(decode(&layout, &corrupt, Some(&check)).is_err());
    }
    #[test]
    fn slice_extent_is_passed_to_the_context_and_cannot_be_forged() {
        let layout = reference_layout(true);
        let handle = json!({"address":4096});
        let check = |_: &Value, value: &Value, extent: Option<u64>| -> Result<()> {
            if *value != handle || extent != Some(2) {
                return Err("invalid slice extent".into());
            }
            Ok(())
        };
        let value = json!({"pointer":handle,"length":2});
        let payload = encode(&layout, &value, Some(&check)).unwrap();
        assert_eq!(decode(&layout, &payload, Some(&check)).unwrap(), value);
        let mut bad = payload.clone();
        bad["bytes_hex"] = json!("00100000000000000300000000000000");
        assert!(decode(&layout, &bad, Some(&check)).is_err());
    }
}
