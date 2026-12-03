//! Deterministic multi-function execution for linked CIR 0.2 modules.

use std::collections::BTreeMap;

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash, validate_linked_module_0_2};

#[derive(Clone)]
enum Scalar {
    Integer(i128),
    Bool(bool),
}

impl Scalar {
    fn from_json(value: &Value) -> Result<Self> {
        if let Some(value) = value.as_i64() {
            Ok(Self::Integer(value as i128))
        } else if let Some(value) = value.as_u64() {
            Ok(Self::Integer(value as i128))
        } else if let Some(value) = value.as_bool() {
            Ok(Self::Bool(value))
        } else {
            Err("value must be integer or bool".to_owned())
        }
    }
    fn integer(&self, path: &str) -> Result<i128> {
        match self {
            Self::Integer(value) => Ok(*value),
            _ => Err(format!("{path}: integer required")),
        }
    }
    fn boolean(&self, path: &str) -> Result<bool> {
        match self {
            Self::Bool(value) => Ok(*value),
            _ => Err(format!("{path}: bool required")),
        }
    }
    fn json(&self) -> Result<Value> {
        match self {
            Self::Bool(value) => Ok(Value::Bool(*value)),
            Self::Integer(value) if *value < 0 => i64::try_from(*value)
                .map(Value::from)
                .map_err(|_| "integer outside JSON envelope".to_owned()),
            Self::Integer(value) => u64::try_from(*value)
                .map(Value::from)
                .map_err(|_| "integer outside JSON envelope".to_owned()),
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
fn bounds(name: &str) -> Result<(i128, i128)> {
    let bits = name[1..]
        .parse::<u32>()
        .map_err(|_| format!("unsupported integer type {name}"))?;
    let signed = name.starts_with('i');
    let low = if signed {
        -(1_i128 << (bits.min(64) - 1))
    } else {
        0
    };
    let high = if signed {
        (1_i128 << (bits.min(64) - 1)) - 1
    } else if bits >= 64 {
        u64::MAX as i128
    } else {
        (1_i128 << bits) - 1
    };
    Ok((low.max(i64::MIN as i128), high.min(u64::MAX as i128)))
}

struct Runtime<'a> {
    bodies: BTreeMap<String, &'a Value>,
    descriptors: BTreeMap<String, &'a Map<String, Value>>,
    trace: Vec<Value>,
    max_call_depth: u64,
    max_operations: u64,
    max_trace_entries: u64,
    max_argument_bytes: u64,
    max_live_value_bytes: u64,
    operations: u64,
    live_value_bytes: u64,
}

#[derive(Clone, Copy)]
struct ExecutionLimits {
    call_depth: u64,
    operations: u64,
    trace_entries: u64,
    argument_bytes: u64,
    live_value_bytes: u64,
}

impl Runtime<'_> {
    fn check_scalar(&self, scalar: &Scalar, type_id: &str, path: &str) -> Result<()> {
        let node = self
            .descriptors
            .get(type_id)
            .ok_or_else(|| format!("{path}: undeclared type"))?;
        let name = text(&node["name"], path)?;
        match (name, scalar) {
            ("bool", Scalar::Bool(_)) => Ok(()),
            (name, Scalar::Integer(value)) => {
                let (low, high) = bounds(name)?;
                if *value < low || *value > high {
                    Err(format!("{path}: checked integer overflow"))
                } else {
                    Ok(())
                }
            }
            _ => Err(format!("{path}: value differs from type")),
        }
    }

    fn semantic_width(&self, type_id: &str) -> Result<u64> {
        let node = self
            .descriptors
            .get(type_id)
            .ok_or("type has no semantic width")?;
        match text(&node["name"], "type.name")? {
            "bool" => Ok(1),
            "i32" => Ok(4),
            "i64" => Ok(8),
            _ => Err("type has no semantic width".to_owned()),
        }
    }

    fn run(&mut self, function: &str, arguments: &[Value], depth: u64) -> Result<Value> {
        if depth > self.max_call_depth {
            return Err("resource:call_depth_exceeded".to_owned());
        }
        let body_value = *self
            .bodies
            .get(function)
            .ok_or_else(|| format!("{function}: body missing"))?;
        let body = object(body_value, function)?;
        let parameters = array(&body["parameters"], "parameters")?;
        if arguments.len() != parameters.len() {
            return Err(format!("{function}: argument count mismatch"));
        }
        let mut available = BTreeMap::<String, Scalar>::new();
        let mut frame_live_bytes = 0_u64;
        for (index, (raw_argument, raw_parameter)) in arguments.iter().zip(parameters).enumerate() {
            let argument = object(raw_argument, "argument")?;
            let parameter = object(raw_parameter, "parameter")?;
            if argument.len() != 3
                || argument["name"] != parameter["name"]
                || argument["type_sha256"] != parameter["type_sha256"]
            {
                return Err(format!(
                    "{function}: argument {index} differs from parameter"
                ));
            }
            let scalar = Scalar::from_json(&argument["value"])?;
            let type_id = text(&argument["type_sha256"], "argument.type_sha256")?;
            self.check_scalar(&scalar, type_id, function)?;
            available.insert(
                format!("param:{}", text(&parameter["name"], "parameter.name")?),
                scalar,
            );
            frame_live_bytes += self.semantic_width(type_id)?;
        }
        if depth == 1 && frame_live_bytes > self.max_argument_bytes {
            return Err("resource:argument_bytes_exceeded".to_owned());
        }
        self.live_value_bytes += frame_live_bytes;
        if self.live_value_bytes > self.max_live_value_bytes {
            return Err("resource:live_value_bytes_exceeded".to_owned());
        }
        let mut result = None;
        for raw_operation in array(&body["operations"], "operations")? {
            self.operations += 1;
            if self.operations > self.max_operations {
                return Err("resource:operation_budget_exceeded".to_owned());
            }
            if self.trace.len() as u64 >= self.max_trace_entries {
                return Err("resource:trace_budget_exceeded".to_owned());
            }
            let operation = object(raw_operation, "operation")?;
            let id = text(&operation["id"], "operation.id")?;
            self.trace.push(Value::String(format!("{function}.{id}")));
            let mut inputs = BTreeMap::<String, Scalar>::new();
            for raw_port in array(&operation["inputs"], "operation.inputs")? {
                let port = object(raw_port, "input")?;
                let scalar = if let Some(literal) = port.get("literal") {
                    Scalar::from_json(literal)?
                } else {
                    available
                        .get(text(&port["source"], "input.source")?)
                        .ok_or("validated source unavailable")?
                        .clone()
                };
                inputs.insert(text(&port["name"], "input.name")?.to_owned(), scalar);
            }
            let opcode = text(&operation["op"], "operation.op")?;
            if opcode == "result.return" {
                result = Some(json!({
                    "type_sha256": operation["inputs"][0]["type_sha256"],
                    "value": inputs["value"].json()?
                }));
                continue;
            }
            let output = object(&array(&operation["outputs"], "outputs")?[0], "output")?;
            let scalar = match opcode {
                "call.pure" => {
                    let callee = text(&operation["callee"], "operation.callee")?;
                    let callee_body = object(self.bodies[callee], "callee")?;
                    let nested = array(&callee_body["parameters"], "callee.parameters")?
                        .iter()
                        .map(|raw_parameter| {
                            let parameter = object(raw_parameter, "callee.parameter")?;
                            let name = text(&parameter["name"], "callee.parameter.name")?;
                            Ok(json!({
                                "name": name,
                                "type_sha256": parameter["type_sha256"],
                                "value": inputs[name].json()?
                            }))
                        })
                        .collect::<Result<Vec<_>>>()?;
                    Scalar::from_json(&self.run(callee, &nested, depth + 1)?["value"])?
                }
                "const.int" | "const.bool" => inputs["literal"].clone(),
                "arith.add" => Scalar::Integer(
                    inputs["left"]
                        .integer(id)?
                        .checked_add(inputs["right"].integer(id)?)
                        .ok_or_else(|| format!("{function}.{id}: checked integer overflow"))?,
                ),
                "arith.sub" => Scalar::Integer(
                    inputs["left"]
                        .integer(id)?
                        .checked_sub(inputs["right"].integer(id)?)
                        .ok_or_else(|| format!("{function}.{id}: checked integer overflow"))?,
                ),
                "arith.mul" => Scalar::Integer(
                    inputs["left"]
                        .integer(id)?
                        .checked_mul(inputs["right"].integer(id)?)
                        .ok_or_else(|| format!("{function}.{id}: checked integer overflow"))?,
                ),
                "cmp.eq" => Scalar::Bool(match (&inputs["left"], &inputs["right"]) {
                    (Scalar::Integer(left), Scalar::Integer(right)) => left == right,
                    (Scalar::Bool(left), Scalar::Bool(right)) => left == right,
                    _ => false,
                }),
                "cmp.lt" => {
                    Scalar::Bool(inputs["left"].integer(id)? < inputs["right"].integer(id)?)
                }
                "value.select" => {
                    if inputs["condition"].boolean(id)? {
                        inputs["if_true"].clone()
                    } else {
                        inputs["if_false"].clone()
                    }
                }
                _ => return Err(format!("unsupported linked opcode {opcode}")),
            };
            let type_id = text(&output["type_sha256"], "output.type_sha256")?;
            self.check_scalar(&scalar, type_id, &format!("{function}.{id}"))?;
            let output_bytes = self.semantic_width(type_id)?;
            frame_live_bytes += output_bytes;
            self.live_value_bytes += output_bytes;
            if self.live_value_bytes > self.max_live_value_bytes {
                return Err("resource:live_value_bytes_exceeded".to_owned());
            }
            available.insert(
                format!("{id}:{}", text(&output["name"], "output.name")?),
                scalar,
            );
        }
        self.live_value_bytes -= frame_live_bytes;
        result.ok_or_else(|| format!("{function}: body did not return"))
    }
}

pub fn validate_linked_execution_receipt_0_2(value: &Value, linked: Option<&Value>) -> Result<()> {
    let item = object(value, "$")?;
    let expected = [
        "schema",
        "linked_sha256",
        "entrypoint",
        "arguments",
        "status",
        "result",
        "trace",
        "effects",
        "read_only",
        "execution_sha256",
    ];
    if item.len() != expected.len() || expected.iter().any(|key| !item.contains_key(*key)) {
        return Err("$: invalid linked execution receipt keys".to_owned());
    }
    if item["schema"] != "ailig.linked-execution-receipt/0.2"
        || item["status"] != "succeeded"
        || item["read_only"] != true
        || !array(&item["effects"], "$.effects")?.is_empty()
        || array(&item["trace"], "$.trace")?.is_empty()
    {
        return Err("$.schema: invalid linked execution receipt".to_owned());
    }
    if let Some(linked) = linked {
        validate_linked_module_0_2(linked)?;
        if item["linked_sha256"] != linked["linked_sha256"]
            || !array(&linked["entrypoints"], "$.entrypoints")?.contains(&item["entrypoint"])
        {
            return Err("$.linked_sha256: receipt differs from linked module".to_owned());
        }
    }
    let declared = text(&item["execution_sha256"], "$.execution_sha256")?;
    let mut unsigned = item.clone();
    unsigned.remove("execution_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.execution_sha256: execution identity mismatch".to_owned());
    }
    Ok(())
}

