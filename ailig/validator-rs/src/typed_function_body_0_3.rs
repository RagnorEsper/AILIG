//! Canonical SSA bodies for bounded AILIG CIR 0.3 values.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash};

const INTEGER_TYPES: &[&str] = &[
    "u8", "u16", "u32", "u64", "u128", "i8", "i16", "i32", "i64", "i128",
];

fn exact_u128(value: &Value) -> Option<u128> {
    value.as_number()?.to_string().parse::<u128>().ok()
}

fn exact_i128(value: &Value) -> Option<i128> {
    value.as_number()?.to_string().parse::<i128>().ok()
}

pub(crate) fn integer_constant_opcode(opcode: &str) -> bool {
    opcode
        .strip_prefix("const.")
        .is_some_and(|name| INTEGER_TYPES.contains(&name))
}

pub(crate) fn integer_arithmetic_opcode(opcode: &str) -> bool {
    let Some((name, operation)) = opcode.split_once('.') else {
        return false;
    };
    INTEGER_TYPES.contains(&name)
        && matches!(
            operation,
            "add.checked" | "sub.checked" | "mul.checked" | "div.checked"
        )
}

pub(crate) fn char_comparison_opcode(opcode: &str) -> bool {
    matches!(
        opcode,
        "char.eq" | "char.lt" | "char.le" | "char.gt" | "char.ge"
    )
}

pub(crate) fn integer_comparison_opcode(opcode: &str) -> bool {
    let Some((name, operation)) = opcode.split_once('.') else {
        return false;
    };
    INTEGER_TYPES.contains(&name) && matches!(operation, "eq" | "lt" | "le" | "gt" | "ge")
}

pub(crate) fn integer_width_bytes(name: &str) -> Option<u64> {
    integer_bounds(name).map(|(_, bits)| u64::from(bits / 8))
}

fn integer_bounds(name: &str) -> Option<(bool, u32)> {
    let signed = name.starts_with('i');
    if !signed && !name.starts_with('u') {
        return None;
    }
    let bits = name[1..].parse::<u32>().ok()?;
    INTEGER_TYPES.contains(&name).then_some((signed, bits))
}

fn unsigned_max(bits: u32) -> u128 {
    if bits == 128 {
        u128::MAX
    } else {
        (1_u128 << bits) - 1
    }
}

fn signed_bounds(bits: u32) -> (i128, i128) {
    if bits == 128 {
        (i128::MIN, i128::MAX)
    } else {
        let magnitude = 1_i128 << (bits - 1);
        (-magnitude, magnitude - 1)
    }
}

fn number_value(text: String) -> Result<Value> {
    serde_json::from_str(&text).map_err(|error| format!("integer serialization failed: {error}"))
}

