//! Deterministic interpreter and receipts for the effect-free CIR 0.2 core.

use std::collections::BTreeMap;

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash};

#[derive(Clone)]
enum Scalar {
    Integer(i128),
    Bool(bool),
}

impl Scalar {
    fn from_json(value: &Value, path: &str) -> Result<Self> {
        if let Some(value) = value.as_i64() {
            Ok(Self::Integer(value as i128))
        } else if let Some(value) = value.as_u64() {
            Ok(Self::Integer(value as i128))
        } else if let Some(value) = value.as_bool() {
            Ok(Self::Bool(value))
        } else {
            Err(format!("{path}: must be integer or boolean"))
        }
    }
    fn as_integer(&self, path: &str) -> Result<i128> {
        match self {
            Self::Integer(value) => Ok(*value),
            _ => Err(format!("{path}: expected integer")),
        }
    }
    fn as_bool(&self, path: &str) -> Result<bool> {
        match self {
            Self::Bool(value) => Ok(*value),
            _ => Err(format!("{path}: expected bool")),
        }
    }
    fn to_json(&self) -> Result<Value> {
        match self {
            Self::Bool(value) => Ok(Value::Bool(*value)),
            Self::Integer(value) if *value < 0 => i64::try_from(*value)
                .map(Value::from)
                .map_err(|_| "integer is outside CIR JSON envelope".into()),
            Self::Integer(value) => u64::try_from(*value)
                .map(Value::from)
                .map_err(|_| "integer is outside CIR JSON envelope".into()),
        }
    }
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
fn text<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    value
        .as_str()
        .ok_or_else(|| format!("{path}: must be a string"))
}
fn member<'a>(item: &'a Map<String, Value>, name: &str, path: &str) -> Result<&'a Value> {
    item.get(name)
        .ok_or_else(|| format!("{path}.{name}: missing member"))
}
fn valid_hash(value: &Value, path: &str) -> Result<()> {
    let digest = text(value, path)?;
    if digest.len() != 64
        || !digest
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err(format!("{path}: invalid hash"));
    }
    Ok(())
}
fn valid_identifier(value: &Value, path: &str) -> Result<()> {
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
    Ok(())
}
fn bounds(name: &str) -> Result<(i128, i128)> {
    let bits = name[1..]
        .parse::<u32>()
        .map_err(|_| format!("unsupported integer type {name}"))?;
    let signed = name.starts_with('i');
    let minimum = if signed {
        if bits == 128 {
            i128::MIN
        } else {
            -(1_i128 << (bits - 1))
        }
    } else {
        0
    };
    let maximum = if signed {
        if bits == 128 {
            i128::MAX
        } else {
            (1_i128 << (bits - 1)) - 1
        }
    } else if bits >= 64 {
        u64::MAX as i128
    } else {
        (1_i128 << bits) - 1
    };
    Ok((minimum.max(i64::MIN as i128), maximum.min(u64::MAX as i128)))
}
fn validate_scalar_type(value: &Scalar, node: &Map<String, Value>, path: &str) -> Result<()> {
    if text(member(node, "kind", path)?, path)? != "primitive" {
        return Err(format!("{path}: type is not an executable primitive"));
    }
    let name = text(member(node, "name", path)?, path)?;
    match (name, value) {
        ("bool", Scalar::Bool(_)) => Ok(()),
        (name, Scalar::Integer(value)) if name.starts_with('i') || name.starts_with('u') => {
            let (minimum, maximum) = bounds(name)?;
            if *value < minimum || *value > maximum {
                Err(format!("{path}: integer is outside declared width"))
            } else {
                Ok(())
            }
        }
        _ => Err(format!("{path}: value differs from declared type")),
    }
}

