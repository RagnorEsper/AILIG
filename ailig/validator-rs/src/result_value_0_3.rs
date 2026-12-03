//! Canonical in-memory Result values for AILIG 0.3.

use serde_json::{Map, Value, json};

use crate::Result;

const MAX_DEPTH: usize = 128;

fn exact_u128(value: &Value) -> Option<u128> {
    value.as_number()?.to_string().parse::<u128>().ok()
}

fn exact_i128(value: &Value) -> Option<i128> {
    value.as_number()?.to_string().parse::<i128>().ok()
}

fn object<'a>(value: &'a Value, path: &str) -> Result<&'a Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| format!("{path}: expected object"))
}

fn validate_runtime_value(value: &Value, node: &Value, path: &str, depth: usize) -> Result<()> {
    if depth > MAX_DEPTH {
        return Err(format!("{path}: value nesting exceeds maximum depth"));
    }
    let kind = node["kind"]
        .as_str()
        .ok_or_else(|| format!("{path}: invalid type node"))?;
    match kind {
        "graph" | "graph-ref" => crate::recursive_graph_0_4::validate_value(value, node),
        "primitive" => {
            let name = node["name"].as_str();
            let valid = match name {
                Some("bool") => value.is_boolean(),
                Some("f32" | "f64") => {
                    crate::float_bounded_0_4::validate_value(value, node).is_ok()
                }
                Some("char") => crate::validate_char_value_0_3(value, path).is_ok(),
                Some("u8") => exact_u128(value).is_some_and(|item| item <= u8::MAX.into()),
                Some("u16") => exact_u128(value).is_some_and(|item| item <= u16::MAX.into()),
                Some("u32") => exact_u128(value).is_some_and(|item| item <= u32::MAX.into()),
                Some("u64") => exact_u128(value).is_some_and(|item| item <= u64::MAX.into()),
                Some("u128") => exact_u128(value).is_some(),
                Some("i8") => exact_i128(value)
                    .is_some_and(|item| i128::from(i8::MIN) <= item && item <= i128::from(i8::MAX)),
                Some("i16") => exact_i128(value).is_some_and(|item| {
                    i128::from(i16::MIN) <= item && item <= i128::from(i16::MAX)
                }),
                Some("i32") => exact_i128(value).is_some_and(|item| {
                    i128::from(i32::MIN) <= item && item <= i128::from(i32::MAX)
                }),
                Some("i64") => exact_i128(value).is_some_and(|item| {
                    i128::from(i64::MIN) <= item && item <= i128::from(i64::MAX)
                }),
                Some("i128") => exact_i128(value).is_some(),
                _ => false,
            };
            if valid {
                Ok(())
            } else {
                Err(format!(
                    "{path}: value is outside primitive {name:?} domain"
                ))
            }
        }
        "bytes" => {
            let item = object(value, path)?;
            if item.len() != 1 || !item.contains_key("bytes") {
                return Err(format!("{path}: expected canonical bytes value"));
            }
            let encoded = item["bytes"]
                .as_str()
                .ok_or_else(|| format!("{path}.bytes: expected unpadded base64url"))?;
            let decoded = crate::typed_function_body_0_3::decode_base64url(encoded)
                .map_err(|error| format!("{path}.bytes: {error}"))?;
            let capacity = node["max_bytes"]
                .as_u64()
                .ok_or_else(|| format!("{path}: invalid bytes capacity"))?;
            if decoded.len() as u64 > capacity {
                return Err(format!("{path}: bytes value exceeds declared capacity"));
            }
            Ok(())
        }
        "string" => {
            let text = value
                .as_str()
                .ok_or_else(|| format!("{path}: expected string value"))?;
            let capacity = node["max_utf8_bytes"]
                .as_u64()
                .ok_or_else(|| format!("{path}: invalid string capacity"))?;
            if text.len() as u64 > capacity {
                return Err(format!(
                    "{path}: string value exceeds declared UTF-8 capacity"
                ));
            }
            Ok(())
        }
        "array" => {
            let element_type = &node["element"];
            let length = node["length"]
                .as_u64()
                .ok_or_else(|| format!("{path}: invalid array length"))?;
            let values = value
                .as_array()
                .ok_or_else(|| format!("{path}: array value must be an array"))?;
            let observed = u64::try_from(values.len())
                .map_err(|_| format!("{path}: array value length is not representable"))?;
            if observed != length {
                return Err(format!(
                    "{path}: array value must contain exactly the declared number of elements"
                ));
            }
            for (index, item) in values.iter().enumerate() {
                validate_runtime_value(item, element_type, &format!("{path}[{index}]"), depth + 1)?;
            }
            Ok(())
        }
        "record" => {
            let fields = node["fields"]
                .as_array()
                .ok_or_else(|| format!("{path}: invalid record type"))?;
            let item = object(value, path)?;
            if item.len() != fields.len() {
                return Err(format!(
                    "{path}: record value must contain exactly one value per declared field"
                ));
            }
            for field in fields {
                let name = field["name"]
                    .as_str()
                    .ok_or_else(|| format!("{path}: invalid record field name"))?;
                let field_value = item.get(name).ok_or_else(|| {
                    format!("{path}: record value must contain exactly every declared field")
                })?;
                validate_runtime_value(
                    field_value,
                    &field["type"],
                    &format!("{path}.{name}"),
                    depth + 1,
                )?;
            }
            Ok(())
        }
        "tuple" => {
            let elements = node["elements"]
                .as_array()
                .ok_or_else(|| format!("{path}: invalid tuple type"))?;
            let values = value
                .as_array()
                .ok_or_else(|| format!("{path}: tuple value must be an array"))?;
            if values.len() != elements.len() {
                return Err(format!(
                    "{path}: tuple value must contain exactly one value per element"
                ));
            }
            for (index, (item, element_type)) in values.iter().zip(elements).enumerate() {
                validate_runtime_value(item, element_type, &format!("{path}[{index}]"), depth + 1)?;
            }
            Ok(())
        }
        "variant" => {
            let item = object(value, path)?;
            if item.len() != 2 || !item.contains_key("case") || !item.contains_key("value") {
                return Err(format!(
                    "{path}: variant value must contain exactly case and value"
                ));
            }
            let selected = item["case"]
                .as_str()
                .and_then(|name| {
                    node["cases"]
                        .as_array()?
                        .iter()
                        .find(|case| case["name"].as_str() == Some(name))
                })
                .ok_or_else(|| format!("{path}.case: variant case is not declared by the type"))?;
            validate_runtime_value(
                &item["value"],
                &selected["type"],
                &format!("{path}.value"),
                depth + 1,
            )
        }
        "option" => {
            let item = object(value, path)?;
            match item["case"].as_str() {
                Some("none") if item.len() == 1 => Ok(()),
                Some("some")
                    if item.len() == 2
                        && item.contains_key("case")
                        && item.contains_key("value") =>
                {
                    validate_runtime_value(
                        &item["value"],
                        &node["value"],
                        &format!("{path}.value"),
                        depth + 1,
                    )
                }
                _ => Err(format!(
                    "{path}: option value must be exactly none or some with a value"
                )),
            }
        }
        "result" => {
            let item = object(value, path)?;
            if item.len() != 2 || !item.contains_key("case") || !item.contains_key("value") {
                return Err(format!(
                    "{path}: Result value must contain exactly case and value"
                ));
            }
            let case = item["case"]
                .as_str()
                .ok_or_else(|| format!("{path}.case: Result case must be ok or error"))?;
            let branch = match case {
                "ok" => "ok",
                "error" => "error",
                _ => return Err(format!("{path}.case: Result case must be ok or error")),
            };
            validate_runtime_value(
                &item["value"],
                &node[branch],
                &format!("{path}.value"),
                depth + 1,
            )
        }
        _ => Err(format!(
            "{path}: runtime value validation is not defined for {kind}"
        )),
    }
}

