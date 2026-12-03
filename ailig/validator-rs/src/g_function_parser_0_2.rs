//! Direct Rust frontend for typed, pure AILIG-G 0.2 functions.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::Value;
use sha2::{Digest, Sha256};

use crate::{
    canonical_hash, encode_function_module_0_2,
    semantic_ir::{
        Literal, Opcode, Operation, Port, SemanticFunction, SemanticFunctionModule,
        SemanticParameter, ValueType,
    },
};

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GFunctionDiagnostic {
    pub code: String,
    pub line: usize,
    pub column: usize,
    pub end_column: usize,
    pub message: String,
}

impl GFunctionDiagnostic {
    pub fn as_value(&self) -> Value {
        serde_json::json!({
            "schema": "ailig.diagnostic/0.1",
            "phase": "g-parse", "code": self.code, "line": self.line,
            "column": self.column, "end_column": self.end_column,
            "message": self.message,
        })
    }
}

#[derive(Clone, Debug)]
pub(crate) struct Line {
    pub(crate) number: usize,
    pub(crate) column: usize,
    pub(crate) text: String,
}

#[derive(Clone)]
struct Signature {
    exported: bool,
    name: String,
    parameters: Vec<SemanticParameter>,
    result_type: ValueType,
}

fn fail(line: &Line, code: &str, message: impl Into<String>) -> GFunctionDiagnostic {
    GFunctionDiagnostic {
        code: code.to_owned(),
        line: line.number,
        column: line.column,
        end_column: line.column + line.text.len(),
        message: message.into(),
    }
}

fn fail_from_source(source: &str, code: &str, message: impl Into<String>) -> GFunctionDiagnostic {
    fail(
        &Line {
            number: 1,
            column: 1,
            text: source.lines().next().unwrap_or("").trim().to_owned(),
        },
        code,
        message,
    )
}

fn identifier(text: &str) -> bool {
    let mut chars = text.chars();
    matches!(chars.next(), Some('a'..='z'))
        && text.len() <= 96
        && chars
            .all(|item| item.is_ascii_lowercase() || item.is_ascii_digit() || "._-".contains(item))
}

fn value_type(text: &str) -> Option<ValueType> {
    match text {
        "i32" => Some(ValueType::I32),
        "i64" => Some(ValueType::I64),
        "bool" => Some(ValueType::Bool),
        _ => None,
    }
}

fn integer_token(text: &str) -> bool {
    let digits = text.strip_prefix('-').unwrap_or(text);
    !digits.is_empty() && digits.bytes().all(|item| item.is_ascii_digit())
}

fn parse_signature(line: &Line) -> Result<Signature, GFunctionDiagnostic> {
    let (exported, declaration) = if let Some(rest) = line.text.strip_prefix("export fn ") {
        (true, rest)
    } else if let Some(rest) = line.text.strip_prefix("fn ") {
        (false, rest)
    } else {
        return Err(fail(
            line,
            "invalid_function",
            "invalid function declaration",
        ));
    };
    let (head, result) = declaration
        .rsplit_once(" -> ")
        .ok_or_else(|| fail(line, "invalid_function", "invalid function declaration"))?;
    let open = head
        .find('(')
        .ok_or_else(|| fail(line, "invalid_function", "invalid function declaration"))?;
    if !head.ends_with(')') {
        return Err(fail(
            line,
            "invalid_function",
            "invalid function declaration",
        ));
    }
    let name = &head[..open];
    if !identifier(name) {
        return Err(fail(
            line,
            "invalid_function",
            "invalid function declaration",
        ));
    }
    let result_type = value_type(result)
        .ok_or_else(|| fail(line, "invalid_function", "invalid function declaration"))?;
    let raw = &head[open + 1..head.len() - 1];
    let mut parameters = Vec::new();
    if !raw.trim().is_empty() {
        for item in raw.split(',') {
            let (name, kind) = item
                .trim()
                .split_once(':')
                .ok_or_else(|| fail(line, "invalid_parameter", "invalid function parameter"))?;
            if !identifier(name)
                || name.contains('.')
                || name.contains('-')
                || value_type(kind).is_none()
            {
                return Err(fail(
                    line,
                    "invalid_parameter",
                    "invalid function parameter",
                ));
            }
            parameters.push(SemanticParameter {
                name: name.to_owned(),
                value_type: value_type(kind).expect("checked"),
            });
        }
    }
    let names: Vec<_> = parameters.iter().map(|item| item.name.as_str()).collect();
    if names.windows(2).any(|pair| pair[0] >= pair[1]) {
        return Err(fail(
            line,
            "noncanonical_parameters",
            "parameters must be unique and sorted",
        ));
    }
    Ok(Signature {
        exported,
        name: name.to_owned(),
        parameters,
        result_type,
    })
}

