//! CIR 0.1 codec for the format-neutral semantic representation.

use serde_json::{Map, Value, json};
use std::collections::BTreeMap;

use crate::{
    Result, array, member, object, semantic_ir::SemanticModule, string, validate_module_impl,
};

// Transitional compatibility for internal callers. New code should name the
// format-neutral type directly.
pub(crate) type PureModule = SemanticModule;
pub(crate) use crate::semantic_ir::{Literal, Opcode, Operation, Port, ValueType};

impl ValueType {
    fn parse_cir_0_1(text: &str, path: &str) -> Result<Self> {
        match text {
            "i32" => Ok(Self::I32),
            "i64" => Ok(Self::I64),
            "bool" => Ok(Self::Bool),
            _ => Err(format!("{path}: type {text} is not executable in pure 0.1")),
        }
    }
}

impl Port {
    fn from_cir_0_1(value: &Value, path: &str) -> Result<Self> {
        let port = object(value, path)?;
        let name = string(member(port, "name", path)?, &format!("{path}.name"))?.to_owned();
        let value_type_text = string(member(port, "type", path)?, &format!("{path}.type"))?;
        let value_type = ValueType::parse_cir_0_1(value_type_text, &format!("{path}.type"))?;
        let source = port
            .get("from")
            .map(|value| string(value, &format!("{path}.from")).map(str::to_owned))
            .transpose()?;
        let literal = port
            .get("value")
            .map(|value| match value_type {
                ValueType::I32 | ValueType::I64 => value
                    .as_i64()
                    .map(Literal::Integer)
                    .ok_or_else(|| format!("{path}.value: expected integer")),
                ValueType::Bool => value
                    .as_bool()
                    .map(Literal::Bool)
                    .ok_or_else(|| format!("{path}.value: expected bool")),
            })
            .transpose()?;
        Ok(Self {
            name,
            value_type,
            source,
            literal,
        })
    }

    fn to_cir_0_1(&self) -> Value {
        let mut value = json!({"name": self.name, "type": self.value_type.as_str()});
        if let Some(source) = &self.source {
            value["from"] = Value::from(source.clone());
        }
        if let Some(literal) = &self.literal {
            value["value"] = match literal {
                Literal::Integer(value) => Value::from(*value),
                Literal::Bool(value) => Value::from(*value),
            };
        }
        value
    }
}

impl Operation {
    fn from_cir_0_1(value: &Value, index: usize) -> Result<Self> {
        let path = format!("$.operations[{index}]");
        let operation = object(value, &path)?;
        let id = string(member(operation, "id", &path)?, &format!("{path}.id"))?.to_owned();
        let opcode = Opcode::parse(string(
            member(operation, "op", &path)?,
            &format!("{path}.op"),
        )?);
        let inputs = Self::parse_ports(operation, "inputs", &path)?;
        let outputs = Self::parse_ports(operation, "outputs", &path)?;
        Ok(Self {
            id,
            opcode,
            inputs,
            outputs,
            callee: None,
        })
    }

    fn parse_ports(operation: &Map<String, Value>, key: &str, path: &str) -> Result<Vec<Port>> {
        array(
            member(operation, key, path)?,
            &format!("{path}.{key}"),
            false,
        )?
        .iter()
        .enumerate()
        .map(|(index, value)| Port::from_cir_0_1(value, &format!("{path}.{key}[{index}]")))
        .collect()
    }
}

pub(crate) fn decode_0_1(value: &Value) -> Result<SemanticModule> {
    validate_module_impl(value)?;
    let module = object(value, "$")?;
    let id = string(member(module, "module", "$")?, "$.module")?.to_owned();
    let profile = string(member(module, "profile", "$")?, "$.profile")?;
    if profile != "pure" {
        return Err(format!("{id}: typed pure CIR requires profile pure"));
    }
    let entrypoints = array(member(module, "entrypoints", "$")?, "$.entrypoints", true)?
        .iter()
        .enumerate()
        .map(|(index, value)| string(value, &format!("$.entrypoints[{index}]")).map(str::to_owned))
        .collect::<Result<Vec<_>>>()?;
    let mut operations = BTreeMap::new();
    let mut operation_order = Vec::new();
    for (index, value) in array(member(module, "operations", "$")?, "$.operations", true)?
        .iter()
        .enumerate()
    {
        let operation = Operation::from_cir_0_1(value, index)?;
        operation_order.push(operation.id.clone());
        operations.insert(operation.id.clone(), operation);
    }
    let semantic = SemanticModule {
        id,
        entrypoints,
        operation_order,
        operations,
    };
    semantic.validate()?;
    Ok(semantic)
}

pub(crate) fn encode_0_1(module: &SemanticModule, source_name: &str) -> Value {
    let operations = module
        .operation_order
        .iter()
        .map(|id| {
            let operation = &module.operations[id];
            json!({
                "id": operation.id,
                "op": operation.opcode.as_str(),
                "inputs": operation.inputs.iter().map(Port::to_cir_0_1).collect::<Vec<_>>(),
                "outputs": operation.outputs.iter().map(Port::to_cir_0_1).collect::<Vec<_>>(),
                "effects": [],
                "contracts": [],
            })
        })
        .collect::<Vec<_>>();
    json!({
        "schema": "ailig.module/0.1",
        "module": module.id,
        "profile": "pure",
        "capabilities": [],
        "operations": operations,
        "entrypoints": module.entrypoints,
        "provenance": {
            "author": "CDBOS AILIG-G bootstrap",
            "license": "Apache-2.0",
            "source": source_name,
        },
    })
}

impl SemanticModule {
    pub fn from_json(value: &Value) -> Result<Self> {
        decode_0_1(value)
    }

    pub fn to_json(&self, source_name: &str) -> Value {
        encode_0_1(self, source_name)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::compile_g;

    #[test]
    fn cir_0_1_round_trip_preserves_the_semantic_module() {
        let source = "ailig 0.1\nmodule tests.typed\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n";
        let json = compile_g(source, "typed-test").unwrap();
        let module = decode_0_1(&json).unwrap();
        assert_eq!(module.id, "tests.typed");
        assert_eq!(
            module.operation_order,
            ["left", "right", "answer", "return"]
        );
        assert_eq!(module.operations["answer"].opcode, Opcode::Add);
        assert_eq!(
            module.operations["left"].outputs[0].literal,
            Some(Literal::Integer(20))
        );
        assert_eq!(encode_0_1(&module, "typed-test"), json);
    }

    #[test]
    fn rejects_effectful_module_from_pure_projection() {
        let value: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/http_service.module.json"
        ))
        .unwrap();
        assert!(decode_0_1(&value).is_err());
    }
}
