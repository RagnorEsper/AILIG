//! Independent Rust frontend for human structured AILIG-G 0.3.
use crate::g_bounded_parser_0_3::{
    BoundedDiagnostic, FrontendResult, Parameter, error, parse_type as parse_bounded_type,
    semantic_error, source_lines, valid_identifier,
};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone)]
struct Block {
    line: usize,
    name: String,
    parameters: Vec<Parameter>,
    statements: Vec<(usize, String)>,
}
#[derive(Clone)]
struct Function {
    line: usize,
    exported: bool,
    name: String,
    parameters: Vec<Parameter>,
    result_text: String,
    result: Value,
    blocks: Vec<Block>,
}

fn split_top_level_csv(text: &str, line: usize) -> FrontendResult<Vec<String>> {
    if text.trim().is_empty() {
        return Ok(Vec::new());
    }
    let mut result = Vec::new();
    let mut depth: i32 = 0;
    let mut start = 0;
    for (index, character) in text.char_indices() {
        match character {
            '<' => depth += 1,
            '>' => {
                depth -= 1;
                if depth < 0 {
                    return error(line, "invalid_type", "unbalanced type brackets");
                }
            }
            ',' if depth == 0 => {
                let item = text[start..index].trim();
                if item.is_empty() {
                    return error(line, "invalid_type", "empty generic or parameter item");
                }
                result.push(item.to_owned());
                start = index + character.len_utf8();
            }
            _ => {}
        }
    }
    if depth != 0 {
        return error(line, "invalid_type", "unbalanced type brackets");
    }
    let item = text[start..].trim();
    if item.is_empty() {
        return error(line, "invalid_type", "empty generic or parameter item");
    }
    result.push(item.to_owned());
    Ok(result)
}

