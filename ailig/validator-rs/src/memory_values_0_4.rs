//! Canonical typed values bound to an explicit memory authority context.
use crate::{Result, provenance_memory_0_4::Memory};
use serde_json::{Value, json};

pub fn validate(
    node: &Value,
    value: &Value,
    memory: Option<&Memory>,
    literal: bool,
    allow_null: bool,
    bits: u64,
) -> Result<()> {
    crate::memory_json_0_4::bounded(value, 1048576)?;
    struct Check<'a> {
        memory: Option<&'a Memory>,
        literal: bool,
        allow_null: bool,
        bits: u64,
        count: usize,
    }
    impl Check<'_> {
        fn check(&mut self, node: &Value, value: &Value, depth: usize) -> Result<()> {
            self.count += 1;
            if self.count > 131072 || depth > 64 {
                return Err("memory value exceeds structural budget".into());
            }
            let kind = node["kind"].as_str().ok_or("invalid memory value kind")?;
            match kind {
                "primitive" if node["name"] == "unit" => {
                    if !value.is_null() {
                        return Err("unit value must be null".into());
                    }
                }
                "primitive" if node["name"] == "address" => {
                    let n = value
                        .as_u64()
                        .ok_or("address must be an unsigned integer")?;
                    if self.bits == 32 && n > u64::from(u32::MAX) {
                        return Err("address exceeds target width".into());
                    }
                }
                "reference" | "pointer" => {
                    if self.literal {
                        if kind == "pointer"
                            && self.allow_null
                            && value.as_object().is_some_and(|o| {
                                o.len() == 1 && o.get("null") == Some(&json!(true))
                            })
                        {
                            return Ok(());
                        }
                        return Err("reference/pointer literals are not authority".into());
                    }
                    self.memory
                        .ok_or("memory handle requires execution context")?
                        .check_handle(node, value, None)?;
                }
                "slice" => {
                    if self.literal {
                        return Err("slice literals are not authority".into());
                    }
                    let object = value.as_object().ok_or("slice value required")?;
                    if object.len() != 2
                        || !object.contains_key("pointer")
                        || !object.contains_key("length")
                    {
                        return Err("slice requires pointer and length".into());
                    }
                    let length = value["length"].as_u64().ok_or("invalid slice length")?;
                    self.memory
                        .ok_or("slice requires execution context")?
                        .check_handle(node, &value["pointer"], Some(length))?;
                }
                "array" => {
                    let items = value.as_array().ok_or("array value required")?;
                    if Some(items.len() as u64) != node["length"].as_u64() {
                        return Err("array value length differs".into());
                    }
                    for item in items {
                        self.check(&node["element"], item, depth + 1)?;
                    }
                }
                "record" => {
                    let object = value.as_object().ok_or("record value required")?;
                    let fields = node["fields"].as_array().ok_or("invalid record type")?;
                    if object.len() != fields.len() {
                        return Err("record value members differ".into());
                    }
                    for field in fields {
                        let name = field["name"].as_str().ok_or("invalid field name")?;
                        self.check(
                            &field["type"],
                            object.get(name).ok_or("missing record field")?,
                            depth + 1,
                        )?;
                    }
                }
                "tuple" => {
                    let items = value.as_array().ok_or("tuple value required")?;
                    let types = node["elements"].as_array().ok_or("invalid tuple type")?;
                    if items.len() != types.len() {
                        return Err("tuple length differs".into());
                    }
                    for (child, item) in types.iter().zip(items) {
                        self.check(child, item, depth + 1)?;
                    }
                }
                "variant" | "option" | "result" => {
                    let object = value.as_object().ok_or("tagged value required")?;
                    let case = value["case"].as_str().ok_or("invalid tagged case")?;
                    let none = kind == "option" && case == "none";
                    if object.len() != if none { 1 } else { 2 }
                        || !object.contains_key("case")
                        || !none && !object.contains_key("value")
                    {
                        return Err("tagged value members differ".into());
                    }
                    let child = match kind {
                        "option" => {
                            if !matches!(case, "none" | "some") {
                                return Err("invalid option case".into());
                            }
                            &node["value"]
                        }
                        "result" => {
                            if !matches!(case, "ok" | "error") {
                                return Err("invalid result case".into());
                            }
                            &node[case]
                        }
                        _ => &node["cases"]
                            .as_array()
                            .ok_or("invalid variant type")?
                            .iter()
                            .find(|c| c["name"] == case)
                            .ok_or("invalid variant case")?["type"],
                    };
                    if !none {
                        self.check(child, &value["value"], depth + 1)?;
                    }
                }
                _ => crate::validate_typed_runtime_value_0_3(value, node)?,
            }
            Ok(())
        }
    }
    let mut checker = Check {
        memory,
        literal,
        allow_null,
        bits,
        count: 0,
    };
    checker.check(node, value, 0)?;
    Ok(())
}

