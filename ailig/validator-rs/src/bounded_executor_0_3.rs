//! Deterministic execution and receipts for bounded AILIG CIR 0.3.

use std::collections::BTreeMap;

use serde_json::{Value, json};

use crate::{Result, canonical_hash};

fn capacity(node: &Value) -> Result<u64> {
    if node["kind"] == "primitive" && matches!(node["name"].as_str(), Some("f32" | "f64")) {
        return Ok(if node["name"] == "f32" { 4 } else { 8 });
    }
    if let Some(value) = crate::typed_function_body_0_3::capacity(node) {
        Ok(value)
    } else if node == &json!({"kind":"primitive","name":"bool"}) {
        Ok(1)
    } else if node == &json!({"kind":"primitive","name":"char"}) {
        Ok(4)
    } else if node["kind"] == "primitive" {
        crate::typed_function_body_0_3::integer_width_bytes(node["name"].as_str().unwrap_or(""))
            .ok_or_else(|| "type has no bounded execution width".into())
    } else {
        Err("type has no bounded execution width".into())
    }
}
pub(crate) fn encode_base64url(value: &[u8]) -> String {
    const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    let mut output = String::new();
    for chunk in value.chunks(3) {
        let bits = (u32::from(chunk[0]) << 16)
            | (chunk.get(1).copied().map(u32::from).unwrap_or(0) << 8)
            | chunk.get(2).copied().map(u32::from).unwrap_or(0);
        output.push(ALPHABET[((bits >> 18) & 63) as usize] as char);
        output.push(ALPHABET[((bits >> 12) & 63) as usize] as char);
        if chunk.len() > 1 {
            output.push(ALPHABET[((bits >> 6) & 63) as usize] as char);
        }
        if chunk.len() > 2 {
            output.push(ALPHABET[(bits & 63) as usize] as char);
        }
    }
    output
}
pub(crate) fn decode(value: &Value) -> Result<Vec<u8>> {
    crate::typed_function_body_0_3::decode_base64url(
        value["bytes"]
            .as_str()
            .ok_or("bytes value missing encoding")?,
    )
}
fn execute(body: &Value, arguments: &[Value], limit: u64) -> Result<Value> {
    crate::typed_function_body_0_3::validate_typed_function_body_0_3(body)?;
    if limit == 0 || limit > i64::MAX as u64 {
        return Err("invalid execution limit".into());
    }
    let types = body["interface"]["types"]
        .as_array()
        .ok_or("interface types missing")?;
    let descriptors = types
        .iter()
        .map(|descriptor| {
            Ok((
                descriptor["type_sha256"]
                    .as_str()
                    .ok_or("type identity missing")?
                    .to_owned(),
                &descriptor["type"],
            ))
        })
        .collect::<Result<BTreeMap<_, _>>>()?;
    let parameters = body["parameters"].as_array().ok_or("parameters missing")?;
    if arguments.len() != parameters.len() {
        return Err("argument count differs from parameters".into());
    }
    let mut values = BTreeMap::<String, (String, Value)>::new();
    let mut typed_arguments = Vec::new();
    let mut live = 0_u64;
    for (index, (argument, parameter)) in arguments.iter().zip(parameters).enumerate() {
        let type_id = parameter["type_sha256"]
            .as_str()
            .ok_or("parameter type missing")?;
        let node = descriptors
            .get(type_id)
            .ok_or("parameter descriptor missing")?;
        crate::typed_function_body_0_3::bounded_literal(
            argument,
            node,
            &format!("$.arguments[{index}]"),
        )?;
        values.insert(
            format!(
                "param:{}",
                parameter["name"].as_str().ok_or("parameter name missing")?
            ),
            (type_id.into(), argument.clone()),
        );
        typed_arguments.push(json!({"type_sha256":type_id,"value":argument}));
        live = live
            .checked_add(capacity(node)?)
            .ok_or("capacity overflow")?;
    }
    let argument_capacity = live;
    let mut peak = live;
    if peak > limit {
        return Err("argument capacity exceeds live memory limit".into());
    }
    let mut trace = Vec::new();
    let mut result = None;
    for operation in body["operations"].as_array().ok_or("operations missing")? {
        let id = operation["id"].as_str().ok_or("operation id missing")?;
        let opcode = operation["op"].as_str().ok_or("opcode missing")?;
        let inputs = operation["inputs"]
            .as_array()
            .ok_or("inputs missing")?
            .iter()
            .map(|port| {
                let name = port["name"]
                    .as_str()
                    .ok_or("input name missing")?
                    .to_owned();
                let value = if port.get("literal").is_some() {
                    port["literal"].clone()
                } else {
                    values
                        .get(port["source"].as_str().ok_or("source missing")?)
                        .ok_or("source value missing")?
                        .1
                        .clone()
                };
                Ok((name, value))
            })
            .collect::<Result<BTreeMap<_, _>>>()?;
        let output = match opcode {
            op if crate::systems_integer_0_4::types(op).is_some() => {
                Some(crate::systems_integer_0_4::execute(op, &inputs)?)
            }
            op if crate::float_bounded_0_4::parts(op).is_some() => {
                Some(crate::float_bounded_0_4::execute(op, &inputs)?)
            }
            op if crate::float_bounded_0_4::constant(op) => Some(inputs["literal"].clone()),
            "const.bytes" | "const.string" | "const.bool" | "const.char" => {
                Some(inputs["literal"].clone())
            }
            _ if crate::typed_function_body_0_3::integer_constant_opcode(opcode) => {
                Some(inputs["literal"].clone())
            }
            "bytes.length" => Some(Value::from(decode(&inputs["value"])?.len() as u64)),
            "string.byte-length" => Some(Value::from(
                inputs["value"].as_str().ok_or("string required")?.len() as u64,
            )),
            "bytes.eq" | "string.eq" => Some(Value::Bool(inputs["left"] == inputs["right"])),
            "bytes.concat" => {
                let mut joined = decode(&inputs["left"])?;
                joined.extend(decode(&inputs["right"])?);
                Some(json!({"bytes":encode_base64url(&joined)}))
            }
            "string.concat" => Some(Value::String(format!(
                "{}{}",
                inputs["left"].as_str().ok_or("string required")?,
                inputs["right"].as_str().ok_or("string required")?
            ))),
            _ if crate::typed_function_body_0_3::char_comparison_opcode(opcode) => {
                Some(Value::Bool(crate::compare_char_0_3(
                    opcode,
                    &inputs["left"],
                    &inputs["right"],
                    "$.execution",
                )?))
            }
            "char.to-u32" => Some(Value::from(crate::char_to_u32_0_3(
                &inputs["value"],
                "$.execution",
            )?)),
            _ if crate::typed_function_body_0_3::integer_arithmetic_opcode(opcode)
                || crate::typed_function_body_0_3::integer_comparison_opcode(opcode) =>
            {
                Some(crate::typed_function_body_0_3::execute_integer_binary(
                    opcode,
                    &inputs["left"],
                    &inputs["right"],
                )?)
            }
            "bool.not" => Some(Value::Bool(
                !inputs["value"].as_bool().ok_or("boolean required")?,
            )),
            "bool.and" => Some(Value::Bool(
                inputs["left"].as_bool().ok_or("boolean required")?
                    && inputs["right"].as_bool().ok_or("boolean required")?,
            )),
            "bool.or" => Some(Value::Bool(
                inputs["left"].as_bool().ok_or("boolean required")?
                    || inputs["right"].as_bool().ok_or("boolean required")?,
            )),
            "value.select" => Some(
                if inputs["condition"].as_bool().ok_or("boolean required")? {
                    inputs["if_true"].clone()
                } else {
                    inputs["if_false"].clone()
                },
            ),
            "result.return" => {
                let source = operation["inputs"][0]["source"]
                    .as_str()
                    .ok_or("return source missing")?;
                let (type_id, value) = values.get(source).ok_or("return value missing")?;
                result = Some(json!({"type_sha256":type_id,"value":value}));
                None
            }
            _ => return Err("unsupported validated opcode".into()),
        };
        let mut entry = json!({"operation":id,"op":opcode});
        if let Some(value) = output {
            let output_port = &operation["outputs"][0];
            let type_id = output_port["type_sha256"]
                .as_str()
                .ok_or("output type missing")?;
            let node = descriptors
                .get(type_id)
                .ok_or("output descriptor missing")?;
            crate::typed_function_body_0_3::bounded_literal(&value, node, "$.trace.value")?;
            values.insert(format!("{id}:value"), (type_id.into(), value.clone()));
            live = live
                .checked_add(capacity(node)?)
                .ok_or("capacity overflow")?;
            peak = peak.max(live);
            if peak > limit {
                return Err("live value capacity exceeds memory limit".into());
            }
            entry["type_sha256"] = Value::String(type_id.into());
            entry["value"] = value;
            entry["live_capacity_bytes"] = Value::from(live);
        }
        trace.push(entry);
    }
    let result = result.ok_or("validated body did not return")?;
    let mut receipt = json!({
        "schema":"ailig.bounded-execution-receipt/0.3",
        "body_sha256":body["body_sha256"],
        "arguments":typed_arguments,
        "limits":{"max_live_capacity_bytes":limit},
        "usage":{"argument_capacity_bytes":argument_capacity,"peak_live_capacity_bytes":peak},
        "trace":trace,"result":result,"read_only":true
    });
    let identity = canonical_hash(&receipt)?;
    receipt
        .as_object_mut()
        .ok_or("receipt object missing")?
        .insert("receipt_sha256".into(), Value::String(identity));
    Ok(receipt)
}
pub fn execute_typed_function_body_0_3(
    body: &Value,
    arguments: &[Value],
    max_live_capacity_bytes: u64,
) -> Result<Value> {
    let receipt = execute(body, arguments, max_live_capacity_bytes)?;
    validate_bounded_execution_receipt_0_3(&receipt, body)?;
    Ok(receipt)
}
pub fn validate_bounded_execution_receipt_0_3(receipt: &Value, body: &Value) -> Result<()> {
    let arguments = receipt["arguments"]
        .as_array()
        .ok_or("receipt arguments missing")?
        .iter()
        .map(|item| {
            item.get("value")
                .cloned()
                .ok_or_else(|| "argument value missing".to_owned())
        })
        .collect::<Result<Vec<_>>>()?;
    let limit = receipt["limits"]["max_live_capacity_bytes"]
        .as_u64()
        .ok_or("receipt limit invalid")?;
    if &execute(body, &arguments, limit)? != receipt {
        return Err("bounded execution receipt mismatch".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        build_language_type_descriptor_0_3, build_typed_function_body_0_3,
        build_typed_module_interface_0_3,
    };

    #[test]
    fn string_concat_accounts_declared_capacity() {
        let small_node = json!({"kind":"string","max_utf8_bytes":8,"normalization":"none"});
        let large_node = json!({"kind":"string","max_utf8_bytes":16,"normalization":"none"});
        let small = build_language_type_descriptor_0_3("pure", small_node.clone()).unwrap();
        let large = build_language_type_descriptor_0_3("pure", large_node.clone()).unwrap();
        let signature = build_language_type_descriptor_0_3("pure", json!({"kind":"function","parameters":[small_node.clone(),small_node],"result":large_node,"effects":[],"abi":"ailig"})).unwrap();
        let mut types = vec![small.clone(), large.clone(), signature.clone()];
        types.sort_by_key(|item| item["type_sha256"].as_str().unwrap().to_owned());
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
        let body =
            build_typed_function_body_0_3(&interface, "concat", &parameters, &operations).unwrap();
        let receipt =
            execute_typed_function_body_0_3(&body, &[json!("olá"), json!(" mundo")], 32).unwrap();
        assert_eq!(receipt["result"]["value"], json!("olá mundo"));
        assert_eq!(
            receipt["usage"],
            json!({"argument_capacity_bytes":16,"peak_live_capacity_bytes":32})
        );
        assert!(execute_typed_function_body_0_3(&body, &[json!(""), json!("")], 31).is_err());
    }
}
