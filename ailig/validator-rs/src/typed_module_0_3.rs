//! Hash-bound AILIG 0.3 module environments for bounded values.

use serde_json::{Value, json};

use crate::{Result, canonical_hash};

pub fn validate_typed_module_interface_0_3(value: &Value) -> Result<()> {
    crate::typed_module_0_2::validate_typed_module_interface_0_3(value)
}

pub fn build_typed_module_interface_0_3(
    module: &str,
    profile: &str,
    types: &[Value],
    functions: &[Value],
) -> Result<Value> {
    let mut value = json!({
        "schema": "ailig.typed-module-interface/0.3",
        "module": module,
        "profile": profile,
        "types": types,
        "functions": functions,
        "read_only": true
    });
    let identity = canonical_hash(&value)?;
    value
        .as_object_mut()
        .ok_or("interface must be an object")?
        .insert("module_sha256".into(), Value::String(identity));
    validate_typed_module_interface_0_3(&value)?;
    Ok(value)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::build_language_type_descriptor_0_3;

    #[test]
    fn function_signature_closes_over_bounded_string() {
        let string = json!({"kind":"string","max_utf8_bytes":64,"normalization":"none"});
        let signature = build_language_type_descriptor_0_3(
            "pure",
            json!({
                "kind":"function",
                "parameters":[string.clone()],
                "result":string,
                "effects":[],
                "abi":"ailig"
            }),
        )
        .unwrap();
        let function = json!({
            "name":"identity",
            "type_sha256":signature["type_sha256"],
            "export":true
        });
        build_typed_module_interface_0_3("text.identity", "pure", &[signature], &[function])
            .unwrap();
    }
}
