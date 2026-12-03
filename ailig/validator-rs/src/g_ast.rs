//! Typed, source-located AST for the human-oriented AILIG-G bootstrap syntax.

pub(crate) const AST_VERSION: &str = "ailig.g-ast/0.1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct SourceSpan {
    pub line: usize,
    pub column: usize,
    pub end_column: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum AstValueType {
    I32,
    I64,
    Bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum AstLiteral {
    Integer(String),
    Bool(bool),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum ExpressionKind {
    Literal(AstLiteral),
    Call {
        operation: String,
        arguments: Vec<String>,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct Expression {
    pub kind: ExpressionKind,
    pub span: SourceSpan,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum Statement {
    Let {
        name: String,
        value_type: AstValueType,
        expression: Expression,
        span: SourceSpan,
    },
    Return {
        value: String,
        span: SourceSpan,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct AstModule {
    pub schema: &'static str,
    pub id: String,
    pub statements: Vec<Statement>,
    pub span: SourceSpan,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct AstError {
    pub line: usize,
    pub column: Option<usize>,
    pub end_column: Option<usize>,
    pub code: &'static str,
    pub message: String,
}

impl AstError {
    pub(crate) fn at(span: SourceSpan, code: &'static str, message: impl Into<String>) -> Self {
        Self {
            line: span.line,
            column: Some(span.column),
            end_column: Some(span.end_column),
            code,
            message: message.into(),
        }
    }
}

fn valid_identifier(text: &str) -> bool {
    let mut chars = text.chars();
    matches!(chars.next(), Some('a'..='z'))
        && text.len() <= 96
        && chars.all(|character| {
            character.is_ascii_lowercase()
                || character.is_ascii_digit()
                || "._-".contains(character)
        })
}

fn integer_token(text: &str) -> bool {
    let digits = text.strip_prefix('-').unwrap_or(text);
    !digits.is_empty() && digits.bytes().all(|byte| byte.is_ascii_digit())
}

fn span(line: usize, column: usize, text: &str) -> SourceSpan {
    SourceSpan {
        line,
        column,
        end_column: column + text.chars().count(),
    }
}

#[cfg(test)]
pub(crate) fn parse_g_ast(source: &str) -> Result<AstModule, AstError> {
    parse_g_ast_with(source, |_| Ok(()))
}

pub(crate) fn parse_g_ast_with(
    source: &str,
    mut visit: impl FnMut(&Statement) -> Result<(), AstError>,
) -> Result<AstModule, AstError> {
    let lines: Vec<(usize, usize, &str)> = source
        .lines()
        .enumerate()
        .filter_map(|(index, raw)| {
            let trimmed = raw.trim();
            (!trimmed.is_empty() && !trimmed.starts_with('#')).then_some((
                index + 1,
                raw.get(..raw.find(trimmed).unwrap_or(0))
                    .unwrap_or("")
                    .chars()
                    .count()
                    + 1,
                trimmed,
            ))
        })
        .collect();
    if lines.len() < 4 || lines[0].2 != "ailig 0.1" {
        let location = lines
            .first()
            .map_or_else(|| span(1, 1, ""), |line| span(line.0, line.1, line.2));
        return Err(AstError::at(
            location,
            "invalid_header",
            "expected 'ailig 0.1'",
        ));
    }
    let module_id = lines[1]
        .2
        .strip_prefix("module ")
        .ok_or_else(|| {
            AstError::at(
                span(lines[1].0, lines[1].1, lines[1].2),
                "missing_module",
                "expected module declaration",
            )
        })?
        .trim();
    if !valid_identifier(module_id) {
        return Err(AstError::at(
            span(lines[1].0, lines[1].1, lines[1].2),
            "invalid_identifier",
            "invalid module identifier",
        ));
    }
    if lines[2].2 != "profile pure" {
        return Err(AstError::at(
            span(lines[2].0, lines[2].1, lines[2].2),
            "unsupported_profile",
            "bootstrap AILIG-G accepts only 'profile pure'",
        ));
    }

    let mut statements = Vec::new();
    let mut returned = false;
    for (line_number, column, line) in &lines[3..] {
        let statement_span = span(*line_number, *column, line);
        if let Some(declaration) = line.strip_prefix("let ") {
            if returned {
                return Err(AstError::at(
                    statement_span,
                    "statement_after_return",
                    "statement after return",
                ));
            }
            let (binding, expression_text) = declaration.split_once(" = ").ok_or_else(|| {
                AstError::at(
                    statement_span,
                    "invalid_declaration",
                    "invalid let statement",
                )
            })?;
            let (name, value_type_text) = binding.split_once(':').ok_or_else(|| {
                AstError::at(
                    statement_span,
                    "invalid_declaration",
                    "invalid let statement",
                )
            })?;
            if !valid_identifier(name) {
                return Err(AstError::at(
                    statement_span,
                    "invalid_declaration",
                    "invalid let statement",
                ));
            }
            let value_type = match value_type_text {
                "i32" => AstValueType::I32,
                "i64" => AstValueType::I64,
                "bool" => AstValueType::Bool,
                _ => {
                    return Err(AstError::at(
                        statement_span,
                        "invalid_declaration",
                        "invalid let statement",
                    ));
                }
            };
            let tokens: Vec<&str> = expression_text.split_whitespace().collect();
            let kind = if tokens.len() == 1
                && (matches!(tokens[0], "true" | "false") || integer_token(tokens[0]))
            {
                ExpressionKind::Literal(match tokens[0] {
                    "true" => AstLiteral::Bool(true),
                    "false" => AstLiteral::Bool(false),
                    integer => AstLiteral::Integer(integer.to_owned()),
                })
            } else {
                let operation = tokens.first().ok_or_else(|| {
                    AstError::at(
                        statement_span,
                        "invalid_declaration",
                        "invalid let statement",
                    )
                })?;
                ExpressionKind::Call {
                    operation: (*operation).to_owned(),
                    arguments: tokens[1..]
                        .iter()
                        .map(|value| (*value).to_owned())
                        .collect(),
                }
            };
            let expression_column = *column
                + line
                    .get(..line.find(expression_text).unwrap_or(0))
                    .unwrap_or("")
                    .chars()
                    .count();
            statements.push(Statement::Let {
                name: name.to_owned(),
                value_type,
                expression: Expression {
                    kind,
                    span: span(*line_number, expression_column, expression_text),
                },
                span: statement_span,
            });
            visit(statements.last().expect("statement was just inserted"))?;
        } else if let Some(value) = line.strip_prefix("return ") {
            if returned {
                return Err(AstError::at(
                    statement_span,
                    "duplicate_return",
                    "duplicate return",
                ));
            }
            statements.push(Statement::Return {
                value: value.trim().to_owned(),
                span: statement_span,
            });
            visit(statements.last().expect("statement was just inserted"))?;
            returned = true;
        } else {
            return Err(AstError::at(
                statement_span,
                "unknown_statement",
                "unknown statement",
            ));
        }
    }
    if !returned {
        let location = lines
            .last()
            .map_or_else(|| span(1, 1, ""), |line| span(line.0, line.1, line.2));
        return Err(AstError::at(location, "missing_return", "missing return"));
    }
    Ok(AstModule {
        schema: AST_VERSION,
        id: module_id.to_owned(),
        statements,
        span: span(lines[1].0, lines[1].1, lines[1].2),
    })
}

#[cfg(test)]
mod tests {
    use super::{AST_VERSION, ExpressionKind, Statement, parse_g_ast};

    #[test]
    fn preserves_source_locations_for_typed_nodes() {
        let source = "ailig 0.1\n  module tests.locations\nprofile pure\n    let answer:i32 = 42\n    return answer\n";
        let module = parse_g_ast(source).expect("valid AST");
        assert_eq!(module.schema, AST_VERSION);
        assert_eq!(module.span.line, 2);
        assert_eq!(module.span.column, 3);
        let Statement::Let {
            expression, span, ..
        } = &module.statements[0]
        else {
            panic!("expected let");
        };
        assert_eq!((span.line, span.column), (4, 5));
        assert_eq!((expression.span.line, expression.span.column), (4, 22));
        assert!(matches!(expression.kind, ExpressionKind::Literal(_)));
    }
}
