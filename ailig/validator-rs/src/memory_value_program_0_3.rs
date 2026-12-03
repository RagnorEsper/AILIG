//! Deterministic values over typed memory layouts.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash};

fn object<'a>(value: &'a Value, path: &str) -> Result<&'a Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| format!("{path}: must be an object"))
}

fn array<'a>(value: &'a Value, path: &str) -> Result<&'a Vec<Value>> {
    value
        .as_array()
        .ok_or_else(|| format!("{path}: must be an array"))
}

fn text<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    value
        .as_str()
        .ok_or_else(|| format!("{path}: must be a string"))
}

fn exact(item: &Map<String, Value>, expected: &[&str], path: &str) -> Result<()> {
    let actual = item.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let expected = expected.iter().copied().collect::<BTreeSet<_>>();
    if actual != expected {
        return Err(format!("{path}: members differ"));
    }
    Ok(())
}

fn decode_hex(value: &str, path: &str) -> Result<Vec<u8>> {
    if !value.len().is_multiple_of(2) {
        return Err(format!("{path}: invalid hex"));
    }
    (0..value.len())
        .step_by(2)
        .map(|index| {
            u8::from_str_radix(&value[index..index + 2], 16)
                .map_err(|_| format!("{path}: invalid hex"))
        })
        .collect()
}

fn encode_hex(value: &[u8]) -> String {
    value.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn node_layout(node: &Value, path: &str) -> Result<(usize, usize)> {
    if node["kind"] == "primitive" {
        return match node["name"].as_str() {
            Some("bool") => Ok((1, 1)),
            Some("char" | "f32") => Ok((4, 4)),
            Some("f64") => Ok((8, 8)),
            Some(name) if crate::typed_function_body_0_3::integer_width_bytes(name).is_some() => {
                let size =
                    crate::typed_function_body_0_3::integer_width_bytes(name).unwrap() as usize;
                Ok((size, size))
            }
            _ => Err(format!("{path}: unsupported primitive value type")),
        };
    }
    if node["kind"] == "array" {
        let (element_size, element_alignment) =
            node_layout(&node["element"], &format!("{path}.element"))?;
        let length = node["length"]
            .as_u64()
            .ok_or_else(|| format!("{path}.length: invalid array length"))?;
        let size = element_size
            .checked_mul(length as usize)
            .ok_or_else(|| format!("{path}: array layout exceeds host limits"))?;
        return Ok((size, element_alignment));
    }
    if node["kind"] != "record" {
        return Err(format!(
            "{path}: value execution supports primitives, arrays and semantic records"
        ));
    }
    let mut offset: usize = 0;
    let mut alignment: usize = 1;
    for field in array(&node["fields"], path)? {
        let (size, field_alignment) = node_layout(&field["type"], path)?;
        offset = offset.div_ceil(field_alignment) * field_alignment;
        offset += size;
        alignment = alignment.max(field_alignment);
    }
    Ok((offset.div_ceil(alignment) * alignment, alignment))
}

fn value_type<'a>(
    plan: &'a Value,
    identity: &str,
    path: &str,
) -> Result<(&'a Value, usize, &'a str)> {
    let descriptor = array(&plan["interface"]["types"], "$.interface.types")?
        .iter()
        .find(|item| item["type_sha256"] == identity)
        .ok_or_else(|| format!("{path}: type is absent"))?;
    let node = &descriptor["type"];
    let (size, alignment) = node_layout(node, path)?;
    let layout = array(
        &plan["program"]["memory"]["layouts"],
        "$.program.memory.layouts",
    )?
    .iter()
    .find(|item| item["type_sha256"] == identity)
    .ok_or_else(|| format!("{path}: layout is absent"))?;
    if layout["size_bytes"].as_u64() != Some(size as u64)
        || layout["alignment"].as_u64() != Some(alignment as u64)
        || layout["representation"] != "semantic"
    {
        return Err(format!("{path}: semantic layout differs from value type"));
    }
    Ok((node, size, text(&layout["endianness"], path)?))
}