fn output(name: &str, kind: ValueType, literal: Option<Literal>) -> Port {
    Port {
        name: name.to_owned(),
        value_type: kind,
        source: None,
        literal,
    }
}

fn input(name: &str, kind: ValueType, source: &str) -> Port {
    Port {
        name: name.to_owned(),
        value_type: kind,
        source: Some(source.to_owned()),
        literal: None,
    }
}

fn compile_function(
    header: &Line,
    body: &[Line],
    signatures: &BTreeMap<String, Signature>,
) -> Result<SemanticFunction, GFunctionDiagnostic> {
    let signature = parse_signature(header)?;
    let mut values: BTreeMap<String, (ValueType, String)> = signature
        .parameters
        .iter()
        .map(|item| {
            (
                item.name.clone(),
                (item.value_type, format!("param:{}", item.name)),
            )
        })
        .collect();
    let mut order = Vec::new();
    let mut operations = BTreeMap::new();
    let mut returned = false;
    for line in body {
        let operation = if let Some(declaration) = line.text.strip_prefix("let ") {
            if returned {
                return Err(fail(
                    line,
                    "statement_after_return",
                    "statement after return",
                ));
            }
            let (binding, expression) = declaration
                .split_once(" = ")
                .ok_or_else(|| fail(line, "invalid_declaration", "invalid let statement"))?;
            let (name, kind) = binding
                .split_once(':')
                .ok_or_else(|| fail(line, "invalid_declaration", "invalid let statement"))?;
            let kind = value_type(kind)
                .ok_or_else(|| fail(line, "invalid_declaration", "invalid let statement"))?;
            if !identifier(name) {
                return Err(fail(line, "invalid_declaration", "invalid let statement"));
            }
            if values.contains_key(name) {
                return Err(fail(
                    line,
                    "duplicate_value",
                    format!("duplicate value {name}"),
                ));
            }
            let tokens: Vec<_> = expression.split_whitespace().collect();
            let operation = if tokens.len() == 1
                && (tokens[0] == "true" || tokens[0] == "false" || integer_token(tokens[0]))
            {
                let (opcode, literal) = if tokens[0] == "true" || tokens[0] == "false" {
                    if kind != ValueType::Bool {
                        return Err(fail(
                            line,
                            "literal_type_mismatch",
                            "literal does not match declared type",
                        ));
                    }
                    (Opcode::ConstBool, Literal::Bool(tokens[0] == "true"))
                } else {
                    if kind == ValueType::Bool {
                        return Err(fail(
                            line,
                            "literal_type_mismatch",
                            "literal does not match declared type",
                        ));
                    }
                    let value = tokens[0].parse::<i64>().map_err(|_| {
                        fail(
                            line,
                            "literal_out_of_range",
                            format!("literal outside {} range", kind.as_str()),
                        )
                    })?;
                    if kind == ValueType::I32 && i32::try_from(value).is_err() {
                        return Err(fail(
                            line,
                            "literal_out_of_range",
                            "literal outside i32 range",
                        ));
                    }
                    (Opcode::ConstInt, Literal::Integer(value))
                };
                Operation {
                    id: name.to_owned(),
                    opcode,
                    inputs: vec![],
                    outputs: vec![output(name, kind, Some(literal))],
                    callee: None,
                }
            } else if tokens.first() == Some(&"call") {
                let callee = tokens
                    .get(1)
                    .and_then(|name| signatures.get(*name))
                    .ok_or_else(|| fail(line, "unknown_callee", "unknown call target"))?;
                if tokens.len() != callee.parameters.len() + 2 {
                    return Err(fail(
                        line,
                        "wrong_arity",
                        format!("call {} has wrong arity", callee.name),
                    ));
                }
                let mut inputs = Vec::new();
                for (parameter, argument) in callee.parameters.iter().zip(&tokens[2..]) {
                    let Some((argument_type, source)) = values.get(*argument) else {
                        return Err(fail(
                            line,
                            "call_type_mismatch",
                            format!("argument {argument} differs from {}", callee.name),
                        ));
                    };
                    if *argument_type != parameter.value_type {
                        return Err(fail(
                            line,
                            "call_type_mismatch",
                            format!("argument {argument} differs from {}", callee.name),
                        ));
                    }
                    inputs.push(input(&parameter.name, parameter.value_type, source));
                }
                if kind != callee.result_type {
                    return Err(fail(
                        line,
                        "call_type_mismatch",
                        "call result differs from declaration",
                    ));
                }
                Operation {
                    id: name.to_owned(),
                    opcode: Opcode::CallPure,
                    inputs,
                    outputs: vec![output(name, kind, None)],
                    callee: Some(tokens[1].to_owned()),
                }
            } else {
                let (opcode, arity, port_names) = match tokens.first().copied() {
                    Some("arith.add") => (Opcode::Add, 2, &["left", "right"][..]),
                    Some("arith.sub") => (Opcode::Subtract, 2, &["left", "right"][..]),
                    Some("arith.mul") => (Opcode::Multiply, 2, &["left", "right"][..]),
                    Some("cmp.eq") => (Opcode::Equal, 2, &["left", "right"][..]),
                    Some("cmp.lt") => (Opcode::LessThan, 2, &["left", "right"][..]),
                    Some("value.select") => {
                        (Opcode::Select, 3, &["condition", "if_true", "if_false"][..])
                    }
                    Some(other) => {
                        return Err(fail(
                            line,
                            "unknown_operation",
                            format!("unsupported expression {other}"),
                        ));
                    }
                    None => return Err(fail(line, "unknown_operation", "unsupported expression")),
                };
                if tokens.len() != arity + 1 {
                    return Err(fail(
                        line,
                        "wrong_arity",
                        format!("invalid arguments for {}", tokens[0]),
                    ));
                }
                let mut inputs = Vec::new();
                for (port_name, argument) in port_names.iter().zip(&tokens[1..]) {
                    let (argument_type, source) = values.get(*argument).ok_or_else(|| {
                        fail(line, "unknown_value", format!("unknown value {argument}"))
                    })?;
                    inputs.push(input(port_name, *argument_type, source));
                }
                Operation {
                    id: name.to_owned(),
                    opcode,
                    inputs,
                    outputs: vec![output(name, kind, None)],
                    callee: None,
                }
            };
            values.insert(name.to_owned(), (kind, name.to_owned()));
            operation
        } else if let Some(name) = line.text.strip_prefix("return ") {
            if returned {
                return Err(fail(line, "invalid_return", "invalid return"));
            }
            let (kind, source) = values
                .get(name.trim())
                .ok_or_else(|| fail(line, "invalid_return", "invalid return"))?;
            if *kind != signature.result_type {
                return Err(fail(
                    line,
                    "return_type_mismatch",
                    "return type differs from function",
                ));
            }
            returned = true;
            Operation {
                id: "return".to_owned(),
                opcode: Opcode::Return,
                inputs: vec![input("value", *kind, source)],
                outputs: vec![],
                callee: None,
            }
        } else {
            return Err(fail(line, "unknown_statement", "unknown statement"));
        };
        order.push(operation.id.clone());
        operations.insert(operation.id.clone(), operation);
    }
    if !returned {
        return Err(fail(header, "missing_return", "missing return"));
    }
    Ok(SemanticFunction {
        name: signature.name,
        exported: signature.exported,
        parameters: signature.parameters,
        result_type: signature.result_type,
        operation_order: order,
        operations,
    })
}

