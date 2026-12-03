//! Independent AILIG-G bootstrap parser and structured source diagnostics.

use serde_json::{Value, json};
use std::collections::BTreeMap;

use crate::{
    cir::{Literal, Opcode, Operation, Port, PureModule, ValueType},
    g_ast::{
        AstError, AstLiteral, AstValueType, ExpressionKind, SourceSpan, Statement, parse_g_ast_with,
    },
    registry_rule, validate_module_impl,
};

#[derive(Clone, Debug, PartialEq)]
pub struct GDiagnostic {
    pub schema: &'static str,
    pub phase: &'static str,
    pub code: String,
    pub line: usize,
    pub column: Option<usize>,
    pub end_column: Option<usize>,
    pub message: String,
}

impl GDiagnostic {
    pub(crate) fn new(line: usize, code: &str, message: impl Into<String>) -> Self {
        Self {
            schema: "ailig.diagnostic/0.1",
            phase: "g-parse",
            code: code.to_owned(),
            line,
            column: None,
            end_column: None,
            message: message.into(),
        }
    }

    fn located(
        line: usize,
        column: Option<usize>,
        end_column: Option<usize>,
        code: &str,
        message: impl Into<String>,
    ) -> Self {
        Self {
            schema: "ailig.diagnostic/0.1",
            phase: "g-parse",
            code: code.to_owned(),
            line,
            column,
            end_column,
            message: message.into(),
        }
    }