pub(crate) fn encode_value(
    node: &Value,
    endianness: &str,
    value: &Value,
    path: &str,
) -> Result<Vec<u8>> {
    if node["kind"] == "array" {
        let items = array(value, path)?;
        let length = node["length"].as_u64().unwrap() as usize;
        if items.len() != length {
            return Err(format!("{path}: array value length differs"));
        }
        let element = &node["element"];
        let (element_size, _) = node_layout(element, &format!("{path}.element"))?;
        let mut encoded = vec![0; element_size * length];
        for (index, item) in items.iter().enumerate() {
            let bytes = encode_value(element, endianness, item, &format!("{path}[{index}]"))?;
            let offset = index * element_size;
            encoded[offset..offset + element_size].copy_from_slice(&bytes);
        }
        return Ok(encoded);
    }
    if node["kind"] == "record" {
        let fields = array(&node["fields"], path)?;
        let members = object(value, path)?;
        let expected = fields
            .iter()
            .map(|field| field["name"].as_str().unwrap())
            .collect::<BTreeSet<_>>();
        if members.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected {
            return Err(format!("{path}: record value members differ"));
        }
        let (size, _) = node_layout(node, path)?;
        let mut encoded = vec![0; size];
        let mut offset: usize = 0;
        for field in fields {
            let (field_size, alignment) = node_layout(&field["type"], path)?;
            offset = offset.div_ceil(alignment) * alignment;
            let field_name = field["name"].as_str().unwrap();
            let bytes = encode_value(
                &field["type"],
                endianness,
                &members[field_name],
                &format!("{path}.{field_name}"),
            )?;
            encoded[offset..offset + field_size].copy_from_slice(&bytes);
            offset += field_size;
        }
        return Ok(encoded);
    }
    crate::typed_function_body_0_3::bounded_literal(value, node, path)?;
    let name = node["name"].as_str().ok_or("missing primitive name")?;
    if name == "bool" {
        return Ok(vec![u8::from(value.as_bool().unwrap())]);
    }
    let (size, _) = node_layout(node, path)?;
    let number = if name == "char" {
        num_bigint::BigInt::from(crate::validate_char_value_0_3(value, path)? as u32)
    } else if matches!(name, "f32" | "f64") {
        num_bigint::BigInt::parse_bytes(value["bits"].as_str().unwrap().as_bytes(), 16)
            .ok_or("invalid floating bits")?
    } else {
        value
            .as_number()
            .ok_or("expected integer")?
            .to_string()
            .parse::<num_bigint::BigInt>()
            .map_err(|_| "invalid integer")?
    };
    let signed = name.starts_with('i');
    let fill = if signed && number.sign() == num_bigint::Sign::Minus {
        255
    } else {
        0
    };
    let mut bytes = if signed {
        number.to_signed_bytes_le()
    } else {
        number.to_bytes_le().1
    };
    bytes.resize(size, fill);
    if endianness == "big" {
        bytes.reverse();
    }
    Ok(bytes)
}

