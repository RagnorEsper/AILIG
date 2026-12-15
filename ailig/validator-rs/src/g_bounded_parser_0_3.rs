//! Independent human AILIG-G 0.3 frontend for bounded values.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

use serde_json::{Value, json};

#[derive(Clone, Debug)]
pub struct BoundedDiagnostic {
    pub line: usize,
    pub column: usize,
    pub code: String,
    pub message: String,
}
impl BoundedDiagnostic {
    pub fn as_value(&self) -> Value {
        json!({"schema":"ailig.g-diagnostic/0.3","line":self.line,"column":self.column,"code":self.code,"message":self.message})
    }
}
impl fmt::Display for BoundedDiagnostic {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            formatter,
            "{}:{}: {}: {}",
            self.line, self.column, self.code, self.message
        )
    }
}
pub(crate) type FrontendResult<T> = std::result::Result<T, BoundedDiagnostic>;
pub(crate) fn error<T>(line: usize, code: &str, message: impl Into<String>) -> FrontendResult<T> {
    Err(BoundedDiagnostic {
        line,
        column: 1,
        code: code.into(),
        message: message.into(),
    })
}
pub(crate) fn valid_identifier(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 96
        && value.chars().enumerate().all(|(index, character)| {
            matches!(character, '_' | '.' | '-')
                || character.is_ascii_alphanumeric() && (index > 0 || !character.is_ascii_digit())
        })
}
pub(crate) fn parse_type(text: &str, line: usize) -> FrontendResult<Value> {
    if matches!(text, "bool" | "char" | "f32" | "f64")
        || crate::typed_function_body_0_3::integer_width_bytes(text).is_some()
    {
        return Ok(json!({"kind":"primitive","name":text}));
    }
    let Some((kind, capacity)) = text
        .strip_suffix('>')
        .and_then(|value| value.split_once('<'))
    else {
        return error(
            line,
            "invalid_type",
            format!("unsupported bounded type {text}"),
        );
    };
    if !matches!(kind, "bytes" | "string") {
        return error(
            line,
            "invalid_type",
            format!("unsupported bounded type {text}"),
        );
    }
    let capacity = capacity.parse::<u64>().map_err(|_| BoundedDiagnostic {
        line,
        column: 1,
        code: "invalid_type".into(),
        message: "capacity must be decimal".into(),
    })?;
    if capacity > 1_048_576 {
        return error(
            line,
            "capacity_out_of_range",
            "bounded type capacity exceeds 1048576",
        );
    }
    Ok(if kind == "bytes" {
        json!({"kind":"bytes","max_bytes":capacity})
    } else {
        json!({"kind":"string","max_utf8_bytes":capacity,"normalization":"none"})
    })
}
#[derive(Clone)]
pub(crate) struct Parameter {
    pub(crate) name: String,
    pub(crate) type_text: String,
    pub(crate) node: Value,
}
#[derive(Clone)]
struct Section {
    line: usize,
    exported: bool,
    name: String,
    parameters: Vec<Parameter>,
    result_text: String,
    result_node: Value,
    statements: Vec<(usize, String)>,
}
pub(crate) fn source_lines(source: &str) -> Vec<(usize, String)> {
    source
        .lines()
        .enumerate()
        .filter_map(|(index, raw)| {
            let text = raw.trim();
            (!text.is_empty() && !raw.trim_start().starts_with('#'))
                .then(|| (index + 1, text.into()))
        })
        .collect()
}
pub(crate) fn parse_function_header(
    text: &str,
    line: usize,
) -> FrontendResult<(bool, String, Vec<Parameter>, String, Value)> {
    let (exported, text) = text
        .strip_prefix("export ")
        .map_or((false, text), |value| (true, value));
    let Some(text) = text.strip_prefix("fn ") else {
        return error(line, "invalid_function", "expected function declaration");
    };
    let Some((name, tail)) = text.split_once('(') else {
        return error(line, "invalid_function", "function parameters missing");
    };
    if !valid_identifier(name) {
        return error(line, "invalid_function", "invalid function name");
    }
    let Some((raw_parameters, result_text)) = tail.split_once(") -> ") else {
        return error(line, "invalid_function", "function result missing");
    };
    let result_node = parse_type(result_text, line)?;
    let mut parameters = Vec::new();
    if !raw_parameters.trim().is_empty() {
        for raw in raw_parameters.split(',') {
            let Some((name, type_text)) = raw.trim().split_once(':') else {
                return error(line, "invalid_parameter", "parameter must be name:type");
            };
            if !valid_identifier(name) {
                return error(line, "invalid_parameter", "invalid parameter name");
            }
            parameters.push(Parameter {
                name: name.into(),
                type_text: type_text.into(),
                node: parse_type(type_text, line)?,
            });
        }
    }
    let names = parameters
        .iter()
        .map(|item| item.name.clone())
        .collect::<Vec<_>>();
    let canonical = names
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if names != canonical {
        return error(
            line,
            "noncanonical_parameters",
            "parameters must be unique and sorted",
        );
    }
    Ok((
        exported,
        name.into(),
        parameters,
        result_text.into(),
        result_node,
    ))
}
fn parse_sections(lines: &[(usize, String)]) -> FrontendResult<(String, Vec<Section>)> {
    if lines.len() < 6 || lines[0].1 != "ailig 0.3" {
        return error(
            lines.first().map_or(1, |line| line.0),
            "invalid_header",
            "expected 'ailig 0.3'",
        );
    }
    let Some(module) = lines[1].1.strip_prefix("module ") else {
        return error(lines[1].0, "invalid_module", "expected module declaration");
    };
    if !valid_identifier(module) {
        return error(lines[1].0, "invalid_module", "invalid module name");
    }
    if lines[2].1 != "profile pure" {
        return error(
            lines[2].0,
            "unsupported_profile",
            "bounded frontend currently requires profile pure",
        );
    }
    let mut sections = Vec::new();
    let mut index = 3;
    while index < lines.len() {
        let (line, header) = &lines[index];
        let (exported, name, parameters, result_text, result_node) =
            parse_function_header(header, *line)?;
        let mut end = index + 1;
        while end < lines.len() && lines[end].1 != "end" {
            end += 1
        }
        if end == lines.len() {
            return error(*line, "missing_end", "function has no end");
        }
        sections.push(Section {
            line: *line,
            exported,
            name,
            parameters,
            result_text,
            result_node,
            statements: lines[index + 1..end].to_vec(),
        });
        index = end + 1;
    }
    let names = sections
        .iter()
        .map(|section| section.name.clone())
        .collect::<Vec<_>>();
    if names.len() != names.iter().collect::<BTreeSet<_>>().len() {
        return error(
            sections[0].line,
            "duplicate_function",
            "function names must be unique",
        );
    }
    Ok((module.into(), sections))
}
/// Preserve source identifiers and positional ABI while keeping the CIR keys
/// param:<input> and <operation>:value disjoint, including on later uses.
pub(crate) fn cir_parameter_names(
    parameters: &[Parameter],
    statements: &[(usize, String)],
) -> Vec<String> {
    let collision = parameters.iter().any(|p| p.name == "value")
        && statements.iter().any(|(_, s)| s.starts_with("let param:"));
    parameters
        .iter()
        .enumerate()
        .map(|(index, p)| {
            if collision {
                format!("p{index:08}")
            } else {
                p.name.clone()
            }
        })
        .collect()
}

