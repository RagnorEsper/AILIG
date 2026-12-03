//! Deterministic, effect-free interpreter for the typed AILIG 0.1 pure CIR.

use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

use crate::{
    Result, canonical_hash,
    cir::{Literal, Opcode, Operation, Port, PureModule, ValueType},
};

#[derive(Clone, Debug, Eq, PartialEq)]
struct RuntimeValue {
    value_type: ValueType,
    value: Literal,
}

impl RuntimeValue {
    fn integer(&self, operation: &str) -> Result<i64> {
        match self.value {
            Literal::Integer(value) => Ok(value),
            Literal::Bool(_) => Err(format!("{operation}: expected integer value")),
        }
    }

    fn boolean(&self, operation: &str) -> Result<bool> {
        match self.value {
            Literal::Bool(value) => Ok(value),
            Literal::Integer(_) => Err(format!("{operation}: expected bool value")),
        }
    }
}

struct PureInterpreter<'a> {
    operations: &'a BTreeMap<String, Operation>,
    cache: BTreeMap<String, BTreeMap<String, RuntimeValue>>,
    visiting: BTreeSet<String>,
    trace: Vec<String>,
}

impl<'a> PureInterpreter<'a> {
    fn checked_integer(value: i64, value_type: ValueType, operation: &str) -> Result<i64> {
        match value_type {
            ValueType::I32 if i32::try_from(value).is_err() => {
                Err(format!("{operation}: i32 overflow: {value}"))
            }
            ValueType::I32 | ValueType::I64 => Ok(value),
            ValueType::Bool => Err(format!("{operation}: unsupported integer type bool")),
        }
    }

    fn resolve_port(&mut self, port: &Port, consumer: &str) -> Result<RuntimeValue> {
        if let Some(source) = &port.source {
            let outputs = self.evaluate(source)?;
            let value = outputs
                .get(&port.name)
                .ok_or_else(|| format!("{consumer}: source {source} has no output {}", port.name))?
                .clone();
            if value.value_type != port.value_type {
                return Err(format!(
                    "{consumer}: source type differs from declared type"
                ));
            }
            return Ok(value);
        }
        let value = port
            .literal
            .clone()
            .ok_or_else(|| format!("{consumer}: input {} has no source or literal", port.name))?;
        if matches!(
            (&port.value_type, &value),
            (ValueType::Bool, Literal::Integer(_))
                | (ValueType::I32 | ValueType::I64, Literal::Bool(_))
        ) {
            return Err(format!(
                "{consumer}: literal type differs from declared type"
            ));
        }
        if let Literal::Integer(integer) = value {
            return Ok(RuntimeValue {
                value_type: port.value_type,
                value: Literal::Integer(Self::checked_integer(integer, port.value_type, consumer)?),
            });
        }
        Ok(RuntimeValue {
            value_type: port.value_type,
            value,
        })
    }