pub fn execute_linked_module_0_2(
    linked: &Value,
    entrypoint: &str,
    arguments: &[Value],
) -> Result<Value> {
    execute_linked_module_limited_0_2(
        linked,
        entrypoint,
        arguments,
        ExecutionLimits {
            call_depth: 1024,
            operations: 10_000_000,
            trace_entries: 10_000_000,
            argument_bytes: 1_000_000_000,
            live_value_bytes: 1_000_000_000,
        },
    )
}

fn execute_linked_module_limited_0_2(
    linked: &Value,
    entrypoint: &str,
    arguments: &[Value],
    limits: ExecutionLimits,
) -> Result<Value> {
    validate_linked_module_0_2(linked)?;
    if !array(&linked["entrypoints"], "$.entrypoints")?
        .iter()
        .any(|value| value.as_str() == Some(entrypoint))
    {
        return Err("entrypoint is not exported by linked module".to_owned());
    }
    let interface = object(&linked["interface"], "$.interface")?;
    let mut descriptors = BTreeMap::new();
    for raw in array(&interface["types"], "$.interface.types")? {
        let descriptor = object(raw, "descriptor")?;
        descriptors.insert(
            text(&descriptor["type_sha256"], "type_sha256")?.to_owned(),
            object(&descriptor["type"], "type")?,
        );
    }
    let mut bodies = BTreeMap::new();
    for body in array(&linked["bodies"], "$.bodies")? {
        bodies.insert(text(&body["function"], "body.function")?.to_owned(), body);
    }
    let mut runtime = Runtime {
        bodies,
        descriptors,
        trace: Vec::new(),
        max_call_depth: limits.call_depth,
        max_operations: limits.operations,
        max_trace_entries: limits.trace_entries,
        max_argument_bytes: limits.argument_bytes,
        max_live_value_bytes: limits.live_value_bytes,
        operations: 0,
        live_value_bytes: 0,
    };
    let result = runtime.run(entrypoint, arguments, 1)?;
    let mut receipt = json!({
        "schema": "ailig.linked-execution-receipt/0.2",
        "linked_sha256": linked["linked_sha256"],
        "entrypoint": entrypoint,
        "arguments": arguments,
        "status": "succeeded",
        "result": result,
        "trace": runtime.trace,
        "effects": [],
        "read_only": true
    });
    let identity = canonical_hash(&receipt)?;
    receipt
        .as_object_mut()
        .expect("receipt object")
        .insert("execution_sha256".to_owned(), Value::String(identity));
    validate_linked_execution_receipt_0_2(&receipt, Some(linked))?;
    Ok(receipt)
}