fn parse_structured_type_inner(
    text: &str,
    line: usize,
    depth: usize,
    edge_scope: bool,
) -> FrontendResult<Value> {
    if depth >= 128 {
        return error(line, "type_depth_exceeded", "type nesting exceeds 128");
    }
    if text == "edge" && edge_scope {
        return Ok(json!({"kind":"graph-edge"}));
    }
    for head in ["graph", "graphref", "graphview"] {
        if let Some(inner) = text
            .strip_prefix(&(head.to_owned() + "<"))
            .and_then(|s| s.strip_suffix('>'))
        {
            if edge_scope {
                return error(
                    line,
                    "invalid_graph_type",
                    "nested graph bindings are unsupported",
                );
            }
            let arguments = split_top_level_csv(inner, line)?;
            let binding = if head != "graph" && arguments.len() == 1 {
                let node = parse_structured_type_inner(&arguments[0], line, depth + 1, false)?;
                if node["kind"] != "graph" {
                    return error(line, "invalid_graph_type", "expected graph binding");
                }
                node
            } else if arguments.len() == 3
                && !arguments[0].is_empty()
                && arguments[0].len() <= 2
                && !arguments[0].starts_with('0')
                && arguments[0].bytes().all(|c| c.is_ascii_digit())
            {
                json!({"kind":"graph","capacity":arguments[0].parse::<u64>().unwrap(),"name":arguments[1],"body":parse_structured_type_inner(&arguments[2],line,depth+1,true)?})
            } else {
                return error(
                    line,
                    "invalid_graph_type",
                    "graph requires CAPACITY,NAME,BODY; graphref/view also accept a graph binding",
                );
            };
            crate::recursive_graph_0_4::validate_type(&binding)
                .map_err(|e| semantic_error(line, e))?;
            return if head == "graphref" {
                Ok(crate::recursive_graph_0_4::reference_type(&binding))
            } else if head == "graphview" {
                crate::recursive_graph_0_4::view_type(&binding).map_err(|e| semantic_error(line, e))
            } else {
                Ok(binding)
            };
        }
    }
    if let Some(inner) = text
        .strip_prefix("result<")
        .and_then(|value| value.strip_suffix('>'))
    {
        let arguments = split_top_level_csv(inner, line)?;
        if arguments.len() != 2 {
            return error(
                line,
                "invalid_type",
                "result requires exactly ok,error types",
            );
        }
        return Ok(json!({
            "kind":"result",
            "ok":parse_structured_type_inner(&arguments[0],line,depth+1,edge_scope)?,
            "error":parse_structured_type_inner(&arguments[1],line,depth+1,edge_scope)?,
        }));
    }
    if let Some(inner) = text
        .strip_prefix("option<")
        .and_then(|value| value.strip_suffix('>'))
    {
        let arguments = split_top_level_csv(inner, line)?;
        if arguments.len() != 1 {
            return error(
                line,
                "invalid_type",
                "option requires exactly one value type",
            );
        }
        return Ok(json!({
            "kind":"option",
            "value":parse_structured_type_inner(&arguments[0],line,depth+1,edge_scope)?
        }));
    }
    if let Some(inner) = text
        .strip_prefix("array<")
        .and_then(|value| value.strip_suffix('>'))
    {
        let arguments = split_top_level_csv(inner, line)?;
        if arguments.len() != 2 || !arguments[1].bytes().all(|value| value.is_ascii_digit()) {
            return error(
                line,
                "invalid_type",
                "array requires exactly element,length",
            );
        }
        let length = arguments[1].parse::<u64>().map_err(|_| BoundedDiagnostic {
            line,
            column: 1,
            code: "invalid_type".into(),
            message: "array length outside u64 domain".into(),
        })?;
        return Ok(json!({
            "kind":"array",
            "element":parse_structured_type_inner(&arguments[0],line,depth+1,edge_scope)?,
            "length":length
        }));
    }
    if let Some(inner) = text
        .strip_prefix("record<")
        .and_then(|value| value.strip_suffix('>'))
    {
        let mut fields = Vec::new();
        let mut names = Vec::new();
        for raw in split_top_level_csv(inner, line)? {
            let Some((name, field_type)) = raw.split_once(':') else {
                return error(
                    line,
                    "invalid_type",
                    "record fields must be declared as name:type",
                );
            };
            if !valid_identifier(name) || field_type.is_empty() {
                return error(
                    line,
                    "invalid_type",
                    "record fields must be declared as name:type",
                );
            }
            names.push(name.to_owned());
            fields.push(json!({
                "name":name,
                "type":parse_structured_type_inner(field_type,line,depth+1,edge_scope)?
            }));
        }
        let canonical = names
            .iter()
            .cloned()
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect::<Vec<_>>();
        if names != canonical {
            return error(
                line,
                "invalid_type",
                "record fields must be unique and sorted",
            );
        }
        return Ok(json!({"kind":"record","fields":fields}));
    }
    if let Some(inner) = text
        .strip_prefix("tuple<")
        .and_then(|value| value.strip_suffix('>'))
    {
        let elements = split_top_level_csv(inner, line)?
            .iter()
            .map(|value| parse_structured_type_inner(value, line, depth + 1, edge_scope))
            .collect::<FrontendResult<Vec<_>>>()?;
        return Ok(json!({"kind":"tuple","elements":elements}));
    }
    if let Some(inner) = text
        .strip_prefix("variant<")
        .and_then(|value| value.strip_suffix('>'))
    {
        let mut cases = Vec::new();
        let mut names = Vec::new();
        for raw in split_top_level_csv(inner, line)? {
            let Some((name, case_type)) = raw.split_once(':') else {
                return error(
                    line,
                    "invalid_type",
                    "variant cases must be declared as name:type",
                );
            };
            if !valid_identifier(name) || case_type.is_empty() {
                return error(
                    line,
                    "invalid_type",
                    "variant cases must be declared as name:type",
                );
            }
            names.push(name.to_owned());
            cases.push(json!({
                "name":name,
                "type":parse_structured_type_inner(case_type,line,depth+1,edge_scope)?
            }));
        }
        let canonical = names
            .iter()
            .cloned()
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect::<Vec<_>>();
        if names != canonical {
            return error(
                line,
                "invalid_type",
                "variant cases must be unique and sorted",
            );
        }
        return Ok(json!({"kind":"variant","cases":cases}));
    }
    parse_bounded_type(text, line)
}