pub fn compile_g_function_0_2(
    source: &str,
) -> Result<(Value, BTreeMap<String, Value>), GFunctionDiagnostic> {
    let module = parse_g_function_semantic_0_2(source)?;
    encode_function_module_0_2(&module)
        .map_err(|message| fail_from_source(source, "semantic_error", message))
}

pub(crate) fn parse_g_function_semantic_0_2(
    source: &str,
) -> Result<SemanticFunctionModule, GFunctionDiagnostic> {
    let lines: Vec<Line> = source
        .lines()
        .enumerate()
        .filter_map(|(index, raw)| {
            let text = raw.trim();
            (!text.is_empty() && !raw.trim_start().starts_with('#')).then(|| Line {
                number: index + 1,
                column: raw.len() - raw.trim_start().len() + 1,
                text: text.to_owned(),
            })
        })
        .collect();
    let first = lines.first().cloned().unwrap_or(Line {
        number: 1,
        column: 1,
        text: String::new(),
    });
    if lines.len() < 6 || first.text != "ailig 0.2" {
        return Err(fail(&first, "invalid_header", "expected 'ailig 0.2'"));
    }
    let module_id = lines[1]
        .text
        .strip_prefix("module ")
        .ok_or_else(|| fail(&lines[1], "missing_module", "expected module declaration"))?;
    if !identifier(module_id) {
        return Err(fail(
            &lines[1],
            "invalid_identifier",
            "invalid module identifier",
        ));
    }
    if lines[2].text != "profile pure" {
        return Err(fail(
            &lines[2],
            "unsupported_profile",
            "expected 'profile pure'",
        ));
    }
    let mut sections: Vec<(Line, Vec<Line>)> = Vec::new();
    let mut index = 3;
    while index < lines.len() {
        parse_signature(&lines[index])?;
        let end = (index + 1..lines.len())
            .find(|item| lines[*item].text == "end")
            .ok_or_else(|| fail(&lines[index], "missing_end", "missing function end"))?;
        sections.push((lines[index].clone(), lines[index + 1..end].to_vec()));
        index = end + 1;
    }
    let mut signatures = BTreeMap::new();
    let mut order = Vec::new();
    for (header, _) in &sections {
        let signature = parse_signature(header)?;
        if signatures.contains_key(&signature.name) {
            return Err(fail(
                header,
                "duplicate_function",
                format!("duplicate function {}", signature.name),
            ));
        }
        order.push(signature.name.clone());
        signatures.insert(signature.name.clone(), signature);
    }
    let sorted: Vec<_> = signatures.keys().cloned().collect();
    if order != sorted {
        return Err(fail(
            &sections[0].0,
            "noncanonical_functions",
            "functions must be sorted",
        ));
    }
    let mut functions = BTreeMap::new();
    for (header, body) in &sections {
        let function = compile_function(header, body, &signatures)?;
        functions.insert(function.name.clone(), function);
    }
    let module = SemanticFunctionModule {
        id: module_id.to_owned(),
        function_order: order,
        functions,
    };
    module
        .validate()
        .map_err(|message| fail(&sections[0].0, "semantic_error", message))?;
    Ok(module)
}

