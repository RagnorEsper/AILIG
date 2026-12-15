//! Canonical effect-free SSA function bodies for the AILIG CIR 0.2 core.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash};

fn obj<'a>(v: &'a Value, p: &str) -> Result<&'a Map<String, Value>> {
    v.as_object()
        .ok_or_else(|| format!("{p}: must be an object"))
}
fn arr<'a>(v: &'a Value, p: &str) -> Result<&'a Vec<Value>> {
    v.as_array().ok_or_else(|| format!("{p}: must be an array"))
}
fn text<'a>(v: &'a Value, p: &str) -> Result<&'a str> {
    v.as_str().ok_or_else(|| format!("{p}: must be a string"))
}
fn get<'a>(o: &'a Map<String, Value>, k: &str, p: &str) -> Result<&'a Value> {
    o.get(k).ok_or_else(|| format!("{p}.{k}: missing member"))
}
fn keys(o: &Map<String, Value>, p: &str, required: &[&str], optional: &[&str]) -> Result<()> {
    let actual = o.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let required = required.iter().copied().collect::<BTreeSet<_>>();
    let allowed = required
        .union(&optional.iter().copied().collect())
        .copied()
        .collect::<BTreeSet<_>>();
    if !required.is_subset(&actual) || !actual.is_subset(&allowed) {
        return Err(format!("{p}: object keys do not match the CIR contract"));
    }
    Ok(())
}
fn ident(v: &Value, p: &str) -> Result<String> {
    let s = text(v, p)?;
    if s.is_empty()
        || s.len() > 96
        || !s.chars().enumerate().all(|(i, c)| {
            matches!(c, '_' | '.' | '-')
                || c.is_ascii_alphanumeric() && (i > 0 || !c.is_ascii_digit())
        })
    {
        return Err(format!("{p}: invalid AILIG identifier"));
    }
    Ok(s.into())
}
fn digest(v: &Value, p: &str) -> Result<String> {
    let s = text(v, p)?;
    if s.len() != 64
        || !s
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
    {
        return Err(format!("{p}: must be a lowercase SHA-256"));
    }
    Ok(s.into())
}
fn port<'a>(v: &'a Value, p: &str, input: bool) -> Result<&'a Map<String, Value>> {
    let o = obj(v, p)?;
    keys(
        o,
        p,
        &["name", "type_sha256"],
        if input { &["source", "literal"] } else { &[] },
    )?;
    ident(get(o, "name", p)?, &format!("{p}.name"))?;
    digest(get(o, "type_sha256", p)?, &format!("{p}.type_sha256"))?;
    if input {
        if o.contains_key("source") == o.contains_key("literal") {
            return Err(format!(
                "{p}: input must contain exactly one of source or literal"
            ));
        }
        if let Some(source) = o.get("source") {
            let source = text(source, &format!("{p}.source"))?;
            let valid = source
                .strip_prefix("param:")
                .map(|name| ident(&Value::String(name.into()), p).is_ok())
                .unwrap_or_else(|| {
                    source.split_once(':').is_some_and(|(a, b)| {
                        !b.contains(':') && {
                            ident(&Value::String(a.into()), p).is_ok()
                                && ident(&Value::String(b.into()), p).is_ok()
                        }
                    })
                });
            if !valid {
                return Err(format!("{p}.source: invalid SSA source"));
            }
        }
        if let Some(literal) = o.get("literal")
            && (literal.is_array() || literal.is_object() || literal.is_f64())
        {
            return Err(format!("{p}.literal: invalid deterministic literal"));
        }
    }
    Ok(o)
}