fn selected<'a>(node: &'a Value, value: &Value) -> Result<Option<&'a Value>> {
    let case = value["case"].as_str().ok_or("invalid tagged value")?;
    Ok(match node["kind"].as_str().unwrap() {
        "option" if case == "none" => None,
        "option" => Some(&node["value"]),
        "result" => Some(&node[case]),
        _ => Some(
            &node["cases"]
                .as_array()
                .unwrap()
                .iter()
                .find(|c| c["name"] == case)
                .ok_or("invalid variant case")?["type"],
        ),
    })
}

pub fn handles(node: &Value, value: &Value) -> Result<Vec<Value>> {
    fn collect(node: &Value, value: &Value, output: &mut Vec<Value>) -> Result<()> {
        match node["kind"].as_str().unwrap() {
            "reference" | "pointer" => output.push(value.clone()),
            "slice" => output.push(value["pointer"].clone()),
            "array" => {
                for item in value.as_array().unwrap() {
                    collect(&node["element"], item, output)?;
                }
            }
            "record" => {
                for field in node["fields"].as_array().unwrap() {
                    collect(
                        &field["type"],
                        &value[field["name"].as_str().unwrap()],
                        output,
                    )?;
                }
            }
            "tuple" => {
                for (t, v) in node["elements"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .zip(value.as_array().unwrap())
                {
                    collect(t, v, output)?;
                }
            }
            "variant" | "option" | "result" => {
                if let Some(t) = selected(node, value)? {
                    collect(t, &value["value"], output)?;
                }
            }
            _ => (),
        }
        Ok(())
    }
    let mut output = Vec::new();
    collect(node, value, &mut output)?;
    Ok(output)
}

pub fn map_handles<F>(node: &Value, value: &Value, transform: &mut F) -> Result<Value>
where
    F: FnMut(&Value, &Value) -> Result<Value>,
{
    Ok(match node["kind"].as_str().unwrap() {
        "reference" | "pointer" => transform(node, value)?,
        "slice" => json!({"pointer":transform(node,&value["pointer"])?,"length":value["length"]}),
        "array" => Value::Array(
            value
                .as_array()
                .unwrap()
                .iter()
                .map(|v| map_handles(&node["element"], v, transform))
                .collect::<Result<_>>()?,
        ),
        "record" => {
            let mut object = serde_json::Map::new();
            for field in node["fields"].as_array().unwrap() {
                let name = field["name"].as_str().unwrap();
                object.insert(
                    name.to_owned(),
                    map_handles(&field["type"], &value[name], transform)?,
                );
            }
            Value::Object(object)
        }
        "tuple" => Value::Array(
            node["elements"]
                .as_array()
                .unwrap()
                .iter()
                .zip(value.as_array().unwrap())
                .map(|(t, v)| map_handles(t, v, transform))
                .collect::<Result<_>>()?,
        ),
        "variant" | "option" | "result" => {
            if let Some(t) = selected(node, value)? {
                json!({"case":value["case"],"value":map_handles(t,&value["value"],transform)?})
            } else {
                json!({"case":"none"})
            }
        }
        _ => value.clone(),
    })
}