#[derive(Clone)]
pub(crate) struct ModuleImport {
    pub(crate) module: String,
    pub(crate) function: String,
    pub(crate) alias: String,
}

pub(crate) struct ParsedModuleSetSource {
    pub(crate) module: String,
    pub(crate) imports: Vec<ModuleImport>,
    pub(crate) sections: Vec<(Line, Vec<Line>)>,
    signatures: BTreeMap<String, Signature>,
    exports: BTreeSet<String>,
}

pub(crate) fn parse_module_set_source(
    source: &str,
) -> Result<ParsedModuleSetSource, GFunctionDiagnostic> {
    let lines: Vec<Line> = source
        .lines()
        .enumerate()
        .filter_map(|(index, raw)| {
            let text = raw.trim();
            (!text.is_empty() && !raw.trim_start().starts_with('#')).then(|| Line {
                number: index + 1,
                column: raw.len() - raw.trim_start().len() + 1,
                text: text.to_owned(),
            })
        })
        .collect();
    let first = lines.first().cloned().unwrap_or(Line {
        number: 1,
        column: 1,
        text: String::new(),
    });
    if lines.len() < 6 || first.text != "ailig 0.2" {
        return Err(fail(&first, "invalid_header", "expected 'ailig 0.2'"));
    }
    let module = lines[1]
        .text
        .strip_prefix("module ")
        .ok_or_else(|| fail(&lines[1], "missing_module", "expected module declaration"))?;
    if !identifier(module) {
        return Err(fail(
            &lines[1],
            "invalid_identifier",
            "invalid module identifier",
        ));
    }
    let mut index = 2;
    let mut imports = Vec::new();
    while index < lines.len() && lines[index].text.starts_with("import ") {
        let declaration = lines[index].text.strip_prefix("import ").expect("checked");
        let (target, alias) = declaration.split_once(" as ").ok_or_else(|| {
            fail(
                &lines[index],
                "invalid_import",
                "invalid import declaration",
            )
        })?;
        let (target_module, target_function) = target.split_once("::").ok_or_else(|| {
            fail(
                &lines[index],
                "invalid_import",
                "invalid import declaration",
            )
        })?;
        if !identifier(target_module)
            || !identifier(target_function)
            || !identifier(alias)
            || alias.contains('.')
        {
            return Err(fail(
                &lines[index],
                "invalid_import",
                "invalid import declaration",
            ));
        }
        imports.push(ModuleImport {
            module: target_module.to_owned(),
            function: target_function.to_owned(),
            alias: alias.to_owned(),
        });
        index += 1;
    }
    let aliases = imports
        .iter()
        .map(|item| item.alias.clone())
        .collect::<Vec<_>>();
    let canonical_aliases = aliases.iter().cloned().collect::<BTreeSet<_>>();
    if aliases != canonical_aliases.into_iter().collect::<Vec<_>>() {
        return Err(fail(
            imports.first().map_or(&lines[index], |_| &lines[2]),
            "noncanonical_imports",
            "imports must have unique sorted aliases",
        ));
    }
    if index >= lines.len() || lines[index].text != "profile pure" {
        let line = lines
            .get(index)
            .unwrap_or_else(|| lines.last().expect("nonempty"));
        return Err(fail(line, "unsupported_profile", "expected 'profile pure'"));
    }
    index += 1;
    let mut sections = Vec::new();
    while index < lines.len() {
        parse_signature(&lines[index])?;
        let end = (index + 1..lines.len())
            .find(|item| lines[*item].text == "end")
            .ok_or_else(|| fail(&lines[index], "missing_end", "missing function end"))?;
        sections.push((lines[index].clone(), lines[index + 1..end].to_vec()));
        index = end + 1;
    }
    if sections.is_empty() {
        return Err(fail(
            lines.last().expect("nonempty"),
            "missing_function",
            "module requires a function",
        ));
    }
    let mut signatures = BTreeMap::new();
    let mut exports = BTreeSet::new();
    let mut order = Vec::new();
    for (header, _) in &sections {
        let signature = parse_signature(header)?;
        if signatures.contains_key(&signature.name) {
            return Err(fail(
                header,
                "duplicate_function",
                format!("duplicate function {}", signature.name),
            ));
        }
        if signature.exported {
            exports.insert(signature.name.clone());
        }
        order.push(signature.name.clone());
        signatures.insert(signature.name.clone(), signature);
    }
    if order != signatures.keys().cloned().collect::<Vec<_>>() {
        return Err(fail(
            &sections[0].0,
            "noncanonical_functions",
            "functions must be sorted",
        ));
    }
    Ok(ParsedModuleSetSource {
        module: module.to_owned(),
        imports,
        sections,
        signatures,
        exports,
    })
}