pub(crate) fn validate_typed_function_body(value: &Value) -> Result<()> {
    let root = obj(value, "$")?;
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
        &[],
    )?;
    if text(get(root, "schema", "$")?, "$.schema")? != "ailig.typed-function-body/0.2"
        || get(root, "read_only", "$")?.as_bool() != Some(true)
    {
        return Err("$.schema: unsupported typed function body".into());
    }
    let interface_value = get(root, "interface", "$")?;
    crate::typed_module_0_2::validate_typed_module_interface(interface_value)?;
    let interface = obj(interface_value, "$.interface")?;
    let function_name = ident(get(root, "function", "$")?, "$.function")?;
    let declaration = arr(
        get(interface, "functions", "$.interface")?,
        "$.interface.functions",
    )?
    .iter()
    .find(|f| f["name"].as_str() == Some(&function_name))
    .and_then(Value::as_object)
    .ok_or("$.function: function is not declared by interface")?;
    let mut descriptors = BTreeMap::<String, &Map<String, Value>>::new();
    for raw in arr(get(interface, "types", "$.interface")?, "$.interface.types")? {
        let descriptor = obj(raw, "$.interface.types[]")?;
        descriptors.insert(
            text(get(descriptor, "type_sha256", "$.interface.types[]")?, "")?.into(),
            descriptor,
        );
    }
    let signature_id = text(get(declaration, "type_sha256", "$.declaration")?, "")?;
    let signature_descriptor = descriptors
        .get(signature_id)
        .ok_or("$.function: signature is missing")?;
    let signature = obj(
        get(signature_descriptor, "type", "$.signature")?,
        "$.signature",
    )?;
    if !arr(
        get(signature, "effects", "$.signature")?,
        "$.signature.effects",
    )?
    .is_empty()
    {
        return Err("$.function: effectful bodies are unavailable in CIR 0.2 core".into());
    }
    let expected_parameters = arr(
        get(signature, "parameters", "$.signature")?,
        "$.signature.parameters",
    )?;
    let parameters = arr(get(root, "parameters", "$")?, "$.parameters")?;
    if parameters.len() != expected_parameters.len() {
        return Err("$.parameters: parameter count differs from function type".into());
    }
    let identity_for = |node: &Value| {
        descriptors.iter().find_map(|(id, descriptor)| {
            (descriptor.get("type") == Some(node)).then_some(id.clone())
        })
    };
    let mut available = BTreeMap::new();
    let mut parameter_names = Vec::new();
    for (index, (raw, expected)) in parameters.iter().zip(expected_parameters).enumerate() {
        let p = format!("$.parameters[{index}]");
        let parameter = obj(raw, &p)?;
        keys(parameter, &p, &["name", "type_sha256"], &[])?;
        let name = ident(get(parameter, "name", &p)?, &format!("{p}.name"))?;
        let id = digest(
            get(parameter, "type_sha256", &p)?,
            &format!("{p}.type_sha256"),
        )?;
        if identity_for(expected).as_deref() != Some(&id) {
            return Err(format!(
                "{p}.type_sha256: parameter type differs from signature"
            ));
        }
        available.insert(format!("param:{name}"), id);
        parameter_names.push(name);
    }
    let mut sorted_names = parameter_names.clone();
    sorted_names.sort();
    sorted_names.dedup();
    if parameter_names != sorted_names {
        return Err("$.parameters: parameter names must be unique and sorted".into());
    }
    let primitive = |id: &str| -> Option<&str> {
        let node = descriptors.get(id)?.get("type")?.as_object()?;
        (node.get("kind")?.as_str()? == "primitive")
            .then(|| node.get("name")?.as_str())
            .flatten()
    };
    let integers = [
        "i8", "i16", "i32", "i64", "i128", "u8", "u16", "u32", "u64", "u128",
    ];
    let integer_literal_fits = |name: &str, literal: &Value| -> bool {
        let bits = name[1..].parse::<u32>().ok();
        match (name.starts_with('i'), bits) {
            (true, Some(bits)) if bits <= 64 => literal.as_i64().is_some_and(|value| {
                let minimum = -(1_i128 << (bits - 1));
                let maximum = (1_i128 << (bits - 1)) - 1;
                (value as i128) >= minimum && (value as i128) <= maximum
            }),
            (true, Some(_)) => literal.as_i64().is_some(),
            (false, Some(bits)) if bits < 64 => literal
                .as_u64()
                .is_some_and(|value| value < (1_u64 << bits)),
            (false, Some(_)) => literal.as_u64().is_some(),
            _ => false,
        }
    };
    let operations = arr(get(root, "operations", "$")?, "$.operations")?;
    if operations.is_empty() {
        return Err("$.operations: must not be empty".into());
    }
    let mut operation_ids = BTreeSet::new();
    let mut returns = 0;
    for (index, raw) in operations.iter().enumerate() {
        let p = format!("$.operations[{index}]");
        let operation = obj(raw, &p)?;
        let raw_opcode = text(get(operation, "op", &p)?, &format!("{p}.op"))?;
        let required_keys = if raw_opcode == "call.pure" {
            &["id", "op", "inputs", "outputs", "effects", "callee"][..]
        } else {
            &["id", "op", "inputs", "outputs", "effects"][..]
        };
        keys(operation, &p, required_keys, &[])?;
        let operation_id = ident(get(operation, "id", &p)?, &format!("{p}.id"))?;
        if !operation_ids.insert(operation_id.clone()) {
            return Err(format!("{p}.id: duplicate operation"));
        }
        let opcode = text(get(operation, "op", &p)?, &format!("{p}.op"))?;
        if !matches!(
            opcode,
            "const.int"
                | "const.bool"
                | "arith.add"
                | "arith.sub"
                | "arith.mul"
                | "cmp.eq"
                | "cmp.lt"
                | "value.select"
                | "call.pure"
                | "result.return"
        ) {
            return Err(format!("{p}.op: opcode is unavailable in CIR 0.2 core"));
        }
        let inputs = arr(get(operation, "inputs", &p)?, &format!("{p}.inputs"))?
            .iter()
            .enumerate()
            .map(|(i, value)| port(value, &format!("{p}.inputs[{i}]"), true))
            .collect::<Result<Vec<_>>>()?;
        let outputs = arr(get(operation, "outputs", &p)?, &format!("{p}.outputs"))?
            .iter()
            .enumerate()
            .map(|(i, value)| port(value, &format!("{p}.outputs[{i}]"), false))
            .collect::<Result<Vec<_>>>()?;
        for (label, ports) in [("inputs", &inputs), ("outputs", &outputs)] {
            let names = ports
                .iter()
                .map(|port| text(&port["name"], ""))
                .collect::<Result<Vec<_>>>()?;
            let mut sorted = names.clone();
            sorted.sort();
            sorted.dedup();
            if names != sorted {
                return Err(format!("{p}.{label}: port names must be unique and sorted"));
            }
        }
        if !arr(get(operation, "effects", &p)?, &format!("{p}.effects"))?.is_empty() {
            return Err(format!("{p}.effects: core opcodes are effect-free"));
        }
        let input_types = inputs
            .iter()
            .map(|port| text(&port["type_sha256"], ""))
            .collect::<Result<Vec<_>>>()?;
        let output_types = outputs
            .iter()
            .map(|port| text(&port["type_sha256"], ""))
            .collect::<Result<Vec<_>>>()?;
        let input_names = inputs
            .iter()
            .map(|port| text(&port["name"], ""))
            .collect::<Result<Vec<_>>>()?;
        let output_names = outputs
            .iter()
            .map(|port| text(&port["name"], ""))
            .collect::<Result<Vec<_>>>()?;
        for (i, port) in inputs.iter().enumerate() {
            let id = input_types[i];
            if !descriptors.contains_key(id) {
                return Err(format!("{p}.inputs[{i}].type_sha256: undeclared type"));
            }
            if let Some(source) = port.get("source")
                && available
                    .get(source.as_str().expect("validated"))
                    .map(String::as_str)
                    != Some(id)
            {
                return Err(format!(
                    "{p}.inputs[{i}].source: unknown source or type mismatch"
                ));
            }
        }
        if output_types.iter().any(|id| !descriptors.contains_key(*id)) {
            return Err(format!("{p}.outputs: undeclared type"));
        }
        let is_integer = |id: &str| primitive(id).is_some_and(|name| integers.contains(&name));
        let mismatch = match opcode {
            "const.int" => {
                let integer_name = input_types.first().and_then(|id| primitive(id));
                input_names != ["literal"]
                    || output_names != ["value"]
                    || !inputs[0].contains_key("literal")
                    || input_types != output_types
                    || !is_integer(input_types[0])
                    || !integer_name
                        .is_some_and(|name| integer_literal_fits(name, &inputs[0]["literal"]))
            }
            "const.bool" => {
                input_names != ["literal"]
                    || output_names != ["value"]
                    || input_types != output_types
                    || primitive(input_types[0]) != Some("bool")
                    || !inputs[0]["literal"].is_boolean()
            }
            "arith.add" | "arith.sub" | "arith.mul" => {
                input_names != ["left", "right"]
                    || output_names != ["value"]
                    || input_types[0] != input_types[1]
                    || input_types[0] != output_types[0]
                    || !is_integer(input_types[0])
            }
            "cmp.eq" | "cmp.lt" => {
                input_names != ["left", "right"]
                    || output_names != ["value"]
                    || input_types[0] != input_types[1]
                    || !is_integer(input_types[0])
                    || primitive(output_types[0]) != Some("bool")
            }
            "value.select" => {
                input_names != ["condition", "if_false", "if_true"]
                    || output_names != ["value"]
                    || primitive(input_types[0]) != Some("bool")
                    || input_types[1] != input_types[2]
                    || input_types[1] != output_types[0]
            }
            "call.pure" => {
                let callee = ident(get(operation, "callee", &p)?, &format!("{p}.callee"))?;
                let callee_declaration = arr(
                    get(interface, "functions", "$.interface")?,
                    "$.interface.functions",
                )?
                .iter()
                .find_map(|candidate| {
                    let candidate = candidate.as_object()?;
                    (candidate.get("name")?.as_str()? == callee).then_some(candidate)
                });
                let callee_signature = callee_declaration
                    .and_then(|declaration| declaration.get("type_sha256"))
                    .and_then(Value::as_str)
                    .and_then(|id| descriptors.get(id))
                    .and_then(|descriptor| descriptor.get("type"))
                    .and_then(Value::as_object);
                let expected_inputs = callee_signature
                    .and_then(|signature| signature.get("parameters"))
                    .and_then(Value::as_array)
                    .and_then(|parameters| {
                        parameters
                            .iter()
                            .map(&identity_for)
                            .collect::<Option<Vec<_>>>()
                    });
                let expected_output = callee_signature
                    .and_then(|signature| signature.get("result"))
                    .and_then(identity_for);
                callee == function_name
                    || expected_inputs.as_ref().is_none_or(|expected| {
                        expected.iter().map(String::as_str).collect::<Vec<_>>() != input_types
                    })
                    || output_names != ["value"]
                    || expected_output.as_deref() != output_types.first().copied()
            }
            "result.return" => {
                returns += 1;
                index + 1 != operations.len()
                    || input_names != ["value"]
                    || !outputs.is_empty()
                    || identity_for(get(signature, "result", "$.signature")?).as_deref()
                        != Some(input_types[0])
            }
            _ => unreachable!(),
        };
        if mismatch {
            return Err(format!("{p}: {opcode} signature mismatch"));
        }
        for output in outputs {
            let origin = format!("{operation_id}:{}", text(&output["name"], "")?);
            if available.contains_key(&origin) {
                return Err(format!("{p}: duplicate value origin {origin}"));
            }
            available.insert(origin, text(&output["type_sha256"], "")?.into());
        }
    }
    if returns != 1 {
        return Err("$.operations: body must contain exactly one terminal return".into());
    }
    let declared = text(get(root, "body_sha256", "$")?, "$.body_sha256")?;
    let mut unsigned = root.clone();
    unsigned.remove("body_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.body_sha256: typed function body identity mismatch".into());
    }
    Ok(())
}

pub fn build_typed_function_body(
    interface: &Value,
    function: &str,
    parameters: &[Value],
    operations: &[Value],
) -> Result<Value> {
    let mut value = json!({
        "schema": "ailig.typed-function-body/0.2",
        "interface": interface,
        "function": function,
        "parameters": parameters,
        "operations": operations,
        "read_only": true
    });
    let identity = canonical_hash(&value)?;
    value
        .as_object_mut()
        .expect("body object")
        .insert("body_sha256".into(), Value::String(identity));
    validate_typed_function_body(&value)?;
    Ok(value)
}