    pub fn as_value(&self) -> Value {
        let mut value = json!({
            "schema": self.schema,
            "phase": self.phase,
            "code": self.code,
            "line": self.line,
            "message": self.message,
        });
        if let Some(column) = self.column {
            value["column"] = json!(column);
        }
        if let Some(end_column) = self.end_column {
            value["end_column"] = json!(end_column);
        }
        value
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct LoweredSource {
    pub operation_id: String,
    pub statement: SourceSpan,
    pub expression: Option<SourceSpan>,
}

pub(crate) struct TypedCompilation {
    pub module: PureModule,
    pub source_map: Vec<LoweredSource>,
}

pub(crate) fn compile_g_typed_with_map(
    source: &str,
) -> std::result::Result<TypedCompilation, GDiagnostic> {
    let mut values = BTreeMap::<String, (ValueType, String)>::new();
    let mut operations = BTreeMap::<String, Operation>::new();
    let mut operation_order = Vec::new();
    let mut source_map = Vec::new();
    let ast = parse_g_ast_with(source, |statement| {
        let statement = statement.clone();
        match statement {
            Statement::Let {
                name,
                value_type: ast_value_type,
                expression,
                span,
            } => {
                let value_type = match ast_value_type {
                    AstValueType::I32 => ValueType::I32,
                    AstValueType::I64 => ValueType::I64,
                    AstValueType::Bool => ValueType::Bool,
                };
                if values.contains_key(&name) {
                    return Err(AstError::at(
                        span,
                        "duplicate_value",
                        format!("duplicate value {name}"),
                    ));
                }

                let expression_span = expression.span;
                let (opcode, inputs, output) = match expression.kind {
                    ExpressionKind::Literal(ast_literal) => {
                        let literal = match ast_literal {
                            AstLiteral::Bool(value) => Literal::Bool(value),
                            AstLiteral::Integer(integer) => {
                                Literal::Integer(integer.parse::<i64>().map_err(|_| {
                                    AstError::at(
                                        expression_span,
                                        "literal_out_of_range",
                                        format!("literal outside {} range", value_type.as_str()),
                                    )
                                })?)
                            }
                        };
                        if matches!(literal, Literal::Bool(_)) != (value_type == ValueType::Bool) {
                            return Err(AstError::at(
                                expression_span,
                                "literal_type_mismatch",
                                "literal does not match declared type",
                            ));
                        }
                        if let Literal::Integer(integer) = literal
                            && value_type == ValueType::I32
                            && i32::try_from(integer).is_err()
                        {
                            return Err(AstError::at(
                                expression_span,
                                "literal_out_of_range",
                                "literal outside i32 range",
                            ));
                        }
                        let opcode = if value_type == ValueType::Bool {
                            Opcode::ConstBool
                        } else {
                            Opcode::ConstInt
                        };
                        (
                            opcode,
                            Vec::new(),
                            Port {
                                name: name.to_owned(),
                                value_type,
                                source: None,
                                literal: Some(literal),
                            },
                        )
                    }
                    ExpressionKind::Call {
                        operation,
                        arguments,
                    } => {
                        let rule = registry_rule(&operation).map_err(|_| {
                            AstError::at(
                                expression_span,
                                "unknown_operation",
                                format!("unsupported expression {operation}"),
                            )
                        })?;
                        let arity = match rule.as_str() {
                            "binary_same_integer" | "binary_integer_compare" => 2,
                            "select" => 3,
                            _ => {
                                return Err(AstError::at(
                                    expression_span,
                                    "operation_not_pure_expression",
                                    format!("operation {operation} is not a pure value expression"),
                                ));
                            }
                        };
                        if arguments.len() != arity {
                            return Err(AstError::at(
                                expression_span,
                                "wrong_arity",
                                format!("{operation} expects {arity} arguments"),
                            ));
                        }
                        let mut inputs = Vec::new();
                        for argument in &arguments {
                            let (argument_type, producer) =
                                values.get(argument).ok_or_else(|| {
                                    AstError::at(
                                        expression_span,
                                        "unknown_value",
                                        format!("unknown value {argument}"),
                                    )
                                })?;
                            inputs.push(Port {
                                name: (*argument).to_owned(),
                                value_type: *argument_type,
                                source: Some(producer.clone()),
                                literal: None,
                            });
                        }
                        (
                            Opcode::parse(&operation),
                            inputs,
                            Port {
                                name: name.to_owned(),
                                value_type,
                                source: None,
                                literal: None,
                            },
                        )
                    }
                };
                let operation = Operation {
                    id: name.clone(),
                    opcode,
                    inputs,
                    outputs: vec![output],
                    callee: None,
                };
                operation_order.push(name.clone());
                operations.insert(name.clone(), operation);
                source_map.push(LoweredSource {
                    operation_id: name.clone(),
                    statement: span,
                    expression: Some(expression_span),
                });
                values.insert(name.clone(), (value_type, name));
            }
            Statement::Return { value, span } => {
                let (value_type, producer) = values.get(&value).ok_or_else(|| {
                    AstError::at(
                        span,
                        "unknown_value",
                        format!("unknown return value {value}"),
                    )
                })?;
                let operation = Operation {
                    id: "return".to_owned(),
                    opcode: Opcode::Return,
                    inputs: vec![Port {
                        name: value,
                        value_type: *value_type,
                        source: Some(producer.clone()),
                        literal: None,
                    }],
                    outputs: Vec::new(),
                    callee: None,
                };
                operation_order.push("return".to_owned());
                operations.insert("return".to_owned(), operation);
                source_map.push(LoweredSource {
                    operation_id: "return".to_owned(),
                    statement: span,
                    expression: None,
                });
            }
        }
        Ok(())
    })
    .map_err(|error| {
        GDiagnostic::located(
            error.line,
            error.column,
            error.end_column,
            error.code,
            error.message,
        )
    })?;
    Ok(TypedCompilation {
        module: PureModule {
            id: ast.id,
            entrypoints: vec!["return".to_owned()],
            operation_order,
            operations,
        },
        source_map,
    })
}

pub(crate) fn compile_g_typed(source: &str) -> std::result::Result<PureModule, GDiagnostic> {
    Ok(compile_g_typed_with_map(source)?.module)
}

pub fn compile_g(source: &str, source_name: &str) -> std::result::Result<Value, GDiagnostic> {
    let module = compile_g_typed(source)?;
    let json = module.to_json(source_name);
    validate_module_impl(&json)
        .map_err(|message| GDiagnostic::new(1, "validation_error", message))?;
    Ok(json)
}

/// Compiles AILIG-G once and emits the CIR 0.2 typed interface and body from
/// the same semantic module used by [`compile_g`].
pub fn compile_g_0_2(source: &str) -> crate::Result<(Value, Value)> {
    let module = compile_g_typed(source).map_err(|diagnostic| diagnostic.message)?;
    crate::cir_0_2::encode_0_2(&module)
}

#[cfg(test)]
mod tests {
    use super::{compile_g, compile_g_typed};
    use crate::cir::Opcode;

    const SOURCE: &str = "ailig 0.1\nmodule tests.direct-typed\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n";

    #[test]
    fn typed_parser_is_the_canonical_json_source() {
        let typed = compile_g_typed(SOURCE).expect("typed compilation");
        let public = compile_g(SOURCE, "direct-typed.ailig").expect("public compilation");

        assert_eq!(typed.operation_order, ["left", "right", "answer", "return"]);
        assert_eq!(typed.operations["answer"].opcode, Opcode::Add);
        assert_eq!(typed.to_json("direct-typed.ailig"), public);
    }
}