pub fn validate_linked_execution_limits_0_2(value: &Value) -> Result<()> {
    let item = object(value, "$")?;
    let expected = [
        "schema",
        "max_call_depth",
        "max_operations",
        "max_trace_entries",
        "max_argument_bytes",
        "max_live_value_bytes",
        "read_only",
        "limits_sha256",
    ];
    if item.len() != expected.len() || expected.iter().any(|key| !item.contains_key(*key)) {
        return Err("$: invalid linked execution limit keys".to_owned());
    }
    if item["schema"] != "ailig.linked-execution-limits/0.2" || item["read_only"] != true {
        return Err("$.schema: unsupported linked execution limits".to_owned());
    }
    for (name, maximum) in [
        ("max_call_depth", 1024_u64),
        ("max_operations", 10_000_000),
        ("max_trace_entries", 10_000_000),
        ("max_argument_bytes", 1_000_000_000),
        ("max_live_value_bytes", 1_000_000_000),
    ] {
        let limit = item[name]
            .as_u64()
            .ok_or_else(|| format!("$.{name}: limit must be an integer"))?;
        if (limit == 0 && name != "max_argument_bytes") || limit > maximum {
            return Err(format!("$.{name}: limit is outside supported range"));
        }
    }
    let declared = text(&item["limits_sha256"], "$.limits_sha256")?;
    let mut unsigned = item.clone();
    unsigned.remove("limits_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.limits_sha256: limit identity mismatch".to_owned());
    }
    Ok(())
}