fn module_symbol(module: &str, function: &str) -> String {
    let mut digest = Sha256::new();
    digest.update(module.as_bytes());
    digest.update([0]);
    digest.update(function.as_bytes());
    format!("f-{:x}", digest.finalize())
}

fn visit_imports(
    module: &str,
    edges: &BTreeMap<String, BTreeSet<String>>,
    visiting: &mut BTreeSet<String>,
    visited: &mut BTreeSet<String>,
) -> crate::Result<()> {
    if visiting.contains(module) {
        return Err("module import graph must be acyclic".into());
    }
    if visited.contains(module) {
        return Ok(());
    }
    visiting.insert(module.to_owned());
    for target in &edges[module] {
        visit_imports(target, edges, visiting, visited)?;
    }
    visiting.remove(module);
    visited.insert(module.to_owned());
    Ok(())
}

pub type GModuleSetCompilation02 = (Value, BTreeMap<String, Value>, BTreeMap<String, String>);

pub fn compile_g_module_set_0_2(
    sources: &BTreeMap<String, String>,
    entry_module: &str,
    entrypoint: &str,
) -> crate::Result<GModuleSetCompilation02> {
    if sources.is_empty() {
        return Err("module set must not be empty".into());
    }
    let mut parsed = BTreeMap::new();
    for source in sources.values() {
        let module =
            parse_module_set_source(source).map_err(|error| error.as_value().to_string())?;
        if parsed.insert(module.module.clone(), module).is_some() {
            return Err("duplicate module".into());
        }
    }
    let entry = parsed
        .get(entry_module)
        .ok_or_else(|| format!("entry module {entry_module} is missing"))?;
    if !entry.exports.contains(entrypoint) {
        return Err("entrypoint must be exported by the entry module".into());
    }
    let mut edges = parsed
        .keys()
        .map(|module| (module.clone(), BTreeSet::new()))
        .collect::<BTreeMap<_, _>>();
    let mut resolved = BTreeMap::<String, BTreeMap<String, (String, String)>>::new();
    for (module_id, module) in &parsed {
        let mut aliases = BTreeMap::new();
        for import in &module.imports {
            let target = parsed.get(&import.module).ok_or_else(|| {
                format!(
                    "{module_id}: import {}::{} is not exported",
                    import.module, import.function
                )
            })?;
            if !target.exports.contains(&import.function) {
                return Err(format!(
                    "{module_id}: import {}::{} is not exported",
                    import.module, import.function
                ));
            }
            if module.signatures.contains_key(&import.alias) {
                return Err(format!(
                    "{module_id}: import alias collides with local function"
                ));
            }
            aliases.insert(
                import.alias.clone(),
                (import.module.clone(), import.function.clone()),
            );
            edges
                .get_mut(module_id)
                .expect("module edge")
                .insert(import.module.clone());
        }
        resolved.insert(module_id.clone(), aliases);
    }
    let mut visiting = BTreeSet::new();
    let mut visited = BTreeSet::new();
    for module in parsed.keys() {
        visit_imports(module, &edges, &mut visiting, &mut visited)?;
    }
    let mut symbols = BTreeMap::new();
    for (module_id, module) in &parsed {
        for function in module.signatures.keys() {
            symbols.insert(
                format!("{module_id}::{function}"),
                module_symbol(module_id, function),
            );
        }
    }
    let mut functions = BTreeMap::new();
    for (module_id, module) in &parsed {
        let mut signatures = module.signatures.clone();
        let mut callees = module
            .signatures
            .keys()
            .map(|name| {
                (
                    name.clone(),
                    symbols[&format!("{module_id}::{name}")].clone(),
                )
            })
            .collect::<BTreeMap<_, _>>();
        for (alias, (target_module, target_function)) in &resolved[module_id] {
            signatures.insert(
                alias.clone(),
                parsed[target_module].signatures[target_function].clone(),
            );
            callees.insert(
                alias.clone(),
                symbols[&format!("{target_module}::{target_function}")].clone(),
            );
        }
        for (header, body) in &module.sections {
            let mut function = compile_function(header, body, &signatures)
                .map_err(|error| error.as_value().to_string())?;
            let source_name = function.name.clone();
            for operation in function.operations.values_mut() {
                if let Some(callee) = &operation.callee {
                    operation.callee = Some(
                        callees
                            .get(callee)
                            .ok_or_else(|| format!("unresolved module-set callee {callee}"))?
                            .clone(),
                    );
                }
            }
            function.name = symbols[&format!("{module_id}::{source_name}")].clone();
            function.exported = module_id == entry_module && source_name == entrypoint;
            functions.insert(function.name.clone(), function);
        }
    }
    let module_names = parsed.keys().collect::<Vec<_>>();
    let encoded_names = serde_json::to_string(&module_names).map_err(|error| error.to_string())?;
    let mut digest = Sha256::new();
    digest.update(encoded_names.as_bytes());
    let id = format!("linked-{:x}", digest.finalize());
    let semantic = SemanticFunctionModule {
        id,
        function_order: functions.keys().cloned().collect(),
        functions,
    };
    semantic.validate()?;
    let (interface, bodies) = encode_function_module_0_2(&semantic)?;
    Ok((interface, bodies, symbols))
}

