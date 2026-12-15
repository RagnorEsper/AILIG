//! Format-neutral semantic representation of the executable AILIG subset.
//!
//! This module deliberately contains no JSON, CIR version, schema field, or
//! source-map convention. Versioned CIR codecs depend on this module; the
//! semantic layer never depends on a codec.

use std::collections::{BTreeMap, BTreeSet};

use serde::Deserialize;
use serde_json::Value;

use crate::Result;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ValueType {
    I32,
    I64,
    Bool,
}

impl ValueType {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::I32 => "i32",
            Self::I64 => "i64",
            Self::Bool => "bool",
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Literal {
    Integer(i64),
    Bool(bool),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Port {
    pub name: String,
    pub value_type: ValueType,
    pub source: Option<String>,
    pub literal: Option<Literal>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Opcode {
    ConstInt,
    ConstBool,
    Add,
    Subtract,
    Multiply,
    Equal,
    LessThan,
    Select,
    CallPure,
    Return,
    Unsupported(String),
}

impl Opcode {
    pub fn parse(text: &str) -> Self {
        match text {
            "const.int" => Self::ConstInt,
            "const.bool" => Self::ConstBool,
            "arith.add" => Self::Add,
            "arith.sub" => Self::Subtract,
            "arith.mul" => Self::Multiply,
            "cmp.eq" => Self::Equal,
            "cmp.lt" => Self::LessThan,
            "value.select" => Self::Select,
            "call.pure" => Self::CallPure,
            "result.return" => Self::Return,
            other => Self::Unsupported(other.to_owned()),
        }
    }

    pub fn as_str(&self) -> &str {
        match self {
            Self::ConstInt => "const.int",
            Self::ConstBool => "const.bool",
            Self::Add => "arith.add",
            Self::Subtract => "arith.sub",
            Self::Multiply => "arith.mul",
            Self::Equal => "cmp.eq",
            Self::LessThan => "cmp.lt",
            Self::Select => "value.select",
            Self::CallPure => "call.pure",
            Self::Return => "result.return",
            Self::Unsupported(text) => text,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Operation {
    pub id: String,
    pub opcode: Opcode,
    pub inputs: Vec<Port>,
    pub outputs: Vec<Port>,
    pub callee: Option<String>,
}

fn validate_operation_signature(operation: &Operation) -> Result<()> {
    let id = &operation.id;
    match operation.opcode {
        Opcode::ConstInt => {
            if !operation.inputs.is_empty()
                || operation.outputs.len() != 1
                || !matches!(
                    operation.outputs[0].value_type,
                    ValueType::I32 | ValueType::I64
                )
                || !matches!(operation.outputs[0].literal, Some(Literal::Integer(_)))
            {
                return Err(format!("{id}: invalid const.int signature"));
            }
        }
        Opcode::ConstBool => {
            if !operation.inputs.is_empty()
                || operation.outputs.len() != 1
                || operation.outputs[0].value_type != ValueType::Bool
                || !matches!(operation.outputs[0].literal, Some(Literal::Bool(_)))
            {
                return Err(format!("{id}: invalid const.bool signature"));
            }
        }
        Opcode::Add | Opcode::Subtract | Opcode::Multiply => {
            if operation.inputs.len() != 2
                || operation.outputs.len() != 1
                || !matches!(
                    operation.outputs[0].value_type,
                    ValueType::I32 | ValueType::I64
                )
                || operation
                    .inputs
                    .iter()
                    .any(|input| input.value_type != operation.outputs[0].value_type)
            {
                return Err(format!("{id}: invalid arithmetic signature"));
            }
        }
        Opcode::Equal | Opcode::LessThan => {
            if operation.inputs.len() != 2
                || operation.outputs.len() != 1
                || operation.outputs[0].value_type != ValueType::Bool
                || !matches!(
                    operation.inputs[0].value_type,
                    ValueType::I32 | ValueType::I64
                )
                || operation.inputs[1].value_type != operation.inputs[0].value_type
            {
                return Err(format!("{id}: invalid comparison signature"));
            }
        }
        Opcode::Select => {
            if operation.inputs.len() != 3
                || operation.outputs.len() != 1
                || operation.inputs[0].value_type != ValueType::Bool
                || operation.inputs[1].value_type != operation.inputs[2].value_type
                || operation.outputs[0].value_type != operation.inputs[1].value_type
            {
                return Err(format!("{id}: invalid value.select signature"));
            }
        }
        Opcode::CallPure => {
            if operation.callee.is_none()
                || operation.outputs.len() != 1
                || operation.outputs[0].literal.is_some()
            {
                return Err(format!("{id}: invalid call.pure signature"));
            }
        }
        Opcode::Return => {
            if operation.inputs.len() != 1 || !operation.outputs.is_empty() {
                return Err(format!("{id}: invalid result.return signature"));
            }
        }
        Opcode::Unsupported(ref opcode) => {
            return Err(format!("{id}: unsupported semantic opcode {opcode}"));
        }
    }
    Ok(())
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SemanticModule {
    pub id: String,
    pub entrypoints: Vec<String>,
    pub operation_order: Vec<String>,
    pub operations: BTreeMap<String, Operation>,
}

impl SemanticModule {
    /// Checks format-independent invariants before execution or emission.
    pub fn validate(&self) -> Result<()> {
        if self.id.is_empty() {
            return Err("semantic module id must not be empty".to_owned());
        }
        if self.operation_order.len() != self.operations.len() {
            return Err(
                "semantic operation order must cover every operation exactly once".to_owned(),
            );
        }
        let mut listed = BTreeSet::new();
        for id in &self.operation_order {
            if !listed.insert(id) {
                return Err(format!("semantic operation order contains duplicate {id}"));
            }
            let operation = self
                .operations
                .get(id)
                .ok_or_else(|| format!("semantic operation order references missing {id}"))?;
            if operation.opcode == Opcode::CallPure {
                return Err("call.pure requires a semantic function module".to_owned());
            }
            if operation.id != *id {
                return Err(format!("semantic operation key {id} does not match its id"));
            }
            for input in &operation.inputs {
                if input.source.is_some() && input.literal.is_some() {
                    return Err(format!(
                        "{id}: input {} cannot have both source and literal",
                        input.name
                    ));
                }
                if let Some(source) = &input.source
                    && !self.operations.contains_key(source)
                {
                    return Err(format!("{id}: source {source} does not exist"));
                }
            }
            for output in &operation.outputs {
                if output.source.is_some() {
                    return Err(format!(
                        "{id}: output {} cannot contain a source",
                        output.name
                    ));
                }
            }
            validate_operation_signature(operation)?;
        }

        fn visit(
            id: &str,
            operations: &BTreeMap<String, Operation>,
            visiting: &mut BTreeSet<String>,
            visited: &mut BTreeSet<String>,
        ) -> Result<()> {
            if visiting.contains(id) {
                return Err("semantic dependency graph must be acyclic".to_owned());
            }
            if visited.contains(id) {
                return Ok(());
            }
            visiting.insert(id.to_owned());
            let operation = operations
                .get(id)
                .ok_or_else(|| format!("semantic dependency references missing {id}"))?;
            for source in operation
                .inputs
                .iter()
                .filter_map(|input| input.source.as_deref())
            {
                visit(source, operations, visiting, visited)?;
            }
            visiting.remove(id);
            visited.insert(id.to_owned());
            Ok(())
        }

        let mut visiting = BTreeSet::new();
        let mut visited = BTreeSet::new();
        for id in &self.operation_order {
            visit(id, &self.operations, &mut visiting, &mut visited)?;
        }
        for entrypoint in &self.entrypoints {
            if !self.operations.contains_key(entrypoint) {
                return Err(format!("semantic entrypoint {entrypoint} does not exist"));
            }
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SemanticParameter {
    pub name: String,
    pub value_type: ValueType,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SemanticFunction {
    pub name: String,
    pub exported: bool,
    pub parameters: Vec<SemanticParameter>,
    pub result_type: ValueType,
    pub operation_order: Vec<String>,
    pub operations: BTreeMap<String, Operation>,
}

impl SemanticFunction {
    pub fn validate(&self) -> Result<()> {
        if self.name.is_empty() {
            return Err("semantic function name must not be empty".to_owned());
        }
        let parameter_names: Vec<_> = self.parameters.iter().map(|p| p.name.as_str()).collect();
        if parameter_names.windows(2).any(|pair| pair[0] >= pair[1]) {
            return Err(format!(
                "{}: parameters must be uniquely sorted by name",
                self.name
            ));
        }
        if self.operation_order.len() != self.operations.len() {
            return Err(format!(
                "{}: operation order must cover every operation exactly once",
                self.name
            ));
        }
        let parameter_set: BTreeSet<_> = parameter_names.iter().copied().collect();
        let mut available: BTreeMap<String, ValueType> = self
            .parameters
            .iter()
            .map(|parameter| (format!("param:{}", parameter.name), parameter.value_type))
            .collect();
        let mut seen = BTreeSet::new();
        let mut returns = 0;
        for (position, id) in self.operation_order.iter().enumerate() {
            if !seen.insert(id) {
                return Err(format!("{}: duplicate operation {id}", self.name));
            }
            if parameter_set.contains(id.as_str()) {
                return Err(format!(
                    "{}: operation {id} collides with a parameter",
                    self.name
                ));
            }
            let operation = self
                .operations
                .get(id)
                .ok_or_else(|| format!("{}: missing operation {id}", self.name))?;
            if operation.id != *id {
                return Err(format!("{}: operation key/id mismatch for {id}", self.name));
            }
            for input in &operation.inputs {
                if input.source.is_some() && input.literal.is_some() {
                    return Err(format!(
                        "{id}: input {} cannot have both source and literal",
                        input.name
                    ));
                }
                if input.source.is_none() {
                    return Err(format!("{id}: input {} requires a source", input.name));
                }
                if let Some(source) = &input.source {
                    let reference = if source.starts_with("param:") {
                        source.clone()
                    } else {
                        format!("{source}:value")
                    };
                    let source_type = available.get(&reference).ok_or_else(|| {
                        format!("{id}: source {source} is outside function scope")
                    })?;
                    if *source_type != input.value_type {
                        return Err(format!("{id}: source {source} has incompatible type"));
                    }
                }
            }
            for output in &operation.outputs {
                if output.source.is_some() {
                    return Err(format!(
                        "{id}: output {} cannot contain a source",
                        output.name
                    ));
                }
            }
            validate_operation_signature(operation)?;
            if operation.opcode == Opcode::Return {
                returns += 1;
                if position + 1 != self.operation_order.len() {
                    return Err(format!("{}: return must be terminal", self.name));
                }
                if operation.inputs[0].value_type != self.result_type {
                    return Err(format!("{}: return type does not match result", self.name));
                }
            } else if let Some(output) = operation.outputs.first() {
                let origin = format!("{id}:value");
                if available.contains_key(&origin) {
                    return Err(format!("{}: duplicate value origin {origin}", self.name));
                }
                available.insert(origin, output.value_type);
            }
        }
        if returns != 1 {
            return Err(format!(
                "{}: function must contain exactly one return",
                self.name
            ));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SemanticFunctionModule {
    pub id: String,
    pub function_order: Vec<String>,
    pub functions: BTreeMap<String, SemanticFunction>,
}

impl SemanticFunctionModule {
    pub fn validate(&self) -> Result<()> {
        if self.id.is_empty() || self.functions.is_empty() {
            return Err("semantic function module must have id and functions".to_owned());
        }
        if self.function_order.len() != self.functions.len()
            || self
                .function_order
                .windows(2)
                .any(|pair| pair[0] >= pair[1])
        {
            return Err("semantic functions must be uniquely sorted by name".to_owned());
        }
        if !self.functions.values().any(|function| function.exported) {
            return Err("semantic function module needs at least one export".to_owned());
        }
        let mut edges = BTreeMap::<String, BTreeSet<String>>::new();
        for name in &self.function_order {
            let function = self
                .functions
                .get(name)
                .ok_or_else(|| format!("semantic function order references missing {name}"))?;
            if function.name != *name {
                return Err(format!(
                    "semantic function key {name} does not match its name"
                ));
            }
            function.validate()?;
            let mut targets = BTreeSet::new();
            for operation in function.operations.values() {
                if operation.opcode != Opcode::CallPure {
                    if operation.callee.is_some() {
                        return Err(format!(
                            "{}.{}: callee is only valid for call.pure",
                            function.name, operation.id
                        ));
                    }
                    continue;
                }
                let callee_name = operation.callee.as_ref().expect("validated callee");
                let callee = self.functions.get(callee_name).ok_or_else(|| {
                    format!(
                        "{}.{}: unknown callee {callee_name}",
                        function.name, operation.id
                    )
                })?;
                let input_signature = operation
                    .inputs
                    .iter()
                    .map(|port| (port.name.as_str(), port.value_type))
                    .collect::<Vec<_>>();
                let callee_signature = callee
                    .parameters
                    .iter()
                    .map(|parameter| (parameter.name.as_str(), parameter.value_type))
                    .collect::<Vec<_>>();
                if input_signature != callee_signature {
                    return Err(format!(
                        "{}.{}: arguments differ from callee signature",
                        function.name, operation.id
                    ));
                }
                if operation.outputs[0].value_type != callee.result_type {
                    return Err(format!(
                        "{}.{}: result differs from callee signature",
                        function.name, operation.id
                    ));
                }
                targets.insert(callee_name.clone());
            }
            edges.insert(name.clone(), targets);
        }
        fn visit(
            name: &str,
            edges: &BTreeMap<String, BTreeSet<String>>,
            visiting: &mut BTreeSet<String>,
            visited: &mut BTreeSet<String>,
        ) -> Result<()> {
            if visiting.contains(name) {
                return Err("pure call graph must be acyclic".to_owned());
            }
            if visited.contains(name) {
                return Ok(());
            }
            visiting.insert(name.to_owned());
            for target in &edges[name] {
                visit(target, edges, visiting, visited)?;
            }
            visiting.remove(name);
            visited.insert(name.to_owned());
            Ok(())
        }
        let mut visiting = BTreeSet::new();
        let mut visited = BTreeSet::new();
        for name in &self.function_order {
            visit(name, &edges, &mut visiting, &mut visited)?;
        }
        Ok(())
    }
}

#[derive(Deserialize)]
struct PortDto {
    name: String,
    #[serde(rename = "type")]
    value_type: String,
    source: Option<String>,
    literal: Option<Value>,
}

#[derive(Deserialize)]
struct OperationDto {
    id: String,
    op: String,
    inputs: Vec<PortDto>,
    outputs: Vec<PortDto>,
    callee: Option<String>,
}

#[derive(Deserialize)]
struct ParameterDto {
    name: String,
    #[serde(rename = "type")]
    value_type: String,
}

#[derive(Deserialize)]
struct FunctionDto {
    name: String,
    export: bool,
    parameters: Vec<ParameterDto>,
    result: String,
    operations: Vec<OperationDto>,
}

#[derive(Deserialize)]
struct FunctionModuleDto {
    module: String,
    functions: Vec<FunctionDto>,
}

fn decode_type(value: &str) -> Result<ValueType> {
    match value {
        "i32" => Ok(ValueType::I32),
        "i64" => Ok(ValueType::I64),
        "bool" => Ok(ValueType::Bool),
        other => Err(format!("unsupported semantic type {other}")),
    }
}

fn decode_port(value: PortDto) -> Result<Port> {
    let literal = match value.literal {
        Some(Value::Bool(value)) => Some(Literal::Bool(value)),
        Some(Value::Number(value)) => Some(Literal::Integer(
            value
                .as_i64()
                .ok_or("semantic integer literal must fit i64")?,
        )),
        Some(_) => return Err("semantic literal must be bool or integer".to_owned()),
        None => None,
    };
    Ok(Port {
        name: value.name,
        value_type: decode_type(&value.value_type)?,
        source: value.source,
        literal,
    })
}

/// Decodes the version-neutral interchange form used by conformance tools.
pub fn decode_semantic_function_module(value: &Value) -> Result<SemanticFunctionModule> {
    let dto: FunctionModuleDto =
        serde_json::from_value(value.clone()).map_err(|error| error.to_string())?;
    let mut functions = BTreeMap::new();
    let mut function_order = Vec::new();
    for function in dto.functions {
        let name = function.name;
        function_order.push(name.clone());
        let mut operations = BTreeMap::new();
        let mut operation_order = Vec::new();
        for operation in function.operations {
            let id = operation.id;
            operation_order.push(id.clone());
            operations.insert(
                id.clone(),
                Operation {
                    id,
                    opcode: Opcode::parse(&operation.op),
                    inputs: operation
                        .inputs
                        .into_iter()
                        .map(decode_port)
                        .collect::<Result<Vec<_>>>()?,
                    outputs: operation
                        .outputs
                        .into_iter()
                        .map(decode_port)
                        .collect::<Result<Vec<_>>>()?,
                    callee: operation.callee,
                },
            );
        }
        functions.insert(
            name.clone(),
            SemanticFunction {
                name,
                exported: function.export,
                parameters: function
                    .parameters
                    .into_iter()
                    .map(|parameter| {
                        Ok(SemanticParameter {
                            name: parameter.name,
                            value_type: decode_type(&parameter.value_type)?,
                        })
                    })
                    .collect::<Result<Vec<_>>>()?,
                result_type: decode_type(&function.result)?,
                operation_order,
                operations,
            },
        );
    }
    let module = SemanticFunctionModule {
        id: dto.module,
        function_order,
        functions,
    };
    module.validate()?;
    Ok(module)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn identity(name: &str, exported: bool, parameter: &str) -> SemanticFunction {
        SemanticFunction {
            name: name.to_owned(),
            exported,
            parameters: vec![SemanticParameter {
                name: parameter.to_owned(),
                value_type: ValueType::I32,
            }],
            result_type: ValueType::I32,
            operation_order: vec!["value".to_owned(), "return".to_owned()],
            operations: BTreeMap::from([
                (
                    "value".to_owned(),
                    Operation {
                        id: "value".to_owned(),
                        opcode: Opcode::Add,
                        inputs: vec![
                            Port {
                                name: "left".to_owned(),
                                value_type: ValueType::I32,
                                source: Some(format!("param:{parameter}")),
                                literal: None,
                            },
                            Port {
                                name: "right".to_owned(),
                                value_type: ValueType::I32,
                                source: Some(format!("param:{parameter}")),
                                literal: None,
                            },
                        ],
                        outputs: vec![Port {
                            name: "value".to_owned(),
                            value_type: ValueType::I32,
                            source: None,
                            literal: None,
                        }],
                        callee: None,
                    },
                ),
                (
                    "return".to_owned(),
                    Operation {
                        id: "return".to_owned(),
                        opcode: Opcode::Return,
                        inputs: vec![Port {
                            name: "value".to_owned(),
                            value_type: ValueType::I32,
                            source: Some("value".to_owned()),
                            literal: None,
                        }],
                        outputs: Vec::new(),
                        callee: None,
                    },
                ),
            ]),
        }
    }

    #[test]
    fn validates_without_any_cir_document_or_textual_dependency_order() {
        let module = SemanticModule {
            id: "tests.semantic-only".to_owned(),
            entrypoints: vec!["return".to_owned()],
            operation_order: vec!["return".to_owned(), "answer".to_owned()],
            operations: BTreeMap::from([
                (
                    "answer".to_owned(),
                    Operation {
                        id: "answer".to_owned(),
                        opcode: Opcode::ConstInt,
                        inputs: Vec::new(),
                        outputs: vec![Port {
                            name: "answer".to_owned(),
                            value_type: ValueType::I32,
                            source: None,
                            literal: Some(Literal::Integer(42)),
                        }],
                        callee: None,
                    },
                ),
                (
                    "return".to_owned(),
                    Operation {
                        id: "return".to_owned(),
                        opcode: Opcode::Return,
                        inputs: vec![Port {
                            name: "answer".to_owned(),
                            value_type: ValueType::I32,
                            source: Some("answer".to_owned()),
                            literal: None,
                        }],
                        outputs: Vec::new(),
                        callee: None,
                    },
                ),
            ]),
        };
        module.validate().expect("format-neutral dependency graph");
    }

    #[test]
    fn semantic_module_rejects_dependency_cycles() {
        let module = SemanticModule {
            id: "tests.semantic-cycle".to_owned(),
            entrypoints: vec!["left".to_owned()],
            operation_order: vec!["left".to_owned(), "right".to_owned()],
            operations: BTreeMap::from([
                (
                    "left".to_owned(),
                    Operation {
                        id: "left".to_owned(),
                        opcode: Opcode::Add,
                        inputs: vec![
                            Port {
                                name: "value".to_owned(),
                                value_type: ValueType::I32,
                                source: Some("right".to_owned()),
                                literal: None,
                            },
                            Port {
                                name: "seed".to_owned(),
                                value_type: ValueType::I32,
                                source: None,
                                literal: Some(Literal::Integer(1)),
                            },
                        ],
                        outputs: vec![Port {
                            name: "value".to_owned(),
                            value_type: ValueType::I32,
                            source: None,
                            literal: None,
                        }],
                        callee: None,
                    },
                ),
                (
                    "right".to_owned(),
                    Operation {
                        id: "right".to_owned(),
                        opcode: Opcode::Add,
                        inputs: vec![
                            Port {
                                name: "value".to_owned(),
                                value_type: ValueType::I32,
                                source: Some("left".to_owned()),
                                literal: None,
                            },
                            Port {
                                name: "seed".to_owned(),
                                value_type: ValueType::I32,
                                source: None,
                                literal: Some(Literal::Integer(1)),
                            },
                        ],
                        outputs: vec![Port {
                            name: "value".to_owned(),
                            value_type: ValueType::I32,
                            source: None,
                            literal: None,
                        }],
                        callee: None,
                    },
                ),
            ]),
        };
        assert!(module.validate().expect_err("cycle").contains("acyclic"));
    }

    #[test]
    fn local_names_can_repeat_across_functions() {
        let module = SemanticFunctionModule {
            id: "tests.scopes".to_owned(),
            function_order: vec!["helper".to_owned(), "main".to_owned()],
            functions: BTreeMap::from([
                ("helper".to_owned(), identity("helper", false, "input")),
                ("main".to_owned(), identity("main", true, "input")),
            ]),
        };
        module.validate().expect("isolated local namespaces");
    }

    #[test]
    fn local_name_cannot_collide_with_parameter() {
        let function = identity("main", true, "value");
        assert!(
            function
                .validate()
                .expect_err("scope collision")
                .contains("collides with a parameter")
        );
    }

    #[test]
    fn reference_cannot_cross_function_scope() {
        let mut function = identity("main", true, "input");
        function.operations.get_mut("value").expect("value").inputs[0].source =
            Some("helper.value".to_owned());
        assert!(
            function
                .validate()
                .expect_err("cross-function reference")
                .contains("outside function scope")
        );
    }

    #[test]
    fn pure_call_signature_is_validated_across_functions() {
        let value = serde_json::json!({
            "module": "tests.call",
            "functions": [
                {
                    "name": "helper", "export": false,
                    "parameters": [{"name": "input", "type": "i32"}],
                    "result": "i32",
                    "operations": [
                        {"id": "value", "op": "arith.add", "inputs": [
                            {"name": "left", "type": "i32", "source": "param:input"},
                            {"name": "right", "type": "i32", "source": "param:input"}
                        ], "outputs": [{"name": "value", "type": "i32"}]},
                        {"id": "return", "op": "result.return",
                         "inputs": [{"name": "value", "type": "i32", "source": "value"}],
                         "outputs": []}
                    ]
                },
                {
                    "name": "main", "export": true,
                    "parameters": [{"name": "input", "type": "i32"}],
                    "result": "i32",
                    "operations": [
                        {"id": "value", "op": "call.pure", "callee": "helper",
                         "inputs": [{"name": "input", "type": "i32", "source": "param:input"}],
                         "outputs": [{"name": "value", "type": "i32"}]},
                        {"id": "return", "op": "result.return",
                         "inputs": [{"name": "value", "type": "i32", "source": "value"}],
                         "outputs": []}
                    ]
                }
            ]
        });
        decode_semantic_function_module(&value).expect("valid pure call");
    }

    #[test]
    fn pure_call_graph_rejects_recursion() {
        let value = serde_json::json!({
            "module": "tests.recursion",
            "functions": [
                {
                    "name": "left", "export": false,
                    "parameters": [{"name": "input", "type": "i32"}],
                    "result": "i32",
                    "operations": [
                        {"id": "value", "op": "call.pure", "callee": "right",
                         "inputs": [{"name": "input", "type": "i32", "source": "param:input"}],
                         "outputs": [{"name": "value", "type": "i32"}]},
                        {"id": "return", "op": "result.return",
                         "inputs": [{"name": "value", "type": "i32", "source": "value"}],
                         "outputs": []}
                    ]
                },
                {
                    "name": "right", "export": true,
                    "parameters": [{"name": "input", "type": "i32"}],
                    "result": "i32",
                    "operations": [
                        {"id": "value", "op": "call.pure", "callee": "left",
                         "inputs": [{"name": "input", "type": "i32", "source": "param:input"}],
                         "outputs": [{"name": "value", "type": "i32"}]},
                        {"id": "return", "op": "result.return",
                         "inputs": [{"name": "value", "type": "i32", "source": "value"}],
                         "outputs": []}
                    ]
                }
            ]
        });
        assert!(
            decode_semantic_function_module(&value)
                .expect_err("recursive calls")
                .contains("acyclic")
        );
    }
}