fn parse_structured_type(text: &str, line: usize) -> FrontendResult<Value> {
    parse_structured_type_inner(text, line, 0, false)
}

fn parameters(text: &str, line: usize) -> FrontendResult<Vec<Parameter>> {
    let mut values = Vec::new();
    for raw in split_top_level_csv(text, line)? {
        let Some((name, kind)) = raw.split_once(':') else {
            return error(line, "invalid_parameter", "parameter must be name:type");
        };
        if !valid_identifier(name) {
            return error(line, "invalid_parameter", "invalid parameter name");
        }
        values.push(Parameter {
            name: name.into(),
            type_text: kind.into(),
            node: parse_structured_type(kind, line)?,
        });
    }
    let names = values.iter().map(|p| p.name.clone()).collect::<Vec<_>>();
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
    Ok(values)
}

fn parse_function_header(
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
    let result = parse_structured_type(result_text, line)?;
    Ok((
        exported,
        name.into(),
        parameters(raw_parameters, line)?,
        result_text.into(),
        result,
    ))
}

fn parse_let(statement: &str, line: usize) -> FrontendResult<(String, String, String)> {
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
    parse_structured_type(type_text, line)?;
    Ok((name.into(), type_text.into(), expression.into()))
}

fn block_header(text: &str, line: usize) -> FrontendResult<(String, Vec<Parameter>)> {
    let Some(text) = text.strip_prefix("block ") else {
        return error(line, "invalid_block", "expected block declaration");
    };
    let Some((name, raw)) = text.split_once('(') else {
        return error(line, "invalid_block", "block parameters missing");
    };
    let Some(raw) = raw.strip_suffix(')') else {
        return error(line, "invalid_block", "block parameters missing");
    };
    if !valid_identifier(name) {
        return error(line, "invalid_block", "invalid block name");
    }
    Ok((name.into(), parameters(raw, line)?))
}

fn parse(source: &str) -> FrontendResult<(String, Vec<Function>)> {
    let expanded = crate::source_alias_0_4::expand(source)?;
    for alias in &expanded.definitions {
        parse_structured_type_inner(&alias.resolved, alias.line, 0, false)?;
    }
    let lines = source_lines(&expanded.source);
    if lines.len() < 7 || lines[0].1 != "ailig 0.3" {
        return error(
            lines.first().map_or(1, |v| v.0),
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
            "structured frontend requires profile pure",
        );
    }
    let mut functions = Vec::new();
    let mut index = 3;
    while index < lines.len() {
        let line = lines[index].0;
        let (exported, name, params, result_text, result) =
            parse_function_header(&lines[index].1, line)?;
        let mut end = index + 1;
        while end < lines.len() && lines[end].1 != "end" {
            end += 1
        }
        if end == lines.len() {
            return error(line, "missing_end", "function has no end");
        }
        let content = &lines[index + 1..end];
        let mut blocks = Vec::new();
        let mut cursor = 0;
        while cursor < content.len() {
            let block_line = content[cursor].0;
            let (block_name, block_params) = block_header(&content[cursor].1, block_line)?;
            cursor += 1;
            let start = cursor;
            while cursor < content.len() && !content[cursor].1.starts_with("block ") {
                cursor += 1
            }
            let statements = content[start..cursor].to_vec();
            if statements.is_empty() {
                return error(block_line, "empty_block", "block requires a terminator");
            }
            for (statement_line, statement) in &statements[..statements.len() - 1] {
                parse_let(statement, *statement_line)?;
            }
            blocks.push(Block {
                line: block_line,
                name: block_name,
                parameters: block_params,
                statements,
            });
        }
        functions.push(Function {
            line,
            exported,
            name,
            parameters: params,
            result_text,
            result,
            blocks,
        });
        index = end + 1;
    }
    let names = functions.iter().map(|v| v.name.clone()).collect::<Vec<_>>();
    let canonical = names
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if names != canonical {
        return error(
            functions[0].line,
            "noncanonical_functions",
            "functions must be unique and sorted",
        );
    }
    Ok((module.into(), functions))
}

