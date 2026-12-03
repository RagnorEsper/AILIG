//! Canonical recursive type descriptors for the AILIG 0.2 language profiles.

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash};

const PROFILES: &[&str] = &["pure", "hosted", "systems", "freestanding"];
const PRIMITIVES: &[&str] = &[
    "unit", "bool", "u8", "u16", "u32", "u64", "u128", "i8", "i16", "i32", "i64", "i128", "f32",
    "f64", "char", "address",
];

fn object<'a>(value: &'a Value, path: &str) -> Result<&'a Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| format!("{path}: must be an object"))
}

fn text<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    value
        .as_str()
        .ok_or_else(|| format!("{path}: must be a string"))
}

fn identifier(value: &Value, path: &str) -> Result<String> {
    let value = text(value, path)?;
    let valid = !value.is_empty()
        && value.len() <= 128
        && value.chars().enumerate().all(|(index, character)| {
            character == '_'
                || character == '.'
                || character.is_ascii_alphanumeric() && (index > 0 || !character.is_ascii_digit())
        });
    if !valid {
        return Err(format!("{path}: is not a valid AILIG identifier"));
    }
    Ok(value.to_owned())
}

fn exact_keys(item: &Map<String, Value>, path: &str, expected: &[&str]) -> Result<()> {
    let mut actual = item.keys().map(String::as_str).collect::<Vec<_>>();
    actual.sort_unstable();
    let mut expected = expected.to_vec();
    expected.sort_unstable();
    if actual != expected {
        return Err(format!(
            "{path}: object keys do not match the type constructor"
        ));
    }
    Ok(())
}

fn member<'a>(item: &'a Map<String, Value>, name: &str, path: &str) -> Result<&'a Value> {
    item.get(name)
        .ok_or_else(|| format!("{path}.{name}: missing member"))
}