pub fn validate_typed_runtime_value_0_3(value: &Value, type_node: &Value) -> Result<()> {
    crate::build_language_type_descriptor_0_3("pure", type_node.clone())?;
    validate_runtime_value(value, type_node, "$", 0)
}

pub fn validate_result_value_0_3(value: &Value, result_type: &Value) -> Result<()> {
    if result_type["kind"] != "result" {
        return Err("$.type: expected Result type node".into());
    }
    validate_typed_runtime_value_0_3(value, result_type)
}

pub fn build_result_ok_0_3(value: Value, result_type: &Value) -> Result<Value> {
    let result = json!({"case":"ok", "value":value});
    validate_result_value_0_3(&result, result_type)?;
    Ok(result)
}

pub fn build_result_error_0_3(value: Value, result_type: &Value) -> Result<Value> {
    let result = json!({"case":"error", "value":value});
    validate_result_value_0_3(&result, result_type)?;
    Ok(result)
}

pub fn match_result_0_3(value: &Value, result_type: &Value) -> Result<(String, Value)> {
    validate_result_value_0_3(value, result_type)?;
    Ok((
        value["case"].as_str().unwrap().to_owned(),
        value["value"].clone(),
    ))
}

#[cfg(test)]
mod algebraic_tests {
    use super::*;

    #[test]
    fn shared_algebraic_vectors_match_python_contract() {
        let vectors: Value =
            serde_json::from_str(include_str!("../../conformance/algebraic_values_0_3.json"))
                .unwrap();
        for vector in vectors["valid"].as_array().unwrap() {
            let type_node = &vectors["types"][vector["type"].as_str().unwrap()];
            validate_typed_runtime_value_0_3(&vector["value"], type_node).unwrap();
        }
        for vector in vectors["invalid"].as_array().unwrap() {
            let type_node = &vectors["types"][vector["type"].as_str().unwrap()];
            assert!(
                validate_typed_runtime_value_0_3(&vector["value"], type_node).is_err(),
                "invalid vector unexpectedly passed: {}",
                vector["id"]
            );
        }
    }

    #[test]
    fn algebraic_types_compose_recursively() {
        let type_node = json!({
            "kind":"tuple",
            "elements":[
                {"kind":"option","value":{"kind":"primitive","name":"u64"}},
                {"kind":"variant","cases":[
                    {"name":"failed","type":{"kind":"string","max_utf8_bytes":8,"normalization":"none"}},
                    {"name":"ready","type":{"kind":"primitive","name":"u64"}}
                ]}
            ]
        });
        let value = json!([
            {"case":"some","value":7},
            {"case":"ready","value":9}
        ]);
        validate_typed_runtime_value_0_3(&value, &type_node).unwrap();
    }
}