pub fn build_g_module_set_source_map_0_2(
    sources: &BTreeMap<String, String>,
    interface: &Value,
    bodies: &BTreeMap<String, Value>,
    symbols: &BTreeMap<String, String>,
) -> crate::Result<Value> {
    let mut mapped_sources = Vec::new();
    for (path, source) in sources {
        let parsed =
            parse_module_set_source(source).map_err(|error| error.as_value().to_string())?;
        let mut functions = Vec::new();
        for (header, body_lines) in parsed.sections {
            let signature =
                parse_signature(&header).map_err(|error| error.as_value().to_string())?;
            let symbol = symbols
                .get(&format!("{}::{}", parsed.module, signature.name))
                .ok_or("source-map symbol is absent")?;
            let body = bodies.get(symbol).ok_or("source-map body is absent")?;
            let mut operations = Vec::new();
            for line in body_lines {
                let operation_id = if let Some(declaration) = line.text.strip_prefix("let ") {
                    declaration.split_once(':').map(|(name, _)| name)
                } else if line.text.starts_with("return ") {
                    Some("return")
                } else {
                    None
                };
                if let Some(operation_id) = operation_id {
                    operations.push(serde_json::json!({
                        "operation_id": operation_id, "line": line.number,
                        "column": line.column, "end_column": line.column + line.text.len(),
                    }));
                }
            }
            functions.push(serde_json::json!({
                "source_function": signature.name,
                "symbol": symbol,
                "body_sha256": body["body_sha256"],
                "operations": operations,
            }));
        }
        mapped_sources.push(serde_json::json!({
            "path": path,
            "source_sha256": format!("{:x}", Sha256::digest(source.as_bytes())),
            "functions": functions,
        }));
    }
    let mut source_map = serde_json::json!({
        "schema": "ailig.module-set-source-map/0.2",
        "module_sha256": interface["module_sha256"],
        "sources": mapped_sources,
        "read_only": true,
    });
    let identity = canonical_hash(&source_map)?;
    source_map
        .as_object_mut()
        .expect("source map object")
        .insert("source_map_sha256".into(), Value::String(identity));
    Ok(source_map)
}