pub(crate) fn validate_type_node(
    value: &Value,
    profile: &str,
    path: &str,
    depth: usize,
    version: u8,
) -> Result<()> {
    if depth > 128 {
        return Err(format!("{path}: type nesting exceeds limit"));
    }
    let item = object(value, path)?;
    let kind = text(member(item, "kind", path)?, &format!("{path}.kind"))?;
    match kind {
        "bytes" | "string" => {
            if version < 3 {
                return Err(format!("{path}.kind: unknown type constructor"));
            }
            let capacity_key = if kind == "bytes" {
                exact_keys(item, path, &["kind", "max_bytes"])?;
                "max_bytes"
            } else {
                exact_keys(item, path, &["kind", "max_utf8_bytes", "normalization"])?;
                if text(
                    member(item, "normalization", path)?,
                    &format!("{path}.normalization"),
                )? != "none"
                {
                    return Err(format!(
                        "{path}.normalization: implicit Unicode normalization is forbidden"
                    ));
                }
                "max_utf8_bytes"
            };
            let capacity = member(item, capacity_key, path)?
                .as_u64()
                .ok_or_else(|| format!("{path}.{capacity_key}: invalid bounded capacity"))?;
            if capacity > 1_048_576 {
                return Err(format!(
                    "{path}.{capacity_key}: bounded value capacity is outside bootstrap limit"
                ));
            }
        }
        "primitive" => {
            exact_keys(item, path, &["kind", "name"])?;
            let name = text(member(item, "name", path)?, &format!("{path}.name"))?;
            if !PRIMITIVES.contains(&name)
                || name == "address" && !matches!(profile, "systems" | "freestanding")
            {
                return Err(format!("{path}.name: primitive is unavailable in profile"));
            }
        }
        "array" => {
            exact_keys(item, path, &["kind", "element", "length"])?;
            validate_type_node(
                member(item, "element", path)?,
                profile,
                &format!("{path}.element"),
                depth + 1,
                version,
            )?;
            member(item, "length", path)?
                .as_u64()
                .ok_or_else(|| format!("{path}.length: invalid array length"))?;
        }
        "slice" | "option" => {
            let key = if kind == "option" { "value" } else { "element" };
            exact_keys(item, path, &["kind", key])?;
            if kind == "slice" && profile == "pure" {
                return Err(format!("{path}: slice is unavailable in pure profile"));
            }
            validate_type_node(
                member(item, key, path)?,
                profile,
                &format!("{path}.{key}"),
                depth + 1,
                version,
            )?;
        }
        "tuple" => {
            exact_keys(item, path, &["kind", "elements"])?;
            let elements = member(item, "elements", path)?
                .as_array()
                .ok_or_else(|| format!("{path}.elements: must be an array"))?;
            if elements.len() > 65_536 {
                return Err(format!("{path}.elements: too many tuple elements"));
            }
            for (index, element) in elements.iter().enumerate() {
                validate_type_node(
                    element,
                    profile,
                    &format!("{path}.elements[{index}]"),
                    depth + 1,
                    version,
                )?;
            }
        }
        "record" | "variant" => {
            let key = if kind == "record" { "fields" } else { "cases" };
            exact_keys(item, path, &["kind", key])?;
            let values = member(item, key, path)?
                .as_array()
                .ok_or_else(|| format!("{path}.{key}: must be an array"))?;
            if values.len() > 65_536 {
                return Err(format!("{path}.{key}: too many named type members"));
            }
            let mut names = Vec::with_capacity(values.len());
            for (index, value) in values.iter().enumerate() {
                let member_path = format!("{path}.{key}[{index}]");
                let named = object(value, &member_path)?;
                exact_keys(named, &member_path, &["name", "type"])?;
                names.push(identifier(
                    member(named, "name", &member_path)?,
                    &format!("{member_path}.name"),
                )?);
                validate_type_node(
                    member(named, "type", &member_path)?,
                    profile,
                    &format!("{member_path}.type"),
                    depth + 1,
                    version,
                )?;
            }
            let mut canonical = names.clone();
            canonical.sort();
            canonical.dedup();
            if names != canonical {
                return Err(format!(
                    "{path}.{key}: named type members must be unique and sorted"
                ));
            }
        }
        "result" => {
            exact_keys(item, path, &["kind", "ok", "error"])?;
            validate_type_node(
                member(item, "ok", path)?,
                profile,
                &format!("{path}.ok"),
                depth + 1,
                version,
            )?;
            validate_type_node(
                member(item, "error", path)?,
                profile,
                &format!("{path}.error"),
                depth + 1,
                version,
            )?;
        }
        "reference" => {
            exact_keys(item, path, &["kind", "region", "access", "target"])?;
            identifier(member(item, "region", path)?, &format!("{path}.region"))?;
            let access = text(member(item, "access", path)?, &format!("{path}.access"))?;
            if !matches!(access, "shared" | "unique") {
                return Err(format!("{path}.access: invalid reference access"));
            }
            validate_type_node(
                member(item, "target", path)?,
                profile,
                &format!("{path}.target"),
                depth + 1,
                version,
            )?;
        }
        "pointer" => {
            exact_keys(item, path, &["kind", "address_space", "mutable", "target"])?;
            if !matches!(profile, "systems" | "freestanding") {
                return Err(format!("{path}: pointer is unavailable in profile"));
            }
            identifier(
                member(item, "address_space", path)?,
                &format!("{path}.address_space"),
            )?;
            member(item, "mutable", path)?
                .as_bool()
                .ok_or_else(|| format!("{path}.mutable: must be boolean"))?;
            validate_type_node(
                member(item, "target", path)?,
                profile,
                &format!("{path}.target"),
                depth + 1,
                version,
            )?;
        }
        "function" => {
            exact_keys(
                item,
                path,
                &["kind", "parameters", "result", "effects", "abi"],
            )?;
            let parameters = member(item, "parameters", path)?
                .as_array()
                .ok_or_else(|| format!("{path}.parameters: must be an array"))?;
            if parameters.len() > 65_536 {
                return Err(format!("{path}.parameters: too many function parameters"));
            }
            for (index, parameter) in parameters.iter().enumerate() {
                validate_type_node(
                    parameter,
                    profile,
                    &format!("{path}.parameters[{index}]"),
                    depth + 1,
                    version,
                )?;
            }
            validate_type_node(
                member(item, "result", path)?,
                profile,
                &format!("{path}.result"),
                depth + 1,
                version,
            )?;
            let effects = member(item, "effects", path)?
                .as_array()
                .ok_or_else(|| format!("{path}.effects: must be an array"))?;
            let mut names = Vec::with_capacity(effects.len());
            for (index, effect) in effects.iter().enumerate() {
                names.push(identifier(effect, &format!("{path}.effects[{index}]"))?);
            }
            let mut canonical = names.clone();
            canonical.sort();
            canonical.dedup();
            if names != canonical || profile == "pure" && !names.is_empty() {
                return Err(format!(
                    "{path}.effects: effects must be unique, sorted and profile-compatible"
                ));
            }
            let abi = text(member(item, "abi", path)?, &format!("{path}.abi"))?;
            if !matches!(abi, "ailig" | "c" | "system")
                || abi != "ailig" && !matches!(profile, "systems" | "freestanding")
            {
                return Err(format!("{path}.abi: ABI is unavailable in profile"));
            }
        }
        "graph" | "graph-ref" if version >= 3 => crate::recursive_graph_0_4::validate_type(value)?,
        _ => return Err(format!("{path}.kind: unknown type constructor")),
    }
    Ok(())
}