pub(crate) fn decode_value(
    node: &Value,
    endianness: &str,
    value: &[u8],
    path: &str,
) -> Result<Value> {
    if node["kind"] == "array" {
        let element = &node["element"];
        let length = node["length"].as_u64().unwrap() as usize;
        let (element_size, _) = node_layout(element, &format!("{path}.element"))?;
        let mut result = Vec::with_capacity(length);
        for index in 0..length {
            let offset = index * element_size;
            result.push(decode_value(
                element,
                endianness,
                &value[offset..offset + element_size],
                &format!("{path}[{index}]"),
            )?);
        }
        return Ok(Value::Array(result));
    }
    if node["kind"] == "record" {
        let mut result = Map::new();
        let mut occupied = BTreeSet::new();
        let mut offset: usize = 0;
        for field in array(&node["fields"], path)? {
            let (field_size, alignment) = node_layout(&field["type"], path)?;
            offset = offset.div_ceil(alignment) * alignment;
            let field_name = field["name"].as_str().unwrap();
            for index in offset..offset + field_size {
                occupied.insert(index);
            }
            result.insert(
                field_name.to_owned(),
                decode_value(
                    &field["type"],
                    endianness,
                    &value[offset..offset + field_size],
                    &format!("{path}.{field_name}"),
                )?,
            );
            offset += field_size;
        }
        if value
            .iter()
            .enumerate()
            .any(|(index, byte)| !occupied.contains(&index) && *byte != 0)
        {
            return Err(format!("{path}: record padding must be zero"));
        }
        return Ok(Value::Object(result));
    }
    let name = node["name"].as_str().ok_or("missing primitive name")?;
    if name == "bool" {
        return match value {
            [0] => Ok(json!(false)),
            [1] => Ok(json!(true)),
            _ => Err(format!("{path}: stored bool has invalid representation")),
        };
    }
    let mut bytes = value.to_vec();
    if endianness == "big" {
        bytes.reverse();
    }
    if matches!(name, "f32" | "f64") {
        let bits = bytes
            .iter()
            .rev()
            .map(|b| format!("{b:02x}"))
            .collect::<String>();
        let result = json!({"bits":bits});
        crate::float_bounded_0_4::validate_value(&result, node)?;
        return Ok(result);
    }
    if name == "char" {
        let raw = u32::from_le_bytes(bytes.try_into().map_err(|_| "invalid char width")?);
        return char::from_u32(raw)
            .map(|c| json!(c.to_string()))
            .ok_or_else(|| format!("{path}: stored char is not a Unicode scalar"));
    }
    let number = if name.starts_with('i') {
        num_bigint::BigInt::from_signed_bytes_le(&bytes)
    } else {
        num_bigint::BigInt::from_bytes_le(num_bigint::Sign::Plus, &bytes)
    };
    serde_json::from_str(&number.to_string()).map_err(|e| e.to_string())
}