pub(crate) fn execute_integer_binary(opcode: &str, left: &Value, right: &Value) -> Result<Value> {
    let (name, operation) = opcode
        .split_once('.')
        .ok_or_else(|| format!("invalid integer opcode {opcode}"))?;
    let (signed, bits) =
        integer_bounds(name).ok_or_else(|| format!("invalid integer type {name}"))?;
    if integer_comparison_opcode(opcode) {
        if signed {
            let left = exact_i128(left).ok_or_else(|| format!("{name} required"))?;
            let right = exact_i128(right).ok_or_else(|| format!("{name} required"))?;
            return Ok(Value::Bool(match operation {
                "eq" => left == right,
                "lt" => left < right,
                "le" => left <= right,
                "gt" => left > right,
                "ge" => left >= right,
                _ => unreachable!(),
            }));
        }
        let left = exact_u128(left).ok_or_else(|| format!("{name} required"))?;
        let right = exact_u128(right).ok_or_else(|| format!("{name} required"))?;
        return Ok(Value::Bool(match operation {
            "eq" => left == right,
            "lt" => left < right,
            "le" => left <= right,
            "gt" => left > right,
            "ge" => left >= right,
            _ => unreachable!(),
        }));
    }
    if !integer_arithmetic_opcode(opcode) {
        return Err(format!("invalid integer opcode {opcode}"));
    }
    if signed {
        let left = exact_i128(left).ok_or_else(|| format!("{name} required"))?;
        let right = exact_i128(right).ok_or_else(|| format!("{name} required"))?;
        let result = match operation {
            "add.checked" => left.checked_add(right),
            "sub.checked" => left.checked_sub(right),
            "mul.checked" => left.checked_mul(right),
            "div.checked" if right == 0 => return Err(format!("{name} division by zero")),
            "div.checked" => left.checked_div(right),
            _ => unreachable!(),
        }
        .ok_or_else(|| format!("{name} arithmetic overflow"))?;
        let (minimum, maximum) = signed_bounds(bits);
        if result < minimum || result > maximum {
            return Err(format!("{name} arithmetic overflow"));
        }
        return number_value(result.to_string());
    }
    let left = exact_u128(left).ok_or_else(|| format!("{name} required"))?;
    let right = exact_u128(right).ok_or_else(|| format!("{name} required"))?;
    let result = match operation {
        "add.checked" => left.checked_add(right),
        "sub.checked" => left.checked_sub(right),
        "mul.checked" => left.checked_mul(right),
        "div.checked" if right == 0 => return Err(format!("{name} division by zero")),
        "div.checked" => left.checked_div(right),
        _ => unreachable!(),
    }
    .ok_or_else(|| format!("{name} arithmetic overflow"))?;
    if result > unsigned_max(bits) {
        return Err(format!("{name} arithmetic overflow"));
    }
    number_value(result.to_string())
}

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
fn member<'a>(value: &'a Map<String, Value>, name: &str, path: &str) -> Result<&'a Value> {
    value
        .get(name)
        .ok_or_else(|| format!("{path}.{name}: missing member"))
}
fn text<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    value
        .as_str()
        .ok_or_else(|| format!("{path}: must be a string"))
}
fn keys(value: &Map<String, Value>, path: &str, expected: &[&str]) -> Result<()> {
    let actual = value.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let expected = expected.iter().copied().collect::<BTreeSet<_>>();
    if actual != expected {
        return Err(format!(
            "{path}: object keys do not match bounded body contract"
        ));
    }
    Ok(())
}
fn identifier(value: &Value, path: &str) -> Result<String> {
    let value = text(value, path)?;
    if value.is_empty()
        || value.len() > 96
        || !value.chars().enumerate().all(|(index, character)| {
            matches!(character, '_' | '.' | '-')
                || character.is_ascii_alphanumeric() && (index > 0 || !character.is_ascii_digit())
        })
    {
        return Err(format!("{path}: invalid identifier"));
    }
    Ok(value.into())
}
fn digest(value: &Value, path: &str) -> Result<String> {
    let value = text(value, path)?;
    if value.len() != 64
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(format!("{path}: invalid hash"));
    }
    Ok(value.into())
}
pub(crate) fn capacity(node: &Value) -> Option<u64> {
    match node["kind"].as_str()? {
        "bytes" => node["max_bytes"].as_u64(),
        "string" => node["max_utf8_bytes"].as_u64(),
        _ => None,
    }
}
pub(crate) fn decode_base64url(value: &str) -> Result<Vec<u8>> {
    if value.len() % 4 == 1 {
        return Err("invalid unpadded base64url length".into());
    }
    let mut output = Vec::new();
    let mut buffer = 0_u32;
    let mut bits = 0_u8;
    for byte in value.bytes() {
        let digit = match byte {
            b'A'..=b'Z' => byte - b'A',
            b'a'..=b'z' => byte - b'a' + 26,
            b'0'..=b'9' => byte - b'0' + 52,
            b'-' => 62,
            b'_' => 63,
            _ => return Err("must be unpadded base64url".into()),
        };
        buffer = (buffer << 6) | u32::from(digit);
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            output.push(((buffer >> bits) & 0xff) as u8);
        }
    }
    if bits > 0 && buffer & ((1_u32 << bits) - 1) != 0 {
        return Err("noncanonical base64url trailing bits".into());
    }
    Ok(output)
}
pub(crate) fn bounded_literal(value: &Value, node: &Value, path: &str) -> Result<()> {
    if node["kind"] == "primitive" && matches!(node["name"].as_str(), Some("f32" | "f64")) {
        return crate::float_bounded_0_4::validate_value(value, node);
    }
    if node["kind"].as_str() == Some("primitive")
        && let Some(name) = node["name"].as_str()
        && let Some((signed, bits)) = integer_bounds(name)
    {
        let valid = if signed {
            exact_i128(value).is_some_and(|item| {
                let (minimum, maximum) = signed_bounds(bits);
                minimum <= item && item <= maximum
            })
        } else {
            exact_u128(value).is_some_and(|item| item <= unsigned_max(bits))
        };
        if valid {
            return Ok(());
        }
        if exact_i128(value).is_some() || exact_u128(value).is_some() {
            return Err(format!("{path}: integer outside {name}"));
        }
        return Err(format!(
            "{path}: literal must be {} {name} integer",
            if name.starts_with('i') { "an" } else { "a" }
        ));
    }
    if node == &json!({"kind":"primitive","name":"char"}) {
        crate::validate_char_value_0_3(value, path)?;
        return Ok(());
    }
    if node == &json!({"kind":"primitive","name":"bool"}) {
        return value
            .as_bool()
            .map(|_| ())
            .ok_or_else(|| format!("{path}: literal must be boolean"));
    }
    let limit = capacity(node).ok_or_else(|| format!("{path}: literal requires bounded type"))?;
    match node["kind"].as_str() {
        Some("string") => {
            if text(value, path)?.len() as u64 > limit {
                return Err(format!("{path}: string exceeds UTF-8 capacity"));
            }
        }
        Some("bytes") => {
            let item = object(value, path)?;
            keys(item, path, &["bytes"])?;
            if decode_base64url(text(
                member(item, "bytes", path)?,
                &format!("{path}.bytes"),
            )?)?
            .len() as u64
                > limit
            {
                return Err(format!("{path}.bytes: capacity exceeded"));
            }
        }
        _ => return Err(format!("{path}: literal requires bounded type")),
    }
    Ok(())
}
fn type_identity(descriptors: &BTreeMap<String, &Value>, node: &Value) -> Option<String> {
    descriptors
        .iter()
        .find_map(|(identity, descriptor)| (descriptor["type"] == *node).then(|| identity.clone()))
}

