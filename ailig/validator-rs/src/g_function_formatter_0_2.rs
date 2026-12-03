use crate::g_function_parser_0_2::{parse_g_function_semantic_0_2, parse_module_set_source};
use crate::semantic_ir::{Literal, Opcode, SemanticFunctionModule};
use crate::{GFunctionDiagnostic, Result};

fn source_name(source: &str) -> &str {
    source.strip_prefix("param:").unwrap_or(source)
}

pub fn format_g_function_0_2(source: &str) -> std::result::Result<String, GFunctionDiagnostic> {
    let module = parse_g_function_semantic_0_2(source)?;
    Ok(format_semantic_function_module_0_2(&module).expect("validated semantic module"))
}

/// Canonicalize one source in a linked module set while preserving imports.
pub fn format_g_module_source_0_2(
    source: &str,
) -> std::result::Result<String, GFunctionDiagnostic> {
    let parsed = parse_module_set_source(source)?;
    let mut lines = vec!["ailig 0.2".to_owned(), format!("module {}", parsed.module)];
    lines.extend(parsed.imports.iter().map(|item| {
        format!(
            "import {}::{} as {}",
            item.module, item.function, item.alias
        )
    }));
    lines.push("profile pure".to_owned());
    for (header, body) in &parsed.sections {
        lines.push(header.text.clone());
        lines.extend(body.iter().map(|line| format!("  {}", line.text)));
        lines.push("end".to_owned());
    }
    Ok(lines.join("\n") + "\n")
}

pub fn format_semantic_function_module_0_2(module: &SemanticFunctionModule) -> Result<String> {
    module.validate()?;
    let mut lines = vec![
        "ailig 0.2".to_owned(),
        format!("module {}", module.id),
        "profile pure".to_owned(),
    ];
    for name in &module.function_order {
        let function = module
            .functions
            .get(name)
            .ok_or("formatter function missing")?;
        let parameters = function
            .parameters
            .iter()
            .map(|item| format!("{}:{}", item.name, item.value_type.as_str()))
            .collect::<Vec<_>>()
            .join(", ");
        lines.push(format!(
            "{}fn {}({}) -> {}",
            if function.exported { "export " } else { "" },
            function.name,
            parameters,
            function.result_type.as_str()
        ));
        for id in &function.operation_order {
            let operation = function
                .operations
                .get(id)
                .ok_or("formatter operation missing")?;
            if operation.opcode == Opcode::Return {
                let source = operation.inputs[0]
                    .source
                    .as_deref()
                    .ok_or("return source missing")?;
                lines.push(format!("  return {}", source_name(source)));
                continue;
            }
            let output = operation
                .outputs
                .first()
                .ok_or("operation output missing")?;
            let expression = match operation.opcode {
                Opcode::ConstInt => match output.literal.as_ref() {
                    Some(Literal::Integer(value)) => value.to_string(),
                    _ => return Err("integer literal missing".into()),
                },
                Opcode::ConstBool => match output.literal.as_ref() {
                    Some(Literal::Bool(value)) => value.to_string(),
                    _ => return Err("boolean literal missing".into()),
                },
                Opcode::CallPure => format!(
                    "call {} {}",
                    operation.callee.as_deref().ok_or("callee missing")?,
                    operation
                        .inputs
                        .iter()
                        .map(|port| source_name(port.source.as_deref().unwrap_or("")))
                        .collect::<Vec<_>>()
                        .join(" ")
                )
                .trim_end()
                .to_owned(),
                _ => format!(
                    "{} {}",
                    operation.opcode.as_str(),
                    operation
                        .inputs
                        .iter()
                        .map(|port| source_name(port.source.as_deref().unwrap_or("")))
                        .collect::<Vec<_>>()
                        .join(" ")
                ),
            };
            lines.push(format!(
                "  let {}:{} = {}",
                operation.id,
                output.value_type.as_str(),
                expression
            ));
        }
        lines.push("end".to_owned());
    }
    Ok(lines.join("\n") + "\n")
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::compile_g_function_0_2;

    #[test]
    fn formatting_is_idempotent_and_removes_nonsemantic_layout() {
        let source = "# heading\r\nailig 0.2\r\nmodule app.format\r\nprofile pure\r\n\r\nexport fn main() -> i64\r\n    let answer:i64 = 42\r\n    return answer\r\nend\r\n";
        let formatted = format_g_function_0_2(source).unwrap();
        assert_eq!(format_g_function_0_2(&formatted).unwrap(), formatted);
        assert!(!formatted.contains('#'));
        assert!(formatted.contains("  let answer:i64 = 42\n"));
    }

    #[test]
    fn formatting_preserves_function_module_semantics() {
        let source = include_str!("../../examples/calculator_module.ailig");
        let formatted = format_g_function_0_2(source).unwrap();
        assert_eq!(
            compile_g_function_0_2(source).unwrap(),
            compile_g_function_0_2(&formatted).unwrap()
        );
        assert_eq!(format_g_function_0_2(&formatted).unwrap(), formatted);
    }

    #[test]
    fn formatting_preserves_canonical_imports() {
        let source = "# layout\nailig 0.2\nmodule app.main\nimport library.answer::answer as answer\nprofile pure\nexport fn main() -> i64\n    let value:i64 = call answer\n    return value\nend\n";
        let formatted = format_g_module_source_0_2(source).unwrap();
        assert!(formatted.contains("import library.answer::answer as answer\n"));
        assert!(formatted.contains("  let value:i64 = call answer\n"));
        assert_eq!(format_g_module_source_0_2(&formatted).unwrap(), formatted);
    }
}