pub(crate) fn validate_typed_execution_receipt(value: &Value) -> Result<()> {
    let item = object(value, "$")?;
    let expected = [
        "schema",
        "body_sha256",
        "arguments",
        "status",
        "result",
        "trace",
        "effects",
        "read_only",
        "execution_sha256",
    ];
    if item.len() != expected.len() || expected.iter().any(|key| !item.contains_key(*key)) {
        return Err("$: invalid typed execution receipt keys".into());
    }
    if text(member(item, "schema", "$")?, "$.schema")? != "ailig.typed-execution-receipt/0.2"
        || text(member(item, "status", "$")?, "$.status")? != "succeeded"
        || member(item, "read_only", "$")?.as_bool() != Some(true)
        || !array(member(item, "effects", "$")?, "$.effects")?.is_empty()
    {
        return Err("$.schema: unsupported or effectful typed execution receipt".into());
    }
    for hash_name in ["body_sha256", "execution_sha256"] {
        valid_hash(member(item, hash_name, "$")?, &format!("$.{hash_name}"))?;
    }
    for (index, raw) in array(member(item, "arguments", "$")?, "$.arguments")?
        .iter()
        .enumerate()
    {
        let argument = object(raw, &format!("$.arguments[{index}]"))?;
        if argument.len() != 3
            || !["name", "type_sha256", "value"]
                .iter()
                .all(|key| argument.contains_key(*key))
        {
            return Err(format!("$.arguments[{index}]: invalid argument"));
        }
        valid_identifier(&argument["name"], &format!("$.arguments[{index}].name"))?;
        valid_hash(
            &argument["type_sha256"],
            &format!("$.arguments[{index}].type_sha256"),
        )?;
        Scalar::from_json(&argument["value"], &format!("$.arguments[{index}].value"))?;
    }
    let result = object(member(item, "result", "$")?, "$.result")?;
    if result.len() != 2 || !result.contains_key("type_sha256") || !result.contains_key("value") {
        return Err("$.result: invalid result".into());
    }
    valid_hash(&result["type_sha256"], "$.result.type_sha256")?;
    Scalar::from_json(&result["value"], "$.result.value")?;
    let trace = array(member(item, "trace", "$")?, "$.trace")?;
    if trace.is_empty() {
        return Err("$.trace: must not be empty".into());
    }
    for (index, operation) in trace.iter().enumerate() {
        valid_identifier(operation, &format!("$.trace[{index}]"))?;
    }
    let declared = text(member(item, "execution_sha256", "$")?, "$.execution_sha256")?;
    let mut unsigned = item.clone();
    unsigned.remove("execution_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.execution_sha256: typed execution identity mismatch".into());
    }
    Ok(())
}