pub fn validate_typed_function_body_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    keys(
        root,
        "$",
        &[
            "schema",
            "interface",
            "function",
            "parameters",
            "operations",
            "read_only",
            "body_sha256",
        ],
    )?;
    if text(member(root, "schema", "$")?, "$.schema")? != "ailig.typed-function-body/0.3"
        || member(root, "read_only", "$")?.as_bool() != Some(true)
    {
        return Err("$.schema: unsupported typed function body".into());
    }
    let interface_value = member(root, "interface", "$")?;
    crate::typed_module_0_2::validate_typed_module_interface_0_3(interface_value)?;
    if crate::recursive_graph_0_4::contains(&interface_value["types"]) {
        return Err("recursive graphs require linked executor".into());
    }
    let interface = object(interface_value, "$.interface")?;
    let function_name = identifier(member(root, "function", "$")?, "$.function")?;
    let declaration = array(
        member(interface, "functions", "$.interface")?,
        "$.interface.functions",
    )?
    .iter()
    .find(|entry| entry["name"].as_str() == Some(&function_name))
    .ok_or("$.function: function is not declared")?;
    let descriptors = array(
        member(interface, "types", "$.interface")?,
        "$.interface.types",
    )?
    .iter()
    .map(|descriptor| {
        Ok((
            digest(&descriptor["type_sha256"], "type_sha256")?,
            descriptor,
        ))
    })
    .collect::<Result<BTreeMap<_, _>>>()?;
    let signature = &descriptors
        .get(text(&declaration["type_sha256"], "function.type_sha256")?)
        .ok_or("function signature missing")?["type"];
    if !signature["effects"].as_array().is_some_and(Vec::is_empty) {
        return Err("$.function: bounded core function must be pure".into());
    }
    let parameters = array(member(root, "parameters", "$")?, "$.parameters")?;
    let expected_parameters = array(&signature["parameters"], "signature.parameters")?;
    if parameters.len() != expected_parameters.len() {
        return Err("$.parameters: parameter count differs from signature".into());
    }
    let mut available = BTreeMap::new();
    let mut parameter_names = Vec::new();
    for (index, (raw, expected)) in parameters.iter().zip(expected_parameters).enumerate() {
        let path = format!("$.parameters[{index}]");
        let parameter = object(raw, &path)?;
        keys(parameter, &path, &["name", "type_sha256"])?;
        let name = identifier(member(parameter, "name", &path)?, &format!("{path}.name"))?;
        let identity = digest(
            member(parameter, "type_sha256", &path)?,
            &format!("{path}.type_sha256"),
        )?;
        if type_identity(&descriptors, expected).as_deref() != Some(&identity) {
            return Err(format!(
                "{path}.type_sha256: parameter type differs from signature"
            ));
        }
        available.insert(format!("param:{name}"), identity);
        parameter_names.push(name);
    }
    let canonical_names = parameter_names
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if parameter_names != canonical_names {
        return Err("$.parameters: names must be unique and sorted".into());
    }
    let operations = array(member(root, "operations", "$")?, "$.operations")?;
    if operations.is_empty() {
        return Err("$.operations: must be non-empty".into());
    }
    let allowed = [
        "char.to-u32",
        "char.ge",
        "char.gt",
        "char.le",
        "char.lt",
        "char.eq",
        "const.char",
        "const.bytes",
        "const.string",
        "const.u64",
        "const.i64",
        "const.bool",
        "bytes.length",
        "string.byte-length",
        "bytes.eq",
        "string.eq",
        "bytes.concat",
        "string.concat",
        "u64.add.checked",
        "u64.sub.checked",
        "u64.mul.checked",
        "u64.div.checked",
        "u64.eq",
        "u64.lt",
        "u64.le",
        "u64.gt",
        "u64.ge",
        "i64.add.checked",
        "i64.sub.checked",
        "i64.mul.checked",
        "i64.div.checked",
        "i64.eq",
        "i64.lt",
        "i64.le",
        "i64.gt",
        "i64.ge",
        "bool.not",
        "bool.and",
        "bool.or",
        "value.select",
        "result.return",
    ];
    let mut operation_ids = BTreeSet::new();
    let mut returns = 0;
    for (index, raw) in operations.iter().enumerate() {
        let path = format!("$.operations[{index}]");
        let operation = object(raw, &path)?;
        keys(
            operation,
            &path,
            &["id", "op", "inputs", "outputs", "effects"],
        )?;
        let id = identifier(member(operation, "id", &path)?, &format!("{path}.id"))?;
        if !operation_ids.insert(id.clone()) {
            return Err(format!("{path}.id: duplicate operation"));
        }
        let opcode = text(member(operation, "op", &path)?, &format!("{path}.op"))?;
        if !crate::float_bounded_0_4::constant(opcode)
            && crate::float_bounded_0_4::parts(opcode).is_none()
            && crate::systems_integer_0_4::types(opcode).is_none()
            && !allowed.contains(&opcode)
            && !integer_constant_opcode(opcode)
            && !integer_arithmetic_opcode(opcode)
            && !integer_comparison_opcode(opcode)
        {
            return Err(format!("{path}.op: unavailable bounded opcode"));
        }
        if !array(
            member(operation, "effects", &path)?,
            &format!("{path}.effects"),
        )?
        .is_empty()
        {
            return Err(format!("{path}.effects: bounded operations are pure"));
        }
        let inputs = array(
            member(operation, "inputs", &path)?,
            &format!("{path}.inputs"),
        )?;
        let outputs = array(
            member(operation, "outputs", &path)?,
            &format!("{path}.outputs"),
        )?;
        let mut input_names = Vec::new();
        let mut input_types = Vec::new();
        for (port_index, raw_port) in inputs.iter().enumerate() {
            let port_path = format!("{path}.inputs[{port_index}]");
            let port = object(raw_port, &port_path)?;
            if port.contains_key("literal") {
                keys(port, &port_path, &["name", "type_sha256", "literal"])?;
            } else {
                keys(port, &port_path, &["name", "type_sha256", "source"])?;
                let source = text(
                    member(port, "source", &port_path)?,
                    &format!("{port_path}.source"),
                )?;
                if available.get(source).map(String::as_str) != port["type_sha256"].as_str() {
                    return Err(format!(
                        "{port_path}.source: unknown source or type mismatch"
                    ));
                }
            }
            input_names.push(identifier(
                member(port, "name", &port_path)?,
                &format!("{port_path}.name"),
            )?);
            let type_id = digest(
                member(port, "type_sha256", &port_path)?,
                &format!("{port_path}.type_sha256"),
            )?;
            input_types.push(
                *descriptors
                    .get(&type_id)
                    .ok_or_else(|| format!("{port_path}.type_sha256: undeclared type"))?,
            );
        }
        let mut output_names = Vec::new();
        let mut output_types = Vec::new();
        for (port_index, raw_port) in outputs.iter().enumerate() {
            let port_path = format!("{path}.outputs[{port_index}]");
            let port = object(raw_port, &port_path)?;
            keys(port, &port_path, &["name", "type_sha256"])?;
            output_names.push(identifier(
                member(port, "name", &port_path)?,
                &format!("{port_path}.name"),
            )?);
            let type_id = digest(
                member(port, "type_sha256", &port_path)?,
                &format!("{port_path}.type_sha256"),
            )?;
            output_types.push(
                *descriptors
                    .get(&type_id)
                    .ok_or_else(|| format!("{port_path}.type_sha256: undeclared type"))?,
            );
        }
        let canonical_inputs = input_names
            .iter()
            .cloned()
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect::<Vec<_>>();
        let canonical_outputs = output_names
            .iter()
            .cloned()
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect::<Vec<_>>();
        if input_names != canonical_inputs || output_names != canonical_outputs {
            return Err(format!("{path}: ports must be unique and sorted"));
        }
        let kind = if let Some(value) = opcode.strip_prefix("const.") {
            value
        } else {
            opcode.split('.').next().unwrap_or("")
        };
        match opcode {
            op if crate::systems_integer_0_4::types(op).is_some() => {
                crate::systems_integer_0_4::signature(
                    op,
                    &input_names,
                    &input_types,
                    &output_names,
                    &output_types,
                )?;
            }
            op if crate::float_bounded_0_4::parts(op).is_some() => {
                crate::float_bounded_0_4::signature(
                    op,
                    &input_names,
                    &input_types,
                    &output_names,
                    &output_types,
                )?;
            }
            opcode
                if matches!(
                    opcode,
                    "const.bytes" | "const.string" | "const.bool" | "const.char"
                ) || integer_constant_opcode(opcode)
                    || crate::float_bounded_0_4::constant(opcode) =>
            {
                if crate::float_bounded_0_4::constant(opcode)
                    && (inputs.len() != 1 || outputs.len() != 1)
                {
                    return Err("floating constant requires one input and output".into());
                }
                let node_matches = input_types[0]["type"]["kind"].as_str() == Some(kind)
                    || input_types[0]["type"] == json!({"kind":"primitive","name":kind});
                if input_names != ["literal"]
                    || output_names != ["value"]
                    || inputs[0]["type_sha256"] != outputs[0]["type_sha256"]
                    || !node_matches
                {
                    return Err(format!("{path}: bounded constant signature mismatch"));
                }
                bounded_literal(
                    &inputs[0]["literal"],
                    &input_types[0]["type"],
                    &format!("{path}.inputs[0].literal"),
                )?;
            }
            "bytes.length" | "string.byte-length" => {
                if input_names != ["value"]
                    || output_names != ["value"]
                    || input_types[0]["type"]["kind"].as_str() != Some(kind)
                    || output_types[0]["type"] != json!({"kind":"primitive","name":"u64"})
                {
                    return Err(format!("{path}: bounded length signature mismatch"));
                }
            }
            "bytes.eq" | "string.eq" => {
                if input_names != ["left", "right"]
                    || output_names != ["value"]
                    || input_types
                        .iter()
                        .any(|node| node["type"]["kind"].as_str() != Some(kind))
                    || output_types[0]["type"] != json!({"kind":"primitive","name":"bool"})
                {
                    return Err(format!("{path}: bounded equality signature mismatch"));
                }
            }
            "bytes.concat" | "string.concat" => {
                if input_names != ["left", "right"]
                    || output_names != ["value"]
                    || input_types
                        .iter()
                        .chain(output_types.iter())
                        .any(|node| node["type"]["kind"].as_str() != Some(kind))
                    || capacity(&output_types[0]["type"]).unwrap_or(0)
                        < capacity(&input_types[0]["type"])
                            .unwrap_or(u64::MAX)
                            .saturating_add(capacity(&input_types[1]["type"]).unwrap_or(u64::MAX))
                {
                    return Err(format!("{path}: bounded concat capacity proof failed"));
                }
            }
            opcode if char_comparison_opcode(opcode) => {
                let char_type = json!({"kind":"primitive","name":"char"});
                let bool_type = json!({"kind":"primitive","name":"bool"});
                if input_names != ["left", "right"]
                    || output_names != ["value"]
                    || input_types.iter().any(|node| node["type"] != char_type)
                    || output_types[0]["type"] != bool_type
                {
                    return Err(format!("{path}: char comparison signature mismatch"));
                }
            }
            "char.to-u32" => {
                if input_names != ["value"]
                    || output_names != ["value"]
                    || input_types[0]["type"] != json!({"kind":"primitive","name":"char"})
                    || output_types[0]["type"] != json!({"kind":"primitive","name":"u32"})
                {
                    return Err(format!("{path}: char.to-u32 signature mismatch"));
                }
            }
            opcode if integer_arithmetic_opcode(opcode) => {
                let name = opcode.split('.').next().unwrap();
                let integer_type = json!({"kind":"primitive","name":name});
                if input_names != ["left", "right"]
                    || output_names != ["value"]
                    || input_types.iter().any(|node| node["type"] != integer_type)
                    || output_types[0]["type"] != integer_type
                {
                    return Err(format!(
                        "{path}: checked {name} arithmetic signature mismatch"
                    ));
                }
            }
            opcode if integer_comparison_opcode(opcode) => {
                let name = opcode.split('.').next().unwrap();
                let integer_type = json!({"kind":"primitive","name":name});
                let bool_type = json!({"kind":"primitive","name":"bool"});
                if input_names != ["left", "right"]
                    || output_names != ["value"]
                    || input_types.iter().any(|node| node["type"] != integer_type)
                    || output_types[0]["type"] != bool_type
                {
                    return Err(format!("{path}: {name} comparison signature mismatch"));
                }
            }
            "bool.not" => {
                let bool_type = json!({"kind":"primitive","name":"bool"});
                if input_names != ["value"]
                    || output_names != ["value"]
                    || input_types[0]["type"] != bool_type
                    || output_types[0]["type"] != bool_type
                {
                    return Err(format!("{path}: boolean not signature mismatch"));
                }
            }
            "bool.and" | "bool.or" => {
                let bool_type = json!({"kind":"primitive","name":"bool"});
                if input_names != ["left", "right"]
                    || output_names != ["value"]
                    || input_types.iter().any(|node| node["type"] != bool_type)
                    || output_types[0]["type"] != bool_type
                {
                    return Err(format!("{path}: boolean binary signature mismatch"));
                }
            }
            "value.select" => {
                let bool_type = json!({"kind":"primitive","name":"bool"});
                if input_names != ["condition", "if_false", "if_true"]
                    || output_names != ["value"]
                    || input_types[0]["type"] != bool_type
                    || input_types[1]["type"] != input_types[2]["type"]
                    || output_types[0]["type"] != input_types[1]["type"]
                {
                    return Err(format!(
                        "{path}: select branches and output must share one type"
                    ));
                }
            }
            "result.return" => {
                let result_id = type_identity(&descriptors, &signature["result"]);
                if input_names != ["value"]
                    || !outputs.is_empty()
                    || result_id.as_deref() != inputs[0]["type_sha256"].as_str()
                {
                    return Err(format!("{path}: return signature mismatch"));
                }
                returns += 1;
            }
            _ => unreachable!(),
        }
        if let Some(output) = outputs.first() {
            let origin = format!("{id}:value");
            if available.contains_key(&origin) {
                return Err(format!("{path}: duplicate value origin {origin}"));
            }
            available.insert(
                origin,
                text(&output["type_sha256"], "output.type_sha256")?.into(),
            );
        }
    }
    if returns != 1
        || operations
            .last()
            .and_then(|operation| operation["op"].as_str())
            != Some("result.return")
    {
        return Err("$.operations: body must end in exactly one return".into());
    }
    let declared = text(member(root, "body_sha256", "$")?, "$.body_sha256")?;
    let mut unsigned = root.clone();
    unsigned.remove("body_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.body_sha256: typed function body identity mismatch".into());
    }
    Ok(())
}