pub fn build_linked_execution_limits_0_2(
    max_call_depth: u64,
    max_operations: u64,
    max_trace_entries: u64,
    max_argument_bytes: u64,
    max_live_value_bytes: u64,
) -> Result<Value> {
    let mut limits = json!({
        "schema": "ailig.linked-execution-limits/0.2",
        "max_call_depth": max_call_depth,
        "max_operations": max_operations,
        "max_trace_entries": max_trace_entries,
        "max_argument_bytes": max_argument_bytes,
        "max_live_value_bytes": max_live_value_bytes,
        "read_only": true
    });
    let identity = canonical_hash(&limits)?;
    limits
        .as_object_mut()
        .expect("limits object")
        .insert("limits_sha256".to_owned(), Value::String(identity));
    validate_linked_execution_limits_0_2(&limits)?;
    Ok(limits)
}

pub fn validate_linked_execution_outcome_0_2(value: &Value) -> Result<()> {
    let item = object(value, "$")?;
    let expected = [
        "schema",
        "linked_sha256",
        "entrypoint",
        "arguments_sha256",
        "limits",
        "status",
        "receipt",
        "failure",
        "read_only",
        "outcome_sha256",
    ];
    if item.len() != expected.len() || expected.iter().any(|key| !item.contains_key(*key)) {
        return Err("$: invalid linked execution outcome keys".to_owned());
    }
    if item["schema"] != "ailig.linked-execution-outcome/0.2" || item["read_only"] != true {
        return Err("$.schema: unsupported linked execution outcome".to_owned());
    }
    validate_linked_execution_limits_0_2(&item["limits"])?;
    match text(&item["status"], "$.status")? {
        "succeeded" if item["receipt"].is_object() && item["failure"].is_null() => {}
        "failed" if item["receipt"].is_null() => {
            let failure = object(&item["failure"], "$.failure")?;
            if failure.len() != 2 || !failure.contains_key("phase") || !failure.contains_key("code")
            {
                return Err("$.failure: unsupported linked execution failure".to_owned());
            }
            let pair = (
                text(&failure["phase"], "$.failure.phase")?,
                text(&failure["code"], "$.failure.code")?,
            );
            if !matches!(
                pair,
                ("validation", "invalid_arguments")
                    | ("execution", "arithmetic_overflow")
                    | ("resource", "call_depth_exceeded")
                    | ("resource", "operation_budget_exceeded")
                    | ("resource", "trace_budget_exceeded")
                    | ("resource", "argument_bytes_exceeded")
                    | ("resource", "live_value_bytes_exceeded")
            ) {
                return Err("$.failure: unsupported linked execution failure".to_owned());
            }
        }
        _ => return Err("$.status: linked execution outcome shape mismatch".to_owned()),
    }
    let declared = text(&item["outcome_sha256"], "$.outcome_sha256")?;
    let mut unsigned = item.clone();
    unsigned.remove("outcome_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.outcome_sha256: outcome identity mismatch".to_owned());
    }
    Ok(())
}