pub(crate) fn parse_let(statement: &str, line: usize) -> FrontendResult<(String, String, String)> {
    let Some(statement) = statement.strip_prefix("let ") else {
        return error(line, "invalid_declaration", "expected let");
    };
    let Some((declaration, expression)) = statement.split_once(" = ") else {
        return error(
            line,
            "invalid_declaration",
            "expected let name:type = expression",
        );
    };
    let Some((name, type_text)) = declaration.split_once(':') else {
        return error(line, "invalid_declaration", "expected name:type");
    };
    if !valid_identifier(name) {
        return error(line, "invalid_declaration", "invalid value name");
    }
    parse_type(type_text, line)?;
    Ok((name.into(), type_text.into(), expression.into()))
}
pub(crate) fn semantic_error(line: usize, error: String) -> BoundedDiagnostic {
    BoundedDiagnostic {
        line,
        column: 1,
        code: "invalid_semantics".into(),
        message: error,
    }
}

pub fn compile_g_bounded_0_3(source: &str) -> FrontendResult<(Value, BTreeMap<String, Value>)> {
    let expanded = crate::source_alias_0_4::expand(source)?;
    for alias in &expanded.definitions {
        parse_type(&alias.resolved, alias.line)?;
    }
    let lines = source_lines(&expanded.source);
    let (module, sections) = parse_sections(&lines)?;
    let mut descriptors = BTreeMap::<String, Value>::new();
    let mut signatures = BTreeMap::<String, Value>::new();
    for section in &sections {
        for node in section
            .parameters
            .iter()
            .map(|parameter| &parameter.node)
            .chain(std::iter::once(&section.result_node))
        {
            let descriptor = crate::build_language_type_descriptor_0_3("pure", node.clone())
                .map_err(|error| semantic_error(section.line, error))?;
            descriptors.insert(
                descriptor["type_sha256"].as_str().unwrap().into(),
                descriptor,
            );
        }
        for (line, statement) in &section.statements {
            if statement.starts_with("let ") {
                let (_, type_text, _) = parse_let(statement, *line)?;
                let node = parse_type(&type_text, *line)?;
                let descriptor = crate::build_language_type_descriptor_0_3("pure", node)
                    .map_err(|error| semantic_error(*line, error))?;
                descriptors.insert(
                    descriptor["type_sha256"].as_str().unwrap().into(),
                    descriptor,
                );
            }
        }
        let signature=crate::build_language_type_descriptor_0_3("pure",json!({"kind":"function","parameters":section.parameters.iter().map(|parameter|parameter.node.clone()).collect::<Vec<_>>(),"result":section.result_node,"effects":[],"abi":"ailig"})).map_err(|error|semantic_error(section.line,error))?;
        descriptors.insert(
            signature["type_sha256"].as_str().unwrap().into(),
            signature.clone(),
        );
        signatures.insert(section.name.clone(), signature);
    }
    let mut functions=sections.iter().map(|section|json!({"name":section.name,"type_sha256":signatures[&section.name]["type_sha256"],"export":section.exported})).collect::<Vec<_>>();
    functions.sort_by_key(|function| function["name"].as_str().unwrap().to_owned());
    let interface = crate::build_typed_module_interface_0_3(
        &module,
        "pure",
        &descriptors.values().cloned().collect::<Vec<_>>(),
        &functions,
    )
    .map_err(|error| semantic_error(1, error))?;
    let identities = descriptors
        .values()
        .map(|descriptor| {
            (
                serde_json::to_string(&descriptor["type"]).unwrap(),
                descriptor["type_sha256"].as_str().unwrap().to_owned(),
            )
        })
        .collect::<BTreeMap<_, _>>();
    let mut bodies = BTreeMap::new();
    for section in &sections {
        let wire_names = cir_parameter_names(&section.parameters, &section.statements);
        let mut available = section
            .parameters
            .iter()
            .zip(&wire_names)
            .map(|(parameter, wire_name)| {
                (
                    parameter.name.clone(),
                    (parameter.type_text.clone(), format!("param:{wire_name}")),
                )
            })
            .collect::<BTreeMap<_, _>>();
        let mut operations = Vec::new();
        let mut returned = false;
        for (line, statement) in &section.statements {
            if statement.starts_with("let ") {
                if returned {
                    return error(
                        *line,
                        "statement_after_return",
                        "statement appears after return",
                    );
                }
                let (value_name, type_text, expression) = parse_let(statement, *line)?;
                if available.contains_key(&value_name) {
                    return error(
                        *line,
                        "duplicate_value",
                        format!("duplicate value {value_name}"),
                    );
                }
                let node = parse_type(&type_text, *line)?;
                let Some(type_id) = identities.get(&serde_json::to_string(&node).unwrap()) else {
                    return error(
                        *line,
                        "undeclared_type",
                        "operation type is absent from environment",
                    );
                };
                let (opcode, arguments, literal): (String, Vec<String>, Option<Value>) =
                    if (expression.starts_with("f32bits\"")
                        || expression.starts_with("f64bits\"")
                        || expression.starts_with("f32dec\"")
                        || expression.starts_with("f64dec\""))
                        && expression.ends_with('"')
                    {
                        let kind = &expression[..3];
                        if type_text != kind {
                            return error(
                                *line,
                                "invalid_float_literal_type",
                                "floating width mismatch",
                            );
                        }
                        let value = if &expression[3..6] == "dec" {
                            let width = if expression.starts_with("f32") {
                                32
                            } else {
                                64
                            };
                            let bits = crate::soft_float_0_4::from_decimal(
                                width,
                                &expression[7..expression.len() - 1],
                            )
                            .map_err(|message| BoundedDiagnostic {
                                line: *line,
                                column: 1,
                                code: "invalid_float_literal".into(),
                                message,
                            })?;
                            json!({"bits":bits})
                        } else {
                            json!({"bits":&expression[8..expression.len()-1]})
                        };
                        crate::float_bounded_0_4::validate_value(&value, &node).map_err(
                            |message| BoundedDiagnostic {
                                line: *line,
                                column: 1,
                                code: "invalid_float_literal".into(),
                                message,
                            },
                        )?;
                        (format!("const.{kind}"), vec![], Some(value))
                    } else if expression.starts_with("char\"") && expression.ends_with('"') {
                        let value =
                            serde_json::from_str::<Value>(&expression[4..]).map_err(|_| {
                                BoundedDiagnostic {
                                    line: *line,
                                    column: 1,
                                    code: "invalid_char_literal".into(),
                                    message: "char literal must contain a valid JSON string".into(),
                                }
                            })?;
                        crate::validate_char_value_0_3(&value, "$.literal").map_err(|message| {
                            BoundedDiagnostic {
                                line: *line,
                                column: 1,
                                code: "invalid_char_literal".into(),
                                message,
                            }
                        })?;
                        if type_text != "char" {
                            return error(
                                *line,
                                "invalid_char_literal_type",
                                "char literal requires char output type",
                            );
                        }
                        ("const.char".into(), vec![], Some(value))
                    } else if expression.starts_with("bytes\"") && expression.ends_with('"') {
                        (
                            "const.bytes".into(),
                            vec![],
                            Some(json!({"bytes":&expression[6..expression.len()-1]})),
                        )
                    } else if expression.starts_with('"') {
                        let value = serde_json::from_str::<Value>(&expression).map_err(|_| {
                            BoundedDiagnostic {
                                line: *line,
                                column: 1,
                                code: "invalid_string_literal".into(),
                                message: "string literal must be valid JSON".into(),
                            }
                        })?;
                        if !value.is_string() {
                            return error(
                                *line,
                                "invalid_string_literal",
                                "literal must decode to string",
                            );
                        }
                        ("const.string".into(), vec![], Some(value))
                    } else if matches!(expression.as_str(), "true" | "false") {
                        (
                            "const.bool".into(),
                            vec![],
                            Some(json!(expression == "true")),
                        )
                    } else if expression.bytes().all(|byte| byte.is_ascii_digit()) {
                        let value = expression.parse::<u64>().map_err(|_| BoundedDiagnostic {
                            line: *line,
                            column: 1,
                            code: "invalid_u64_literal".into(),
                            message: "u64 literal is outside its domain".into(),
                        })?;
                        ("const.u64".into(), vec![], Some(json!(value)))
                    } else {
                        let tokens = expression
                            .split_whitespace()
                            .map(str::to_owned)
                            .collect::<Vec<_>>();
                        if tokens.is_empty() {
                            return error(*line, "invalid_expression", "empty expression");
                        }
                        (tokens[0].clone(), tokens[1..].to_vec(), None)
                    };
                let arity = match opcode.as_str() {
                    op if crate::systems_integer_0_4::types(op).is_some() => {
                        Some(crate::systems_integer_0_4::types(op).unwrap().0.len())
                    }
                    op if crate::float_bounded_0_4::parts(op).is_some() => Some(
                        if crate::float_bounded_0_4::unary(
                            crate::float_bounded_0_4::parts(op).unwrap().1,
                        ) {
                            1
                        } else {
                            2
                        },
                    ),
                    "bytes.length" | "string.byte-length" | "bool.not" | "char.to-u32" => Some(1),
                    "bytes.eq" | "string.eq" | "bytes.concat" | "string.concat"
                    | "u64.add.checked" | "u64.sub.checked" | "u64.mul.checked"
                    | "u64.div.checked" | "u64.eq" | "u64.lt" | "u64.le" | "u64.gt" | "u64.ge"
                    | "i64.add.checked" | "i64.sub.checked" | "i64.mul.checked"
                    | "i64.div.checked" | "bool.and" | "bool.or" | "char.eq" | "char.lt"
                    | "char.le" | "char.gt" | "char.ge" => Some(2),
                    "value.select" => Some(3),
                    _ => None,
                };
                if literal.is_none() && (arity.is_none() || arity != Some(arguments.len())) {
                    return error(
                        *line,
                        "invalid_expression",
                        format!("unsupported expression {expression}"),
                    );
                }
                let inputs = if let Some(literal) = literal {
                    vec![json!({"name":"literal","type_sha256":type_id,"literal":literal})]
                } else {
                    let port_names = if arity == Some(1) {
                        vec!["value"]
                    } else if arity == Some(2) {
                        vec!["left", "right"]
                    } else {
                        vec!["condition", "if_true", "if_false"]
                    };
                    let mut values = Vec::new();
                    for (port_name, argument) in port_names.into_iter().zip(arguments) {
                        let Some((argument_type, source)) = available.get(&argument) else {
                            return error(
                                *line,
                                "unknown_value",
                                format!("unknown value {argument}"),
                            );
                        };
                        let argument_node = parse_type(argument_type, *line)?;
                        let argument_id =
                            &identities[&serde_json::to_string(&argument_node).unwrap()];
                        values.push(
                            json!({"name":port_name,"type_sha256":argument_id,"source":source}),
                        );
                    }
                    values.sort_by_key(|value| value["name"].as_str().unwrap().to_owned());
                    values
                };
                operations.push(json!({"id":value_name,"op":opcode,"inputs":inputs,"outputs":[{"name":"value","type_sha256":type_id}],"effects":[]}));
                available.insert(
                    value_name.clone(),
                    (type_text, format!("{value_name}:value")),
                );
            } else if let Some(value_name) = statement.strip_prefix("return ") {
                let Some((type_text, source)) = available.get(value_name) else {
                    return error(*line, "invalid_return", "return value is unknown");
                };
                if returned {
                    return error(*line, "invalid_return", "return is duplicated");
                }
                if type_text != &section.result_text {
                    return error(
                        *line,
                        "return_type_mismatch",
                        "return type differs from function",
                    );
                }
                let node = parse_type(type_text, *line)?;
                let type_id = &identities[&serde_json::to_string(&node).unwrap()];
                operations.push(json!({"id":"return","op":"result.return","inputs":[{"name":"value","type_sha256":type_id,"source":source}],"outputs":[],"effects":[]}));
                returned = true;
            } else {
                return error(*line, "unknown_statement", "expected let or return");
            }
        }
        if !returned {
            return error(section.line, "missing_return", "function has no return");
        }
        let parameters=section.parameters.iter().zip(&wire_names).map(|(parameter, wire_name)|json!({"name":wire_name,"type_sha256":identities[&serde_json::to_string(&parameter.node).unwrap()]})).collect::<Vec<_>>();
        let body = crate::build_typed_function_body_0_3(
            &interface,
            &section.name,
            &parameters,
            &operations,
        )
        .map_err(|error| semantic_error(section.line, error))?;
        bodies.insert(section.name.clone(), body);
    }
    Ok((interface, bodies))
}
pub fn format_g_bounded_0_3(source: &str) -> FrontendResult<String> {
    compile_g_bounded_0_3(source)?;
    let expanded = crate::source_alias_0_4::expand(source)?;
    let lines = source_lines(&expanded.source);
    let (_, sections) = parse_sections(&lines)?;
    let module = lines[1].1.clone();
    let mut output = vec!["ailig 0.3".into(), module, "profile pure".into()];
    output.extend(crate::source_alias_0_4::declarations(&expanded.definitions));
    for section in sections {
        let parameters = section
            .parameters
            .iter()
            .map(|parameter| format!("{}:{}", parameter.name, parameter.type_text))
            .collect::<Vec<_>>()
            .join(", ");
        output.push(format!(
            "{}fn {}({parameters}) -> {}",
            if section.exported { "export " } else { "" },
            section.name,
            section.result_text
        ));
        for (_, statement) in section.statements {
            let formatted = if statement.starts_with("let ") {
                let (name, type_text, expression) = parse_let(&statement, section.line)?;
                let expression = if expression.starts_with('"') {
                    serde_json::to_string(&serde_json::from_str::<Value>(&expression).unwrap())
                        .unwrap()
                } else {
                    expression
                };
                format!("let {name}:{type_text} = {expression}")
            } else {
                statement
            };
            output.push(format!("  {formatted}"));
        }
        output.push("end".into());
    }
    let formatted = output.join("\n") + "\n";
    if !expanded.definitions.is_empty() && formatted.len() > 1048576 {
        crate::source_alias_0_4::compact(source)
    } else {
        Ok(formatted)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn compiles_and_formats_bounded_program() {
        let source = "ailig 0.3\nmodule text.demo\nprofile pure\nexport fn main(left:string<8>, right:string<8>) -> string<16>\nlet joined:string<16> = string.concat left right\nreturn joined\nend\n";
        let (interface, bodies) = compile_g_bounded_0_3(source).unwrap();
        assert_eq!(interface["schema"], "ailig.typed-module-interface/0.3");
        assert!(bodies.contains_key("main"));
        let formatted = format_g_bounded_0_3(source).unwrap();
        assert_eq!(formatted, format_g_bounded_0_3(&formatted).unwrap());
    }
}