    fn evaluate(&mut self, operation_id: &str) -> Result<BTreeMap<String, RuntimeValue>> {
        if let Some(outputs) = self.cache.get(operation_id) {
            return Ok(outputs.clone());
        }
        if !self.visiting.insert(operation_id.to_owned()) {
            return Err(format!("{operation_id}: dependency cycle detected"));
        }
        let computed = (|| {
            let operation = self
                .operations
                .get(operation_id)
                .ok_or_else(|| format!("{operation_id}: unknown operation"))?;
            let mut outputs = BTreeMap::new();
            match &operation.opcode {
                Opcode::ConstInt | Opcode::ConstBool => {
                    let output = &operation.outputs[0];
                    outputs.insert(
                        output.name.clone(),
                        self.resolve_port(output, operation_id)?,
                    );
                }
                Opcode::Add | Opcode::Subtract | Opcode::Multiply => {
                    let left = self.resolve_port(&operation.inputs[0], operation_id)?;
                    let right = self.resolve_port(&operation.inputs[1], operation_id)?;
                    let output = &operation.outputs[0];
                    if left.value_type != right.value_type || left.value_type != output.value_type {
                        return Err(format!(
                            "{operation_id}: {} types differ",
                            operation.opcode.as_str()
                        ));
                    }
                    let left_integer = left.integer(operation_id)?;
                    let right_integer = right.integer(operation_id)?;
                    let calculated = match &operation.opcode {
                        Opcode::Add => left_integer.checked_add(right_integer),
                        Opcode::Subtract => left_integer.checked_sub(right_integer),
                        Opcode::Multiply => left_integer.checked_mul(right_integer),
                        _ => unreachable!(),
                    }
                    .ok_or_else(|| {
                        format!("{operation_id}: {} overflow", output.value_type.as_str())
                    })?;
                    outputs.insert(
                        output.name.clone(),
                        RuntimeValue {
                            value_type: output.value_type,
                            value: Literal::Integer(Self::checked_integer(
                                calculated,
                                output.value_type,
                                operation_id,
                            )?),
                        },
                    );
                }
                Opcode::Equal | Opcode::LessThan => {
                    let left = self.resolve_port(&operation.inputs[0], operation_id)?;
                    let right = self.resolve_port(&operation.inputs[1], operation_id)?;
                    if left.value_type != right.value_type
                        || !matches!(left.value_type, ValueType::I32 | ValueType::I64)
                    {
                        return Err(format!(
                            "{operation_id}: {} types differ",
                            operation.opcode.as_str()
                        ));
                    }
                    let left_integer = left.integer(operation_id)?;
                    let right_integer = right.integer(operation_id)?;
                    let compared = if operation.opcode == Opcode::Equal {
                        left_integer == right_integer
                    } else {
                        left_integer < right_integer
                    };
                    outputs.insert(
                        operation.outputs[0].name.clone(),
                        RuntimeValue {
                            value_type: ValueType::Bool,
                            value: Literal::Bool(compared),
                        },
                    );
                }
                Opcode::Select => {
                    let condition = self.resolve_port(&operation.inputs[0], operation_id)?;
                    let when_true = self.resolve_port(&operation.inputs[1], operation_id)?;
                    let when_false = self.resolve_port(&operation.inputs[2], operation_id)?;
                    let output = &operation.outputs[0];
                    if condition.value_type != ValueType::Bool
                        || when_true.value_type != when_false.value_type
                        || when_true.value_type != output.value_type
                    {
                        return Err(format!("{operation_id}: value.select types differ"));
                    }
                    let selected = if condition.boolean(operation_id)? {
                        when_true
                    } else {
                        when_false
                    };
                    outputs.insert(output.name.clone(), selected);
                }
                Opcode::Return => {
                    let returned = self.resolve_port(&operation.inputs[0], operation_id)?;
                    outputs.insert("$return".to_owned(), returned);
                }
                Opcode::CallPure => {
                    return Err(format!(
                        "{operation_id}: call.pure requires multi-function execution"
                    ));
                }
                Opcode::Unsupported(opcode) => {
                    return Err(format!(
                        "{operation_id}: operation {opcode} is not executable in pure 0.1"
                    ));
                }
            }
            Ok(outputs)
        })();
        self.visiting.remove(operation_id);
        let outputs = computed?;
        self.cache.insert(operation_id.to_owned(), outputs.clone());
        self.trace.push(operation_id.to_owned());
        Ok(outputs)
    }
}

pub(crate) fn execute_typed(
    typed: &PureModule,
    module_hash: &str,
    requested_entrypoint: Option<&str>,
) -> Result<Value> {
    let entrypoint = if let Some(entrypoint) = requested_entrypoint {
        entrypoint
    } else if typed.entrypoints.len() == 1 {
        &typed.entrypoints[0]
    } else {
        return Err(format!(
            "{}: entrypoint is required when the module declares multiple entries",
            typed.id
        ));
    };
    if !typed.entrypoints.iter().any(|entry| entry == entrypoint) {
        return Err(format!("{entrypoint}: is not a declared entrypoint"));
    }
    let selected = typed
        .operations
        .get(entrypoint)
        .ok_or_else(|| format!("{entrypoint}: unknown operation"))?;
    if selected.opcode != Opcode::Return {
        return Err(format!("{entrypoint}: entrypoint must use result.return"));
    }

    let mut interpreter = PureInterpreter {
        operations: &typed.operations,
        cache: BTreeMap::new(),
        visiting: BTreeSet::new(),
        trace: Vec::new(),
    };
    let outputs = interpreter.evaluate(entrypoint)?;
    let returned = outputs
        .get("$return")
        .ok_or_else(|| format!("{entrypoint}: missing return value"))?;
    Ok(json!({
        "schema": "ailig.execution/0.1",
        "module": typed.id,
        "module_hash": module_hash,
        "entrypoint": entrypoint,
        "result": {
            "type": returned.value_type.as_str(),
            "value": match returned.value {
                Literal::Integer(value) => Value::from(value),
                Literal::Bool(value) => Value::from(value),
            },
        },
        "trace": interpreter.trace,
        "effects": [],
    }))
}

pub(crate) fn execute_module(value: &Value, requested_entrypoint: Option<&str>) -> Result<Value> {
    let typed = PureModule::from_json(value)?;
    let module_hash = canonical_hash(value)?;
    execute_typed(&typed, &module_hash, requested_entrypoint)
}