/// Compiles functional AILIG-G 0.2 and binds every emitted operation to the
/// exact UTF-8 source bytes and source span without invoking another frontend.
pub fn compile_g_function_with_source_map_0_2(
    source: &str,
    source_name: &str,
) -> Result<(Value, BTreeMap<String, Value>, Value), GFunctionDiagnostic> {
    let (interface, bodies) = compile_g_function_0_2(source)?;
    let fallback = Line {
        number: 1,
        column: 1,
        text: source.lines().next().unwrap_or("").trim().to_owned(),
    };
    let mut locations = BTreeMap::<String, Vec<Value>>::new();
    let mut current: Option<String> = None;
    for (index, raw) in source.lines().enumerate() {
        let text = raw.trim();
        if text.is_empty() || raw.trim_start().starts_with('#') {
            continue;
        }
        let line = Line {
            number: index + 1,
            column: raw.len() - raw.trim_start().len() + 1,
            text: text.to_owned(),
        };
        if text.starts_with("fn ") || text.starts_with("export fn ") {
            let signature = parse_signature(&line)?;
            locations.insert(signature.name.clone(), Vec::new());
            current = Some(signature.name);
            continue;
        }
        if text == "end" {
            current = None;
            continue;
        }
        let operation_id = if let Some(declaration) = text.strip_prefix("let ") {
            declaration.split_once(':').map(|(name, _)| name.to_owned())
        } else if text.starts_with("return ") {
            Some("return".to_owned())
        } else {
            None
        };
        if let (Some(function), Some(operation_id)) = (&current, operation_id) {
            locations
                .entry(function.clone())
                .or_default()
                .push(serde_json::json!({
                    "operation_id": operation_id,
                    "line": line.number,
                    "column": line.column,
                    "end_column": line.column + line.text.len(),
                }));
        }
    }
    let function_maps = interface["functions"]
        .as_array()
        .ok_or_else(|| {
            fail(
                &fallback,
                "semantic_error",
                "interface functions are not an array",
            )
        })?
        .iter()
        .map(|function| {
            let name = function["name"].as_str().ok_or_else(|| {
                fail(
                    &fallback,
                    "semantic_error",
                    "interface function has no name",
                )
            })?;
            let body = bodies
                .get(name)
                .ok_or_else(|| fail(&fallback, "semantic_error", format!("missing body {name}")))?;
            Ok(serde_json::json!({
                "function": name,
                "body_sha256": body["body_sha256"],
                "operations": locations.get(name).cloned().unwrap_or_default(),
            }))
        })
        .collect::<Result<Vec<_>, GFunctionDiagnostic>>()?;
    let source_sha256 = format!("{:x}", Sha256::digest(source.as_bytes()));
    let unsigned = serde_json::json!({
        "schema": "ailig.function-source-map/0.2",
        "source": source_name,
        "source_sha256": source_sha256,
        "module_sha256": interface["module_sha256"],
        "functions": function_maps,
        "read_only": true,
    });
    let identity =
        canonical_hash(&unsigned).map_err(|message| fail(&fallback, "semantic_error", message))?;
    let mut source_map = unsigned
        .as_object()
        .cloned()
        .ok_or_else(|| fail(&fallback, "semantic_error", "source map is not an object"))?;
    source_map.insert("source_map_sha256".to_owned(), Value::String(identity));
    Ok((interface, bodies, Value::Object(source_map)))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn compiles_calls_without_python() {
        let source = "ailig 0.2\nmodule tests.calc\nprofile pure\nfn add(left:i64, right:i64) -> i64\nlet answer:i64 = arith.add left right\nreturn answer\nend\nexport fn main(left:i64, right:i64) -> i64\nlet answer:i64 = call add left right\nreturn answer\nend\n";
        let (interface, bodies) = compile_g_function_0_2(source).unwrap();
        assert_eq!(interface["module"], "tests.calc");
        assert_eq!(bodies.len(), 2);
    }

    #[test]
    fn source_map_binds_source_and_operations() {
        let source = "ailig 0.2\nmodule tests.calc\nprofile pure\nexport fn main() -> i64\n  let answer:i64 = 42\n  return answer\nend\n";
        let (_, _, source_map) =
            compile_g_function_with_source_map_0_2(source, "calc.ailig").unwrap();
        assert_eq!(source_map["source"], "calc.ailig");
        assert_eq!(source_map["functions"][0]["operations"][0]["line"], 5);
        assert_eq!(
            source_map["functions"][0]["operations"][1]["operation_id"],
            "return"
        );
    }

    #[test]
    fn compiles_and_executes_imported_function_without_python() {
        let mut sources = BTreeMap::new();
        sources.insert(
            "src/main.ailig".to_owned(),
            "ailig 0.2\nmodule app.main\nimport library.math::add as add\nprofile pure\nexport fn main() -> i64\nlet left:i64 = 20\nlet right:i64 = 22\nlet answer:i64 = call add left right\nreturn answer\nend\n".to_owned(),
        );
        sources.insert(
            "src/math.ailig".to_owned(),
            "ailig 0.2\nmodule library.math\nprofile pure\nexport fn add(left:i64, right:i64) -> i64\nlet answer:i64 = arith.add left right\nreturn answer\nend\n".to_owned(),
        );
        let (interface, bodies, symbols) =
            compile_g_module_set_0_2(&sources, "app.main", "main").unwrap();
        let entrypoint = symbols["app.main::main"].clone();
        let linked = crate::build_linked_module_0_2(
            &interface,
            &bodies,
            Some(std::slice::from_ref(&entrypoint)),
        )
        .unwrap();
        let receipt = crate::execute_linked_module_0_2(&linked, &entrypoint, &[]).unwrap();
        assert_eq!(receipt["result"]["value"], 42);
    }
}
