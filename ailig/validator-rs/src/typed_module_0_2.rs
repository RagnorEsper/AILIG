//! Hash-bound AILIG 0.2 module type environments and function signatures.

use std::collections::BTreeSet;

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash};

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

fn member<'a>(item: &'a Map<String, Value>, name: &str, path: &str) -> Result<&'a Value> {
    item.get(name)
        .ok_or_else(|| format!("{path}.{name}: missing member"))
}

fn exact_keys(item: &Map<String, Value>, path: &str, expected: &[&str]) -> Result<()> {
    let mut actual = item.keys().map(String::as_str).collect::<Vec<_>>();
    actual.sort_unstable();
    let mut expected = expected.to_vec();
    expected.sort_unstable();
    if actual != expected {
        return Err(format!(
            "{path}: object keys do not match the interface contract"
        ));
    }
    Ok(())
}

fn identifier(value: &Value, path: &str) -> Result<String> {
    let value = text(value, path)?;
    let valid = !value.is_empty()
        && value.len() <= 96
        && value.chars().enumerate().all(|(index, character)| {
            matches!(character, '_' | '.' | '-')
                || character.is_ascii_alphanumeric() && (index > 0 || !character.is_ascii_digit())
        });
    if !valid {
        return Err(format!("{path}: is not a valid AILIG identifier"));
    }
    Ok(value.to_owned())
}

fn validate_interface(value: &Value, schema: &str, version: u8) -> Result<()> {
    let item = object(value, "$")?;
    exact_keys(
        item,
        "$",
        &[
            "schema",
            "module",
            "profile",
            "types",
            "functions",
            "read_only",
            "module_sha256",
        ],
    )?;
    if text(member(item, "schema", "$")?, "$.schema")? != schema
        || member(item, "read_only", "$")?.as_bool() != Some(true)
    {
        return Err("$.schema: unsupported typed module interface".into());
    }
    identifier(member(item, "module", "$")?, "$.module")?;
    let profile = text(member(item, "profile", "$")?, "$.profile")?;
    if !matches!(profile, "pure" | "hosted" | "systems" | "freestanding") {
        return Err("$.profile: unsupported language profile".into());
    }
    let types = member(item, "types", "$")?
        .as_array()
        .filter(|values| !values.is_empty())
        .ok_or("$.types: must be a non-empty array")?;
    let mut identities = Vec::with_capacity(types.len());
    let mut function_types = BTreeSet::new();
    for (index, descriptor) in types.iter().enumerate() {
        let path = format!("$.types[{index}]");
        if version == 2 {
            crate::type_system_0_2::validate_language_type_descriptor(descriptor)?;
        } else {
            crate::type_system_0_2::validate_language_type_descriptor_0_3(descriptor)?;
        }
        let descriptor = object(descriptor, &path)?;
        if text(
            member(descriptor, "profile", &path)?,
            &format!("{path}.profile"),
        )? != profile
        {
            return Err(format!("{path}.profile: type profile differs from module"));
        }
        let identity = text(
            member(descriptor, "type_sha256", &path)?,
            &format!("{path}.type_sha256"),
        )?
        .to_owned();
        if text(
            member(
                object(member(descriptor, "type", &path)?, &format!("{path}.type"))?,
                "kind",
                &format!("{path}.type"),
            )?,
            &format!("{path}.type.kind"),
        )? == "function"
        {
            function_types.insert(identity.clone());
        }
        identities.push(identity);
    }
    let mut canonical = identities.clone();
    canonical.sort();
    canonical.dedup();
    if identities != canonical {
        return Err("$.types: type descriptors must be unique and hash-sorted".into());
    }
    let functions = member(item, "functions", "$")?
        .as_array()
        .filter(|values| !values.is_empty())
        .ok_or("$.functions: must be a non-empty array")?;
    let mut names = Vec::with_capacity(functions.len());
    let mut referenced = BTreeSet::new();
    let mut exported = 0usize;
    for (index, function) in functions.iter().enumerate() {
        let path = format!("$.functions[{index}]");
        let function = object(function, &path)?;
        exact_keys(function, &path, &["name", "type_sha256", "export"])?;
        names.push(identifier(
            member(function, "name", &path)?,
            &format!("{path}.name"),
        )?);
        let identity = text(
            member(function, "type_sha256", &path)?,
            &format!("{path}.type_sha256"),
        )?;
        if !function_types.contains(identity) {
            return Err(format!(
                "{path}.type_sha256: does not resolve to a function type"
            ));
        }
        let is_exported = member(function, "export", &path)?
            .as_bool()
            .ok_or_else(|| format!("{path}.export: must be boolean"))?;
        exported += usize::from(is_exported);
        referenced.insert(identity.to_owned());
    }
    let mut canonical_names = names.clone();
    canonical_names.sort();
    canonical_names.dedup();
    if names != canonical_names {
        return Err("$.functions: functions must be unique and name-sorted".into());
    }
    if exported == 0 {
        return Err("$.functions: module must export at least one function".into());
    }
    if referenced != function_types {
        return Err("$.types: function type descriptors must be referenced".into());
    }
    let declared = text(member(item, "module_sha256", "$")?, "$.module_sha256")?;
    let mut unsigned = item.clone();
    unsigned.remove("module_sha256");
    if declared != canonical_hash(&Value::Object(unsigned))? {
        return Err("$.module_sha256: typed module interface identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_typed_module_interface(value: &Value) -> Result<()> {
    validate_interface(value, "ailig.typed-module-interface/0.2", 2)
}

pub(crate) fn validate_typed_module_interface_0_3(value: &Value) -> Result<()> {
    validate_interface(value, "ailig.typed-module-interface/0.3", 3)
}

pub fn build_typed_module_interface(
    module: &str,
    profile: &str,
    types: &[Value],
    functions: &[Value],
) -> Result<Value> {
    let mut value = json!({
        "schema": "ailig.typed-module-interface/0.2",
        "module": module,
        "profile": profile,
        "types": types,
        "functions": functions,
        "read_only": true
    });
    let identity = canonical_hash(&value)?;
    value
        .as_object_mut()
        .expect("interface object")
        .insert("module_sha256".into(), Value::String(identity));
    validate_typed_module_interface(&value)?;
    Ok(value)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::build_language_type_descriptor;

    fn signature() -> Value {
        build_language_type_descriptor(
            "hosted",
            &json!({
                "kind": "function",
                "parameters": [{"kind": "primitive", "name": "i64"}],
                "result": {"kind": "primitive", "name": "i64"},
                "effects": [],
                "abi": "ailig"
            }),
        )
        .unwrap()
    }

    #[test]
    fn closes_function_signatures_over_declared_types() {
        let signature = signature();
        let function = json!({
            "name": "compute",
            "type_sha256": signature["type_sha256"],
            "export": true
        });
        assert!(
            build_typed_module_interface("example.compute", "hosted", &[signature], &[function])
                .is_ok()
        );
    }

    #[test]
    fn unresolved_signature_is_rejected() {
        let signature = signature();
        let function = json!({
            "name": "compute",
            "type_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
            "export": true
        });
        assert!(
            build_typed_module_interface("example.compute", "hosted", &[signature], &[function])
                .is_err()
        );
    }
}