pub fn execute_linked_module_outcome_0_2(
    linked: &Value,
    entrypoint: &str,
    arguments: &[Value],
    limits: &Value,
) -> Result<Value> {
    validate_linked_module_0_2(linked)?;
    validate_linked_execution_limits_0_2(limits)?;
    let max_call_depth = limits["max_call_depth"].as_u64().expect("validated limit");
    let max_operations = limits["max_operations"].as_u64().expect("validated limit");
    let max_trace_entries = limits["max_trace_entries"]
        .as_u64()
        .expect("validated limit");
    let max_argument_bytes = limits["max_argument_bytes"]
        .as_u64()
        .expect("validated limit");
    let max_live_value_bytes = limits["max_live_value_bytes"]
        .as_u64()
        .expect("validated limit");
    let execution = execute_linked_module_limited_0_2(
        linked,
        entrypoint,
        arguments,
        ExecutionLimits {
            call_depth: max_call_depth,
            operations: max_operations,
            trace_entries: max_trace_entries,
            argument_bytes: max_argument_bytes,
            live_value_bytes: max_live_value_bytes,
        },
    );
    let (status, receipt, failure) = match execution {
        Ok(receipt) => ("succeeded", receipt, Value::Null),
        Err(error) => {
            let (phase, code) = match error.as_str() {
                "resource:call_depth_exceeded" => ("resource", "call_depth_exceeded"),
                "resource:operation_budget_exceeded" => ("resource", "operation_budget_exceeded"),
                "resource:trace_budget_exceeded" => ("resource", "trace_budget_exceeded"),
                "resource:argument_bytes_exceeded" => ("resource", "argument_bytes_exceeded"),
                "resource:live_value_bytes_exceeded" => ("resource", "live_value_bytes_exceeded"),
                error if error.contains("checked integer overflow") => {
                    ("execution", "arithmetic_overflow")
                }
                _ => ("validation", "invalid_arguments"),
            };
            ("failed", Value::Null, json!({"phase": phase, "code": code}))
        }
    };
    let mut outcome = json!({
        "schema": "ailig.linked-execution-outcome/0.2",
        "linked_sha256": linked["linked_sha256"],
        "entrypoint": entrypoint,
        "arguments_sha256": canonical_hash(&Value::Array(arguments.to_vec()))?,
        "limits": limits,
        "status": status,
        "receipt": receipt,
        "failure": failure,
        "read_only": true
    });
    let identity = canonical_hash(&outcome)?;
    outcome
        .as_object_mut()
        .expect("outcome object")
        .insert("outcome_sha256".to_owned(), Value::String(identity));
    validate_linked_execution_outcome_0_2(&outcome)?;
    Ok(outcome)
}
