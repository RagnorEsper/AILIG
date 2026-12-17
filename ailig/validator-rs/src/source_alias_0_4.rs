//! Transparent, module-local aliases; no nominal identity or recursive values.
use crate::g_bounded_parser_0_3::{FrontendResult, error};
use std::collections::BTreeMap;

// Keep physical statement boundaries identical across both frontends.
pub(crate) fn valid_lines(source: &str) -> bool {
    let mut chars = source.chars();
    while let Some(c) = chars.next() {
        match c {
            '\r' if chars.next() != Some('\n') => return false,
            '\u{b}' | '\u{c}' | '\u{1c}'..='\u{1e}' | '\u{85}' | '\u{2028}' | '\u{2029}' => {
                return false;
            }
            _ => {}
        }
    }
    true
}

pub(crate) struct Definition {
    pub name: String,
    pub line: usize,
    pub resolved: String,
    pub original: String,
}
pub(crate) struct Expansion {
    pub source: String,
    pub definitions: Vec<Definition>,
}
fn fail<T>(line: usize, message: &str) -> FrontendResult<T> {
    error(line, "alias_error", message)
}
fn ident(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 96
        && s.as_bytes()[0].is_ascii_lowercase()
        && s.bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || b"._-".contains(&c))
}
fn csv(text: &str, line: usize) -> FrontendResult<Vec<&str>> {
    let mut depth = 0i32;
    let mut start = 0;
    let mut result = Vec::new();
    for (index, c) in text.char_indices() {
        match c {
            '<' => depth += 1,
            '>' => depth -= 1,
            ',' if depth == 0 => {
                result.push(&text[start..index]);
                start = index + 1;
            }
            _ => {}
        }
        if depth < 0 {
            return fail(line, "unbalanced alias type");
        }
    }
    if depth != 0 {
        return fail(line, "unbalanced alias type");
    }
    result.push(&text[start..]);
    if result.iter().any(|s| s.is_empty()) {
        return fail(line, "empty alias type item");
    }
    Ok(result)
}
fn resolve(
    text: &str,
    line: usize,
    aliases: &BTreeMap<String, (usize, String)>,
    memo: &mut BTreeMap<String, String>,
    stack: &mut Vec<String>,
    depth: usize,
) -> FrontendResult<String> {
    if depth >= 128 {
        return fail(line, "alias type depth exceeded");
    }
    if let Some((n, value)) = aliases.get(text) {
        if stack.iter().any(|s| s == text) {
            return fail(line, "cyclic alias definition");
        }
        if let Some(v) = memo.get(text) {
            return Ok(v.clone());
        }
        stack.push(text.into());
        let expanded = resolve(value, *n, aliases, memo, stack, depth + 1)?;
        stack.pop();
        memo.insert(text.into(), expanded.clone());
        return Ok(expanded);
    }
    if !text.contains('<') {
        return Ok(text.into());
    }
    let Some(inner) = text.strip_suffix('>') else {
        return fail(line, "unbalanced alias type");
    };
    let (kind, body) = inner.split_once('<').unwrap();
    let mut items = Vec::new();
    let mut size = kind.len() + 2;
    let raw_items = csv(body, line)?;
    let graph_header = matches!(kind, "graph" | "graphref" | "graphview") && raw_items.len() == 3;
    for (index, item) in raw_items.into_iter().enumerate() {
        let value = if graph_header && index < 2 {
            item.to_owned()
        } else if matches!(kind, "record" | "variant") {
            let Some((name, value)) = item.split_once(':') else {
                return fail(line, "alias field requires name:type");
            };
            format!(
                "{name}:{}",
                resolve(value, line, aliases, memo, stack, depth + 1)?
            )
        } else {
            resolve(item, line, aliases, memo, stack, depth + 1)?
        };
        size += value.len() + 1;
        if size > 16385 {
            return fail(line, "expanded alias type limit exceeded");
        }
        items.push(value);
    }
    let result = format!("{kind}<{}>", items.join(","));
    if result.len() > 16384 {
        return fail(line, "expanded alias type limit exceeded");
    }
    Ok(result)
}
fn parameters(
    text: &str,
    line: usize,
    aliases: &BTreeMap<String, (usize, String)>,
    memo: &mut BTreeMap<String, String>,
) -> FrontendResult<String> {
    if text.is_empty() {
        return Ok(String::new());
    }
    let mut result = Vec::new();
    let mut size = 0;
    for item in csv(text, line)? {
        let Some((name, value)) = item.trim().split_once(':') else {
            return fail(line, "alias parameter requires name:type");
        };
        let value = format!(
            "{name}:{}",
            resolve(value, line, aliases, memo, &mut Vec::new(), 0)?
        );
        size += value.len() + 1;
        if size > 1048576 {
            return fail(line, "expanded source limit exceeded");
        }
        result.push(value);
    }
    Ok(result.join(","))
}
fn append(result: &mut Vec<String>, size: &mut usize, text: String) -> FrontendResult<()> {
    *size += text.len() + 1;
    if *size > 1048577 {
        return fail(1, "expanded source limit exceeded");
    }
    result.push(text);
    Ok(())
}
pub(crate) fn expand(source: &str) -> FrontendResult<Expansion> {
    if !valid_lines(source) {
        return fail(1, "expected LF or CRLF statement boundaries");
    }
    if !source.lines().any(|s| s.trim().starts_with("alias ")) {
        return Ok(Expansion {
            source: source.into(),
            definitions: Vec::new(),
        });
    }
    if source.len() > 1048576 {
        return fail(1, "alias source limit exceeded");
    }
    let reserved = [
        "graph",
        "graphref",
        "graphview",
        "edge",
        "bool",
        "char",
        "unit",
        "address",
        "f32",
        "f64",
        "bytes",
        "string",
        "array",
        "tuple",
        "record",
        "variant",
        "option",
        "result",
        "reference",
        "pointer",
        "slice",
        "function",
        "u8",
        "u16",
        "u32",
        "u64",
        "u128",
        "i8",
        "i16",
        "i32",
        "i64",
        "i128",
    ];
    let mut aliases = BTreeMap::new();
    let mut started = false;
    let mut meaningful = 0;
    for (index, raw) in source.lines().enumerate() {
        let text = raw.trim();
        let line = index + 1;
        if text.is_empty() || text.starts_with('#') {
            continue;
        }
        meaningful += 1;
        if let Some(decl) = text.strip_prefix("alias ") {
            if meaningful <= 3 || started {
                return fail(line, "aliases must precede functions after profile");
            }
            let Some((name, value)) = decl.split_once(" = ") else {
                return fail(line, "invalid alias declaration");
            };
            if !ident(name)
                || value.is_empty()
                || !value.as_bytes()[0].is_ascii_lowercase()
                || !value.bytes().all(|c| {
                    c.is_ascii_lowercase() || c.is_ascii_digit() || b"<>,:._-".contains(&c)
                })
            {
                return fail(line, "invalid alias declaration");
            }
            if reserved.contains(&name) || aliases.contains_key(name) {
                return fail(line, "duplicate or reserved alias name");
            }
            aliases.insert(name.to_string(), (line, value.to_string()));
            if aliases.len() > 64 {
                return fail(line, "alias count limit exceeded");
            }
        } else if meaningful > 3 {
            started = true;
        }
    }
    let mut memo = BTreeMap::new();
    let mut definitions = Vec::new();
    for (name, (line, original)) in &aliases {
        definitions.push(Definition {
            name: name.clone(),
            line: *line,
            resolved: resolve(name, *line, &aliases, &mut memo, &mut Vec::new(), 0)?,
            original: original.clone(),
        });
    }
    let mut result = Vec::new();
    let mut output_size = 0;
    for (index, raw) in source.lines().enumerate() {
        let line = index + 1;
        let t = raw.trim();
        if t.starts_with("alias ") {
            append(&mut result, &mut output_size, String::new())?;
            continue;
        }
        if (t.starts_with("fn ") || t.starts_with("export fn ") || t.starts_with("block "))
            && t.contains('(')
        {
            let (left, body) = t.split_once('(').unwrap();
            let Some((args, tail)) = body.split_once(')') else {
                return fail(line, "alias declaration requires closing parenthesis");
            };
            let tail = if let Some(ty) = tail.strip_prefix(" -> ") {
                format!(
                    " -> {}",
                    resolve(ty, line, &aliases, &mut memo, &mut Vec::new(), 0)?
                )
            } else {
                tail.into()
            };
            append(
                &mut result,
                &mut output_size,
                format!(
                    "{left}({}){tail}",
                    parameters(args, line, &aliases, &mut memo)?
                ),
            )?;
        } else if t.starts_with("let ") && t.contains(" = ") {
            let (left, right) = t.split_once(" = ").unwrap();
            if let Some((name, ty)) = left.split_once(':') {
                append(
                    &mut result,
                    &mut output_size,
                    format!(
                        "{name}:{} = {right}",
                        resolve(ty, line, &aliases, &mut memo, &mut Vec::new(), 0)?
                    ),
                )?;
            } else {
                append(&mut result, &mut output_size, t.into())?;
            }
        } else {
            append(&mut result, &mut output_size, raw.into())?;
        }
    }
    let expanded = result.join("\n") + if source.ends_with('\n') { "\n" } else { "" };
    if expanded.len() > 1048576 {
        return fail(1, "expanded source limit exceeded");
    }
    Ok(Expansion {
        source: expanded,
        definitions,
    })
}
pub(crate) fn declarations(definitions: &[Definition]) -> Vec<String> {
    definitions
        .iter()
        .map(|d| format!("alias {} = {}", d.name, d.original))
        .collect()
}

pub(crate) fn compact(source: &str) -> FrontendResult<String> {
    let lines = source
        .lines()
        .map(str::trim)
        .filter(|s| !s.is_empty() && !s.starts_with('#'))
        .collect::<Vec<_>>();
    let mut header = lines[..3].to_vec();
    let mut aliases = lines[3..]
        .iter()
        .copied()
        .filter(|s| s.starts_with("alias "))
        .collect::<Vec<_>>();
    aliases.sort();
    let mut remaining = lines[3..]
        .iter()
        .copied()
        .filter(|s| !s.starts_with("alias "))
        .collect::<Vec<_>>();
    if remaining.first().is_some_and(|s| s.starts_with("epoch ")) {
        header.push(remaining.remove(0));
    }
    header.extend(aliases);
    header.extend(remaining);
    let mut result = header.join("\n") + "\n";
    if result.len() > 1048576 {
        result.pop();
    }
    if result.len() > 1048576 {
        return fail(1, "compact source exceeds policy");
    }
    Ok(result)
}