fn args(raw: &str) -> Vec<String> {
    raw.split(',')
        .map(str::trim)
        .filter(|v| !v.is_empty())
        .map(str::to_owned)
        .collect()
}

fn target(text: &str, prefix: &str, line: usize) -> FrontendResult<(String, Vec<String>)> {
    let Some(text) = text.strip_prefix(prefix) else {
        return error(line, "invalid_terminator", "invalid target");
    };
    let Some((name, raw)) = text.split_once('(') else {
        return error(line, "invalid_terminator", "target arguments missing");
    };
    let Some(raw) = raw.strip_suffix(')') else {
        return error(line, "invalid_terminator", "target arguments missing");
    };
    Ok((name.into(), args(raw)))
}

pub fn compile_g_structured_0_3(
    source: &str,
) -> FrontendResult<(Value, BTreeMap<String, Value>, Value)> {
    let (module, functions) = parse(source)?;
    let mut descriptors = BTreeMap::<String, Value>::new();
    let mut signatures = BTreeMap::<String, Value>::new();
    for function in &functions {
        for node in function
            .parameters
            .iter()
            .map(|v| &v.node)
            .chain(std::iter::once(&function.result))
            .chain(
                function
                    .blocks
                    .iter()
                    .flat_map(|b| b.parameters.iter().map(|p| &p.node)),
            )
        {
            let value = crate::build_language_type_descriptor_0_3("pure", node.clone())
                .map_err(|e| semantic_error(function.line, e))?;
            descriptors.insert(value["type_sha256"].as_str().unwrap().into(), value);
        }
        for block in &function.blocks {
            for (line, statement) in &block.statements[..block.statements.len() - 1] {
                let (_, kind, _) = parse_let(statement, *line)?;
                let value = crate::build_language_type_descriptor_0_3(
                    "pure",
                    parse_structured_type(&kind, *line)?,
                )
                .map_err(|e| semantic_error(*line, e))?;
                descriptors.insert(value["type_sha256"].as_str().unwrap().into(), value);
            }
        }
        let signature = crate::build_language_type_descriptor_0_3(
            "pure",
            json!({
                "kind":"function",
                "parameters":function.parameters.iter().map(|v|v.node.clone()).collect::<Vec<_>>(),
                "result":function.result,
                "effects":[],
                "abi":"ailig"
            }),
        )
        .map_err(|e| semantic_error(function.line, e))?;
        descriptors.insert(
            signature["type_sha256"].as_str().unwrap().into(),
            signature.clone(),
        );
        signatures.insert(function.name.clone(), signature);
    }
    let interface = crate::build_typed_module_interface_0_3(
        &module,
        "pure",
        &descriptors.values().cloned().collect::<Vec<_>>(),
        &functions
            .iter()
            .map(|v| {
                json!({
                    "name":v.name,
                    "type_sha256":signatures[&v.name]["type_sha256"],
                    "export":v.exported
                })
            })
            .collect::<Vec<_>>(),
    )
    .map_err(|e| semantic_error(1, e))?;
    let identities = descriptors
        .values()
        .map(|v| {
            (
                serde_json::to_string(&v["type"]).unwrap(),
                v["type_sha256"].as_str().unwrap().to_owned(),
            )
        })
        .collect::<BTreeMap<_, _>>();
    let type_id = |kind: &str, line: usize| -> FrontendResult<String> {
        let node = parse_structured_type(kind, line)?;
        Ok(identities[&serde_json::to_string(&node).unwrap()].clone())
    };
    let mut bodies = BTreeMap::new();
    for function in &functions {
        let mut blocks = Vec::new();
        for block in &function.blocks {
            let wire_names = crate::g_bounded_parser_0_3::cir_parameter_names(
                &block.parameters,
                &block.statements,
            );
            let mut available = block
                .parameters
                .iter()
                .zip(&wire_names)
                .map(|(v, wire_name)| {
                    (
                        v.name.clone(),
                        (v.type_text.clone(), format!("param:{wire_name}")),
                    )
                })
                .collect::<BTreeMap<_, _>>();
            let mut operations = Vec::new();
            for (line, statement) in &block.statements[..block.statements.len() - 1] {
                let (name, kind, expression) = parse_let(statement, *line)?;
                if available.contains_key(&name) {
                    return error(*line, "duplicate_value", format!("duplicate value {name}"));
                }
                let tokens = expression.split_whitespace().collect::<Vec<_>>();
                let mut callee = None;
                let mut table: Option<Vec<String>> = None;
                let mut selector: Option<Value> = None;
                let magnitude = expression.strip_prefix('-').unwrap_or(expression.as_str());
                let is_integer_literal =
                    !magnitude.is_empty() && magnitude.bytes().all(|value| value.is_ascii_digit());
                let (opcode, mut arguments, literal): (String, Vec<String>, Option<Value>) =
                    if (expression.starts_with("f32bits\"")
                        || expression.starts_with("f64bits\"")
                        || expression.starts_with("f32dec\"")
                        || expression.starts_with("f64dec\""))
                        && expression.ends_with('"')
                    {
                        let float_kind = &expression[..3];
                        if float_kind != kind {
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
                        crate::float_bounded_0_4::validate_value(
                            &value,
                            &json!({"name":float_kind}),
                        )
                        .map_err(|message| BoundedDiagnostic {
                            line: *line,
                            column: 1,
                            code: "invalid_float_literal".into(),
                            message,
                        })?;
                        (format!("const.{float_kind}"), vec![], Some(value))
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
                        if kind != "char" {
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
                    } else if is_integer_literal {
                        let canonical = expression == "0"
                            || (!magnitude.starts_with('0') && !magnitude.is_empty());
                        if !canonical {
                            return error(
                                *line,
                                "invalid_integer_literal",
                                "integer literal must use canonical decimal spelling",
                            );
                        }
                        if crate::typed_function_body_0_3::integer_width_bytes(&kind).is_none() {
                            return error(
                                *line,
                                "invalid_integer_literal_type",
                                format!(
                                    "integer literal requires an integer output type, got {kind}"
                                ),
                            );
                        }
                        // The canonical JSON layer only admits i128/u128 integers.
                        // Preserve the typed diagnostic before hashing the body.
                        if expression.parse::<i128>().is_err()
                            && expression.parse::<u128>().is_err()
                        {
                            return Err(semantic_error(
                                function.line,
                                format!(
                                    "$.blocks[{}].operations[{}]: integer outside {kind}",
                                    blocks.len(),
                                    operations.len()
                                ),
                            ));
                        }
                        let value = serde_json::from_str::<Value>(&expression).map_err(|_| {
                            BoundedDiagnostic {
                                line: *line,
                                column: 1,
                                code: "invalid_integer_literal".into(),
                                message: format!("{kind} literal is not an exact JSON integer"),
                            }
                        })?;
                        (format!("const.{kind}"), vec![], Some(value))
                    } else if tokens.first() == Some(&"call.table") {
                        if tokens.len() < 3 {
                            return error(
                                *line,
                                "invalid_call",
                                "call.table requires targets and selector",
                            );
                        }
                        table = Some(tokens[1].split(',').map(str::to_owned).collect());
                        (
                            "call.table".into(),
                            tokens[2..].iter().map(|v| (*v).into()).collect(),
                            None,
                        )
                    } else if tokens.first() == Some(&"call") {
                        if tokens.len() < 2 {
                            return error(*line, "invalid_call", "call requires callee");
                        }
                        callee = Some(tokens[1].to_owned());
                        (
                            "call.pure".into(),
                            tokens[2..].iter().map(|v| (*v).into()).collect(),
                            None,
                        )
                    } else {
                        if tokens.is_empty() {
                            return error(*line, "invalid_expression", "empty expression");
                        }
                        (
                            tokens[0].into(),
                            tokens[1..].iter().map(|v| (*v).into()).collect(),
                            None,
                        )
                    };
                if opcode == "array.make" {
                    let output = parse_structured_type(&kind, *line)?;
                    let expected = output["length"]
                        .as_u64()
                        .and_then(|value| usize::try_from(value).ok());
                    if output["kind"] != "array" || expected != Some(arguments.len()) {
                        return error(
                            *line,
                            "invalid_expression",
                            "array.make arguments must match output array length",
                        );
                    }
                } else if opcode == "record.make" {
                    let output = parse_structured_type(&kind, *line)?;
                    let fields = output["fields"].as_array();
                    if output["kind"] != "record"
                        || fields.is_none_or(|items| items.len() != arguments.len())
                    {
                        return error(
                            *line,
                            "invalid_expression",
                            "record.make arguments must match output record fields",
                        );
                    }
                } else if opcode == "array.get" {
                    if arguments.len() != 2
                        || !arguments[0].bytes().all(|value| value.is_ascii_digit())
                    {
                        return error(
                            *line,
                            "invalid_expression",
                            "array.get requires an index and array value",
                        );
                    }
                    selector = Some(json!(arguments[0].parse::<u64>().map_err(|_| {
                        BoundedDiagnostic {
                            line: *line,
                            column: 1,
                            code: "invalid_expression".into(),
                            message: "array selector outside u64 domain".into(),
                        }
                    })?));
                    arguments.remove(0);
                } else if opcode == "record.get" {
                    if arguments.len() != 2 || !valid_identifier(&arguments[0]) {
                        return error(
                            *line,
                            "invalid_expression",
                            "record.get requires a field and record value",
                        );
                    }
                    selector = Some(json!(arguments.remove(0)));
                } else if opcode == "tuple.make" {
                    let output = parse_structured_type(&kind, *line)?;
                    let expected = output["elements"].as_array();
                    if output["kind"] != "tuple"
                        || expected.is_none_or(|items| items.len() != arguments.len())
                    {
                        return error(
                            *line,
                            "invalid_expression",
                            "tuple.make arguments must match output tuple",
                        );
                    }
                } else if opcode == "tuple.get" {
                    if arguments.len() != 2
                        || !arguments[0].bytes().all(|value| value.is_ascii_digit())
                    {
                        return error(
                            *line,
                            "invalid_expression",
                            "tuple.get requires an index and tuple value",
                        );
                    }
                    selector = Some(json!(arguments[0].parse::<u64>().map_err(|_| {
                        BoundedDiagnostic {
                            line: *line,
                            column: 1,
                            code: "invalid_expression".into(),
                            message: "tuple selector outside u64 domain".into(),
                        }
                    })?));
                    arguments.remove(0);
                } else if matches!(
                    opcode.as_str(),
                    "variant.make" | "variant.is-case" | "variant.case-value"
                ) {
                    if arguments.len() != 2 || !valid_identifier(&arguments[0]) {
                        return error(
                            *line,
                            "invalid_expression",
                            format!("{opcode} requires a case and value"),
                        );
                    }
                    selector = Some(json!(arguments.remove(0)));
                }
                let arity = match opcode.as_str() {
                    op if crate::recursive_graph_0_4::ports(op).is_some() => {
                        Some(crate::recursive_graph_0_4::ports(op).unwrap().len())
                    }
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
                    "bytes.length" | "string.byte-length" | "bool.not" | "char.to-u32"
                    | "char.from-u32" | "result.is-ok" | "result.ok-value"
                    | "result.error-value" | "result.ok" | "result.error" | "array.get"
                    | "record.get" | "tuple.get" | "variant.make" | "variant.is-case"
                    | "variant.case-value" | "option.some" | "option.is-some"
                    | "option.some-value" => Some(1),
                    "bytes.eq" | "string.eq" | "bytes.concat" | "string.concat" | "bool.and"
                    | "bool.or" | "char.eq" | "char.lt" | "char.le" | "char.gt" | "char.ge" => {
                        Some(2)
                    }
                    "option.none" => Some(0),
                    "array.make" | "record.make" | "tuple.make" => Some(arguments.len()),
                    "value.select" => Some(3),
                    "call.pure" | "call.table" => Some(arguments.len()),
                    _ if crate::typed_function_body_0_3::integer_arithmetic_opcode(&opcode)
                        || crate::typed_function_body_0_3::integer_comparison_opcode(&opcode) =>
                    {
                        Some(2)
                    }
                    _ => None,
                };
                if literal.is_none() && (arity.is_none() || arity != Some(arguments.len())) {
                    return error(
                        *line,
                        "invalid_expression",
                        format!("unsupported expression {expression}"),
                    );
                }
                let output_id = type_id(&kind, *line)?;
                let mut inputs = if let Some(value) = literal {
                    vec![json!({"name":"literal","type_sha256":output_id,"literal":value})]
                } else {
                    let ports = if let Some(names) = crate::recursive_graph_0_4::ports(&opcode) {
                        names.iter().map(|n| (*n).to_owned()).collect::<Vec<_>>()
                    } else if opcode == "call.table" {
                        std::iter::once("selector".to_owned())
                            .chain((0..arguments.len() - 1).map(|i| format!("arg{i:04}")))
                            .collect::<Vec<_>>()
                    } else if opcode == "call.pure" {
                        (0..arguments.len())
                            .map(|i| format!("arg{i:04}"))
                            .collect::<Vec<_>>()
                    } else if opcode == "array.make" || opcode == "tuple.make" {
                        (0..arguments.len())
                            .map(|i| format!("item{i:04}"))
                            .collect::<Vec<_>>()
                    } else if opcode == "record.make" {
                        parse_structured_type(&kind, *line)?["fields"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .map(|field| field["name"].as_str().unwrap().to_owned())
                            .collect::<Vec<_>>()
                    } else if matches!(
                        opcode.as_str(),
                        "result.ok" | "result.error" | "option.some" | "variant.make"
                    ) {
                        vec!["payload".into()]
                    } else if arity == Some(0) {
                        vec![]
                    } else if arity == Some(1) {
                        vec!["value".into()]
                    } else if arity == Some(2) {
                        vec!["left".into(), "right".into()]
                    } else {
                        vec!["condition".into(), "if_true".into(), "if_false".into()]
                    };
                    let mut values = Vec::new();
                    for (port, arg) in ports.into_iter().zip(arguments) {
                        let Some((arg_kind, source)) = available.get(&arg) else {
                            return error(*line, "unknown_value", format!("unknown value {arg}"));
                        };
                        values.push(json!({
                            "name":port,
                            "type_sha256":type_id(arg_kind,*line)?,
                            "source":source
                        }));
                    }
                    values
                };
                inputs.sort_by_key(|v| v["name"].as_str().unwrap().to_owned());
                let mut operation = json!({
                    "id":name,
                    "op":opcode,
                    "inputs":inputs,
                    "outputs":[{"name":"value","type_sha256":output_id}],
                    "effects":[]
                });
                if let Some(value) = callee {
                    if !signatures.contains_key(&value) {
                        return error(*line, "unknown_callee", format!("unknown callee {value}"));
                    }
                    operation["callee"] = json!(value);
                }
                if let Some(value) = table {
                    operation["callees"] = json!(value);
                }
                if let Some(value) = selector {
                    operation["selector"] = value;
                }
                operations.push(operation);
                available.insert(name.clone(), (kind, format!("{name}:value")));
            }
            let (line, term) = block.statements.last().unwrap();
            let edge = |name: &str| -> FrontendResult<Value> {
                let Some((kind, source)) = available.get(name) else {
                    return error(*line, "unknown_value", format!("unknown value {name}"));
                };
                Ok(json!({
                    "type_sha256":type_id(kind,*line)?,
                    "source":source
                }))
            };
            let terminator = if let Some(value) = term.strip_prefix("return ") {
                let value = value.trim();
                let returned = edge(value)?;
                if available.get(value).map(|v| v.0.as_str()) != Some(function.result_text.as_str())
                {
                    return error(
                        *line,
                        "return_type_mismatch",
                        "return type differs from function",
                    );
                }
                json!({"kind":"return","value":returned})
            } else if term.starts_with("jump ") {
                let (name, values) = target(term, "jump ", *line)?;
                json!({
                    "kind":"jump",
                    "target":name,
                    "arguments":values.iter().map(|v|edge(v)).collect::<FrontendResult<Vec<_>>>()?
                })
            } else if let Some(rest) = term.strip_prefix("branch ") {
                let Some((condition, rest)) = rest.split_once(" then ") else {
                    return error(*line, "invalid_terminator", "branch then missing");
                };
                let Some((left, right)) = rest.split_once(" else ") else {
                    return error(*line, "invalid_terminator", "branch else missing");
                };
                let (true_target, true_args) = target(&format!("target {left}"), "target ", *line)?;
                let (false_target, false_args) =
                    target(&format!("target {right}"), "target ", *line)?;
                json!({
                    "kind":"branch",
                    "condition":edge(condition)?,
                    "true_target":true_target,
                    "true_arguments":true_args.iter().map(|v|edge(v)).collect::<FrontendResult<Vec<_>>>()?,
                    "false_target":false_target,
                    "false_arguments":false_args.iter().map(|v|edge(v)).collect::<FrontendResult<Vec<_>>>()?
                })
            } else {
                return error(
                    *line,
                    "invalid_terminator",
                    "expected return, jump, or branch",
                );
            };
            blocks.push(json!({
                "name":block.name,
                "parameters":block.parameters.iter().zip(&wire_names).map(|(v, wire_name)|Ok(json!({
                    "name":wire_name,
                    "type_sha256":type_id(&v.type_text,block.line)?
                }))).collect::<FrontendResult<Vec<_>>>()?,
                "operations":operations,
                "terminator":terminator
            }));
        }
        blocks.sort_by_key(|v| v["name"].as_str().unwrap().to_owned());
        let mut body = json!({
            "schema":"ailig.structured-function-body/0.3",
            "interface":interface,
            "function":function.name,
            "entry_block":"entry",
            "blocks":blocks,
            "read_only":true
        });
        body["body_sha256"] =
            json!(crate::canonical_hash(&body).map_err(|e| semantic_error(function.line, e))?);
        crate::validate_structured_function_body_0_3(&body)
            .map_err(|e| semantic_error(function.line, e))?;
        bodies.insert(function.name.clone(), body);
    }
    let body_values = functions
        .iter()
        .map(|v| bodies[&v.name].clone())
        .collect::<Vec<_>>();
    let entrypoints = functions
        .iter()
        .filter(|v| v.exported)
        .map(|v| v.name.clone())
        .collect::<Vec<_>>();
    let mut linked = json!({
        "schema":"ailig.structured-linked-module/0.3",
        "interface":interface,
        "bodies":body_values,
        "entrypoints":entrypoints,
        "read_only":true
    });
    linked["linked_sha256"] =
        json!(crate::canonical_hash(&linked).map_err(|e| semantic_error(1, e))?);
    crate::validate_structured_linked_module_0_3(&linked).map_err(|e| semantic_error(1, e))?;
    Ok((interface, bodies, linked))
}

pub fn format_g_structured_0_3(source: &str) -> FrontendResult<String> {
    compile_g_structured_0_3(source)?;
    let expanded = crate::source_alias_0_4::expand(source)?;
    let lines = source_lines(&expanded.source);
    let mut output = vec![
        "ailig 0.3".into(),
        lines[1].1.clone(),
        "profile pure".into(),
    ];
    output.extend(crate::source_alias_0_4::declarations(&expanded.definitions));
    for (_, text) in &lines[3..] {
        if text == "end" || text.starts_with("export fn ") || text.starts_with("fn ") {
            output.push(text.clone())
        } else if text.starts_with("block ") {
            output.push(format!("  {text}"))
        } else {
            output.push(format!("    {text}"))
        }
    }
    let formatted = output.join("\n") + "\n";
    if !expanded.definitions.is_empty() && formatted.len() > 1048576 {
        crate::source_alias_0_4::compact(source)
    } else {
        Ok(formatted)
    }
}