pub fn validate_memory_value_program_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "access_plan",
            "initial_regions",
            "writes",
            "read_only",
            "value_program_sha256",
        ],
        "$",
    )?;
    if root["schema"] != "ailig.memory-value-program/0.3" || root["read_only"] != true {
        return Err("$.schema: unsupported memory value program".into());
    }
    crate::memory_access_plan_0_3::validate_memory_access_plan_0_3(&root["access_plan"])?;
    let plan = &root["access_plan"];
    let capacities = array(&plan["allocations"], "$.access_plan.allocations")?
        .iter()
        .map(|item| {
            (
                item["region"].as_str().unwrap(),
                item["capacity_bytes"].as_u64().unwrap(),
            )
        })
        .collect::<BTreeMap<_, _>>();
    let mut regions = Vec::new();
    for (index, initial) in array(&root["initial_regions"], "$.initial_regions")?
        .iter()
        .enumerate()
    {
        let path = format!("$.initial_regions[{index}]");
        let initial = object(initial, &path)?;
        exact(initial, &["region", "bytes_hex"], &path)?;
        let region = text(&initial["region"], &format!("{path}.region"))?;
        let capacity = capacities
            .get(region)
            .ok_or_else(|| format!("{path}.region: unknown allocation"))?;
        let bytes = decode_hex(
            text(&initial["bytes_hex"], &format!("{path}.bytes_hex"))?,
            &path,
        )?;
        if bytes.len() as u64 != *capacity {
            return Err(format!(
                "{path}.bytes_hex: initial bytes differ from capacity"
            ));
        }
        regions.push(region);
    }
    if regions != capacities.keys().copied().collect::<Vec<_>>() {
        return Err(
            "$.initial_regions: initial regions must cover allocations in canonical order".into(),
        );
    }
    let accesses = array(&plan["accesses"], "$.access_plan.accesses")?
        .iter()
        .map(|item| (item["operation_id"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    let expected = array(
        &plan["program"]["operations"],
        "$.access_plan.program.operations",
    )?
    .iter()
    .filter(|operation| operation["op"] == "memory.write")
    .map(|operation| operation["id"].as_str().unwrap())
    .collect::<Vec<_>>();
    let mut identities = Vec::new();
    for (index, write) in array(&root["writes"], "$.writes")?.iter().enumerate() {
        let path = format!("$.writes[{index}]");
        let write = object(write, &path)?;
        exact(write, &["operation_id", "value"], &path)?;
        let identity = text(&write["operation_id"], &format!("{path}.operation_id"))?;
        let access = accesses
            .get(identity)
            .ok_or_else(|| format!("{path}.operation_id: unknown write access"))?;
        if access["kind"] != "write" {
            return Err(format!("{path}.operation_id: access is not a write"));
        }
        let (node, _, endianness) =
            value_type(plan, access["type_sha256"].as_str().unwrap(), &path)?;
        encode_value(node, endianness, &write["value"], &format!("{path}.value"))?;
        identities.push(identity);
    }
    if identities != expected {
        return Err("$.writes: writes must cover temporal writes in program order".into());
    }
    let mut unsigned = value.clone();
    unsigned
        .as_object_mut()
        .unwrap()
        .remove("value_program_sha256");
    if root["value_program_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.value_program_sha256: memory value program identity mismatch".into());
    }
    Ok(())
}

pub fn execute_memory_value_program_0_3(value: &Value) -> Result<Value> {
    validate_memory_value_program_0_3(value)?;
    let plan = &value["access_plan"];
    let templates = array(&value["initial_regions"], "$.initial_regions")?
        .iter()
        .map(|item| {
            Ok((
                item["region"].as_str().unwrap(),
                decode_hex(item["bytes_hex"].as_str().unwrap(), "$.bytes_hex")?,
            ))
        })
        .collect::<Result<BTreeMap<_, _>>>()?;
    let mut storage = BTreeMap::<&str, Vec<u8>>::new();
    let mut retired = BTreeMap::<&str, Vec<u8>>::new();
    let loans = array(&plan["program"]["memory"]["loans"], "$.loans")?
        .iter()
        .map(|item| {
            (
                item["name"].as_str().unwrap(),
                item["region"].as_str().unwrap(),
            )
        })
        .collect::<BTreeMap<_, _>>();
    let accesses = array(&plan["accesses"], "$.accesses")?
        .iter()
        .map(|item| (item["operation_id"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    let writes = array(&value["writes"], "$.writes")?
        .iter()
        .map(|item| (item["operation_id"].as_str().unwrap(), &item["value"]))
        .collect::<BTreeMap<_, _>>();
    let allocations = array(&plan["allocations"], "$.allocations")?
        .iter()
        .map(|item| (item["region"].as_str().unwrap(), item))
        .collect::<BTreeMap<_, _>>();
    let mut capability_events = Vec::new();
    let mut live_usage = BTreeMap::<&str, (u64, u64)>::new();
    let mut reads = Vec::new();
    for operation in array(&plan["program"]["operations"], "$.operations")? {
        if matches!(
            operation["op"].as_str(),
            Some("memory.create" | "memory.release-region")
        ) {
            let region = operation["region"].as_str().unwrap();
            let allocation = allocations[region];
            let capability = &allocation["capability"];
            let capability_id = capability["id"].as_str().unwrap();
            let usage = live_usage.entry(capability_id).or_default();
            if operation["op"] == "memory.create" {
                if storage.contains_key(region) {
                    return Err("$.operations: allocator region is already live".into());
                }
                storage.insert(region, templates[region].clone());
                retired.remove(region);
                usage.0 += 1;
                usage.1 += allocation["capacity_bytes"].as_u64().unwrap();
            } else {
                let bytes = storage
                    .remove(region)
                    .ok_or("$.operations: allocator region is not live")?;
                retired.insert(region, bytes);
                usage.0 -= 1;
                usage.1 -= allocation["capacity_bytes"].as_u64().unwrap();
            }
            capability_events.push(json!({
                "operation_id": operation["id"],
                "capability_id": capability_id,
                "allocator": capability["allocator"],
                "region": region,
                "action": if operation["op"] == "memory.create" {
                    "acquired"
                } else {
                    "revoked"
                },
                "capacity_bytes": allocation["capacity_bytes"],
                "live_allocations": usage.0,
                "live_bytes": usage.1,
            }));
        }
        if !matches!(
            operation["op"].as_str(),
            Some("memory.read" | "memory.write")
        ) {
            continue;
        }
        let identity = operation["id"].as_str().unwrap();
        let access = accesses[identity];
        let (node, size, endianness) =
            value_type(plan, access["type_sha256"].as_str().unwrap(), "$.access")?;
        let region = loans[access["loan"].as_str().unwrap()];
        if !storage.contains_key(region) {
            return Err("$.operations: physical access targets inactive region".into());
        }
        let offset = access["offset_bytes"].as_u64().unwrap() as usize;
        if access["kind"] == "write" {
            let encoded = encode_value(node, endianness, writes[identity], "$.writes")?;
            storage.get_mut(region).unwrap()[offset..offset + size].copy_from_slice(&encoded);
        } else {
            reads.push(json!({
                "operation_id": identity,
                "type_sha256": access["type_sha256"],
                "value": decode_value(node, endianness, &storage[region][offset..offset + size], "$.reads")?,
            }));
        }
    }
    retired.extend(storage);
    let unsigned = json!({
        "schema": "ailig.memory-value-execution-receipt/0.3",
        "value_program_sha256": value["value_program_sha256"],
        "capability_events": capability_events,
        "reads": reads,
        "final_regions": retired.iter().map(|(region, bytes)| {
            json!({"region": region, "bytes_hex": encode_hex(bytes)})
        }).collect::<Vec<_>>(),
        "read_only": true,
    });
    let mut receipt = unsigned.clone();
    receipt["execution_sha256"] = json!(canonical_hash(&unsigned)?);
    Ok(receipt)
}

#[cfg(test)]
mod primitive_codec_tests {
    use super::*;
    use num_bigint::BigInt;

    #[test]
    fn all_integer_widths_round_trip_and_reject_overflow() {
        for width in [8u32, 16, 32, 64, 128] {
            for sign in ['i', 'u'] {
                let node = json!({"kind":"primitive","name":format!("{sign}{width}")});
                let minimum = if sign == 'i' {
                    -(BigInt::from(1) << (width - 1) as usize)
                } else {
                    BigInt::from(0)
                };
                let maximum = (BigInt::from(1) << (width - u32::from(sign == 'i')) as usize) - 1;
                for bound in [&minimum, &maximum] {
                    let value: Value = serde_json::from_str(&bound.to_string()).unwrap();
                    for endian in ["little", "big"] {
                        let bytes = encode_value(&node, endian, &value, "$").unwrap();
                        assert_eq!(bytes.len(), width as usize / 8);
                        assert_eq!(decode_value(&node, endian, &bytes, "$").unwrap(), value);
                    }
                }
                let overflow: Value =
                    serde_json::from_str(&(maximum + BigInt::from(1)).to_string()).unwrap();
                assert!(encode_value(&node, "little", &overflow, "$").is_err());
                assert!(encode_value(&node, "little", &json!(true), "$").is_err());
            }
        }
    }

    #[test]
    fn float_bits_and_char_scalars_are_strict() {
        let node = json!({"kind":"primitive","name":"f32"});
        assert_eq!(
            encode_value(&node, "big", &json!({"bits":"80000000"}), "$").unwrap(),
            [128, 0, 0, 0]
        );
        assert_eq!(
            encode_value(&node, "little", &json!({"bits":"80000000"}), "$").unwrap(),
            [0, 0, 0, 128]
        );
        assert!(decode_value(&node, "big", &[127, 160, 0, 1], "$").is_err());
        let node = json!({"kind":"primitive","name":"char"});
        let value = json!("🦀");
        assert_eq!(
            decode_value(
                &node,
                "big",
                &encode_value(&node, "big", &value, "$").unwrap(),
                "$"
            )
            .unwrap(),
            value
        );
        assert!(decode_value(&node, "big", &[0, 0, 216, 0], "$").is_err());
    }
}