pub fn execute_typed_function_body(body: &Value, arguments: &[Value]) -> Result<Value> {
    crate::typed_function_body_0_2::validate_typed_function_body(body)?;
    let body_object = object(body, "$")?;
    let interface = object(member(body_object, "interface", "$")?, "$.interface")?;
    let mut descriptors = BTreeMap::new();
    for raw in array(
        member(interface, "types", "$.interface")?,
        "$.interface.types",
    )? {
        let descriptor = object(raw, "$.interface.types[]")?;
        descriptors.insert(
            text(&descriptor["type_sha256"], "")?.to_owned(),
            object(&descriptor["type"], "$.interface.types[].type")?,
        );
    }
    let parameters = array(member(body_object, "parameters", "$")?, "$.parameters")?;
    if arguments.len() != parameters.len() {
        return Err("argument count differs from body parameters".into());
    }
    let mut available = BTreeMap::<String, Scalar>::new();
    for (index, (argument, parameter)) in arguments.iter().zip(parameters).enumerate() {
        let argument = object(argument, &format!("arguments[{index}]"))?;
        let parameter = object(parameter, &format!("parameters[{index}]"))?;
        if argument.len() != 3
            || argument["name"] != parameter["name"]
            || argument["type_sha256"] != parameter["type_sha256"]
        {
            return Err(format!("argument {index} differs from body parameter"));
        }
        let scalar = Scalar::from_json(&argument["value"], &format!("arguments[{index}].value"))?;
        let type_id = text(&argument["type_sha256"], "")?;
        validate_scalar_type(
            &scalar,
            descriptors
                .get(type_id)
                .ok_or("argument uses undeclared type")?,
            &format!("arguments[{index}]"),
        )?;
        available.insert(format!("param:{}", text(&parameter["name"], "")?), scalar);
    }
    let operations = array(member(body_object, "operations", "$")?, "$.operations")?;
    let mut trace = Vec::new();
    let mut result = None;
    for operation in operations {
        let operation = object(operation, "$.operations[]")?;
        let id = text(&operation["id"], "")?;
        trace.push(Value::String(id.into()));
        let mut inputs = BTreeMap::new();
        for raw in array(&operation["inputs"], "$.operations[].inputs")? {
            let port = object(raw, "$.operations[].inputs[]")?;
            let value = if let Some(literal) = port.get("literal") {
                Scalar::from_json(literal, "$.operations[].inputs[].literal")?
            } else {
                available
                    .get(text(&port["source"], "")?)
                    .ok_or("validated source became unavailable")?
                    .clone()
            };
            inputs.insert(text(&port["name"], "")?.to_owned(), value);
        }
        let opcode = text(&operation["op"], "")?;
        if opcode == "result.return" {
            let input = &array(&operation["inputs"], "")?[0];
            result = Some(json!({
                "type_sha256": input["type_sha256"],
                "value": inputs["value"].to_json()?
            }));
            continue;
        }
        let output = object(&array(&operation["outputs"], "")?[0], "")?;
        let scalar = match opcode {
            "const.int" | "const.bool" => inputs["literal"].clone(),
            "arith.add" => Scalar::Integer(
                inputs["left"]
                    .as_integer(id)?
                    .checked_add(inputs["right"].as_integer(id)?)
                    .ok_or_else(|| format!("{id}: checked integer overflow"))?,
            ),
            "arith.sub" => Scalar::Integer(
                inputs["left"]
                    .as_integer(id)?
                    .checked_sub(inputs["right"].as_integer(id)?)
                    .ok_or_else(|| format!("{id}: checked integer overflow"))?,
            ),
            "arith.mul" => Scalar::Integer(
                inputs["left"]
                    .as_integer(id)?
                    .checked_mul(inputs["right"].as_integer(id)?)
                    .ok_or_else(|| format!("{id}: checked integer overflow"))?,
            ),
            "cmp.eq" => Scalar::Bool(match (&inputs["left"], &inputs["right"]) {
                (Scalar::Integer(left), Scalar::Integer(right)) => left == right,
                (Scalar::Bool(left), Scalar::Bool(right)) => left == right,
                _ => false,
            }),
            "cmp.lt" => {
                Scalar::Bool(inputs["left"].as_integer(id)? < inputs["right"].as_integer(id)?)
            }
            "value.select" => {
                if inputs["condition"].as_bool(id)? {
                    inputs["if_true"].clone()
                } else {
                    inputs["if_false"].clone()
                }
            }
            _ => return Err(format!("unsupported opcode {opcode}")),
        };
        let output_type = text(&output["type_sha256"], "")?;
        validate_scalar_type(
            &scalar,
            descriptors
                .get(output_type)
                .ok_or("output uses undeclared type")?,
            id,
        )
        .map_err(|_| format!("{id}: checked integer overflow"))?;
        available.insert(format!("{id}:{}", text(&output["name"], "")?), scalar);
    }
    let unsigned = json!({
        "schema": "ailig.typed-execution-receipt/0.2",
        "body_sha256": body_object["body_sha256"],
        "arguments": arguments,
        "status": "succeeded",
        "result": result.ok_or("validated body did not return")?,
        "trace": trace,
        "effects": [],
        "read_only": true
    });
    let mut receipt = unsigned;
    let identity = canonical_hash(&receipt)?;
    receipt
        .as_object_mut()
        .expect("receipt object")
        .insert("execution_sha256".into(), Value::String(identity));
    validate_typed_execution_receipt(&receipt)?;
    Ok(receipt)
}