pub fn build_typed_function_body_0_3(
    interface: &Value,
    function: &str,
    parameters: &[Value],
    operations: &[Value],
) -> Result<Value> {
    let mut value = json!({"schema":"ailig.typed-function-body/0.3","interface":interface,"function":function,"parameters":parameters,"operations":operations,"read_only":true});
    let identity = canonical_hash(&value)?;
    value
        .as_object_mut()
        .ok_or("body must be object")?
        .insert("body_sha256".into(), Value::String(identity));
    validate_typed_function_body_0_3(&value)?;
    Ok(value)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{build_language_type_descriptor_0_3, build_typed_module_interface_0_3};

    #[test]
    fn concatenation_requires_static_capacity() {
        let small_node = json!({"kind":"string","max_utf8_bytes":8,"normalization":"none"});
        let large_node = json!({"kind":"string","max_utf8_bytes":16,"normalization":"none"});
        let small = build_language_type_descriptor_0_3("pure", small_node.clone()).unwrap();
        let large = build_language_type_descriptor_0_3("pure", large_node.clone()).unwrap();
        let signature = build_language_type_descriptor_0_3("pure", json!({"kind":"function","parameters":[small_node.clone(),small_node],"result":large_node,"effects":[],"abi":"ailig"})).unwrap();
        let mut types = vec![small.clone(), large.clone(), signature.clone()];
        types.sort_by_key(|value| value["type_sha256"].as_str().unwrap().to_owned());
        let interface = build_typed_module_interface_0_3(
            "text.concat",
            "pure",
            &types,
            &[json!({"name":"concat","type_sha256":signature["type_sha256"],"export":true})],
        )
        .unwrap();
        let parameters = vec![
            json!({"name":"left","type_sha256":small["type_sha256"]}),
            json!({"name":"right","type_sha256":small["type_sha256"]}),
        ];
        let operations = vec![
            json!({"id":"joined","op":"string.concat","inputs":[{"name":"left","type_sha256":small["type_sha256"],"source":"param:left"},{"name":"right","type_sha256":small["type_sha256"],"source":"param:right"}],"outputs":[{"name":"value","type_sha256":large["type_sha256"]}],"effects":[]}),
            json!({"id":"return","op":"result.return","inputs":[{"name":"value","type_sha256":large["type_sha256"],"source":"joined:value"}],"outputs":[],"effects":[]}),
        ];
        build_typed_function_body_0_3(&interface, "concat", &parameters, &operations).unwrap();
        let mut invalid = operations;
        invalid[0]["outputs"][0]["type_sha256"] = small["type_sha256"].clone();
        assert!(
            build_typed_function_body_0_3(&interface, "concat", &parameters, &invalid).is_err()
        );
    }
}