fn validate_descriptor(value: &Value, schema: &str, version: u8) -> Result<()> {
    let item = object(value, "$")?;
    exact_keys(
        item,
        "$",
        &["schema", "profile", "type", "read_only", "type_sha256"],
    )?;
    if text(member(item, "schema", "$")?, "$.schema")? != schema
        || member(item, "read_only", "$")?.as_bool() != Some(true)
    {
        return Err("$.schema: unsupported language type descriptor".into());
    }
    let profile = text(member(item, "profile", "$")?, "$.profile")?;
    if !PROFILES.contains(&profile) {
        return Err("$.profile: unsupported language profile".into());
    }
    validate_type_node(member(item, "type", "$")?, profile, "$.type", 0, version)?;
    let declared = text(member(item, "type_sha256", "$")?, "$.type_sha256")?;
    if declared.len() != 64
        || !declared
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err("$.type_sha256: invalid hash".into());
    }
    let mut unsigned = item.clone();
    unsigned.remove("type_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.type_sha256: language type descriptor identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_language_type_descriptor(value: &Value) -> Result<()> {
    validate_descriptor(value, "ailig.language-type-descriptor/0.2", 2)
}

pub fn validate_language_type_descriptor_0_3(value: &Value) -> Result<()> {
    validate_descriptor(value, "ailig.language-type-descriptor/0.3", 3)
}

pub fn build_language_type_descriptor(profile: &str, type_node: &Value) -> Result<Value> {
    let mut descriptor = json!({
        "schema": "ailig.language-type-descriptor/0.2",
        "profile": profile,
        "type": type_node,
        "read_only": true
    });
    let identity = canonical_hash(&descriptor)?;
    descriptor
        .as_object_mut()
        .expect("descriptor is an object")
        .insert("type_sha256".into(), Value::String(identity));
    validate_language_type_descriptor(&descriptor)?;
    Ok(descriptor)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn systems_record_is_canonical() {
        let descriptor = build_language_type_descriptor(
            "systems",
            &json!({"kind":"record","fields":[
                {"name":"buffer","type":{"kind":"pointer","address_space":"memory","mutable":true,"target":{"kind":"primitive","name":"u8"}}},
                {"name":"result","type":{"kind":"result","ok":{"kind":"primitive","name":"i32"},"error":{"kind":"primitive","name":"i32"}}}
            ]}),
        )
        .unwrap();
        assert_eq!(descriptor["schema"], "ailig.language-type-descriptor/0.2");
    }

    #[test]
    fn hosted_pointer_is_rejected() {
        assert!(build_language_type_descriptor(
            "hosted",
            &json!({"kind":"pointer","address_space":"memory","mutable":false,"target":{"kind":"primitive","name":"u8"}}),
        )
        .is_err());
    }
}
