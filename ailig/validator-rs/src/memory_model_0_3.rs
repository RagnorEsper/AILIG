use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value};

use crate::{Result, canonical_hash};

pub const MEMORY_UNSAFE_OPERATIONS_0_3: &[&str] = &[
    "memory.assume-initialized",
    "memory.pointer-dereference",
    "memory.raw-cast",
    "memory.volatile-read",
    "memory.volatile-write",
];

fn object<'a>(value: &'a Value, path: &str) -> Result<&'a Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| format!("{path}: must be an object"))
}
fn array<'a>(value: &'a Value, path: &str) -> Result<&'a Vec<Value>> {
    value
        .as_array()
        .ok_or_else(|| format!("{path}: must be an array"))
}
fn exact(value: &Map<String, Value>, expected: &[&str], path: &str) -> Result<()> {
    let actual = value.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let expected = expected.iter().copied().collect::<BTreeSet<_>>();
    if actual != expected {
        return Err(format!("{path}: members differ"));
    }
    Ok(())
}
fn identifier(value: &Value, path: &str) -> Result<String> {
    let text = value
        .as_str()
        .ok_or_else(|| format!("{path}: invalid identifier"))?;
    if text.is_empty()
        || text.len() > 96
        || !text.bytes().enumerate().all(|(index, byte)| {
            byte.is_ascii_lowercase()
                || index > 0 && byte.is_ascii_digit()
                || index > 0 && matches!(byte, b'.' | b'_' | b'-')
        })
    {
        return Err(format!("{path}: invalid identifier"));
    }
    Ok(text.to_owned())
}
fn unsigned(value: &Value, path: &str, positive: bool) -> Result<u64> {
    let number = value
        .as_u64()
        .ok_or_else(|| format!("{path}: invalid unsigned integer"))?;
    if positive && number == 0 {
        return Err(format!("{path}: invalid unsigned integer"));
    }
    Ok(number)
}

pub fn validate_memory_model_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "profile",
            "target",
            "regions",
            "loans",
            "layouts",
            "unsafe_operations",
            "read_only",
            "memory_sha256",
        ],
        "$",
    )?;
    let profile = root["profile"].as_str().unwrap_or("");
    if root["schema"] != "ailig.memory-model/0.3"
        || !matches!(profile, "pure" | "hosted" | "systems" | "freestanding")
        || root["read_only"] != true
    {
        return Err("$.schema: unsupported memory model".into());
    }
    let target = object(&root["target"], "$.target")?;
    exact(
        target,
        &["pointer_bits", "endianness", "maximum_alignment"],
        "$.target",
    )?;
    if !matches!(target["pointer_bits"].as_u64(), Some(32 | 64)) {
        return Err("$.target.pointer_bits: must be 32 or 64".into());
    }
    let endianness = target["endianness"].as_str().unwrap_or("");
    if !matches!(endianness, "little" | "big") {
        return Err("$.target.endianness: unsupported endianness".into());
    }
    let maximum_alignment = unsigned(
        &target["maximum_alignment"],
        "$.target.maximum_alignment",
        true,
    )?;
    if !maximum_alignment.is_power_of_two() {
        return Err("$.target.maximum_alignment: alignment must be a power of two".into());
    }
    let raw_regions = array(&root["regions"], "$.regions")?;
    if raw_regions.is_empty() {
        return Err("$.regions: must be a nonempty array".into());
    }
    let mut regions = BTreeMap::new();
    let mut region_names = Vec::new();
    for (index, raw) in raw_regions.iter().enumerate() {
        let path = format!("$.regions[{index}]");
        let region = object(raw, &path)?;
        exact(
            region,
            &[
                "name",
                "storage",
                "lifetime",
                "access",
                "initialization",
                "allocation",
                "unsafe",
            ],
            &path,
        )?;
        let name = identifier(&region["name"], &format!("{path}.name"))?;
        region_names.push(name.clone());
        let combination = (
            region["storage"].as_str().unwrap_or(""),
            region["lifetime"].as_str().unwrap_or(""),
            region["allocation"].as_str().unwrap_or(""),
        );
        if !matches!(
            combination,
            ("stack", "lexical", "implicit-stack")
                | ("static", "static", "static-image")
                | ("heap", "dynamic", "capability")
                | ("device", "external", "external")
        ) || !matches!(region["access"].as_str(), Some("shared" | "unique"))
            || !matches!(
                region["initialization"].as_str(),
                Some("initialized" | "zeroed" | "uninitialized")
            )
            || !region["unsafe"].is_boolean()
        {
            return Err(format!("{path}: invalid region policy"));
        }
        let requires_unsafe =
            combination.0 == "device" || region["initialization"] == "uninitialized";
        if region["unsafe"].as_bool() != Some(requires_unsafe) {
            return Err(format!(
                "{path}.unsafe: unsafe marker differs from region policy"
            ));
        }
        if requires_unsafe && !matches!(profile, "systems" | "freestanding") {
            return Err(format!(
                "{path}: unsafe region is unavailable in this profile"
            ));
        }
        regions.insert(name, raw);
    }
    let canonical_regions = region_names.iter().cloned().collect::<BTreeSet<_>>();
    if region_names != canonical_regions.iter().cloned().collect::<Vec<_>>() {
        return Err("$.regions: region names must be unique and sorted".into());
    }
    let mut loan_names = Vec::new();
    let mut has_unsafe_loan = false;
    for (index, raw) in array(&root["loans"], "$.loans")?.iter().enumerate() {
        let path = format!("$.loans[{index}]");
        let loan = object(raw, &path)?;
        exact(
            loan,
            &["name", "region", "access", "lifetime", "unsafe"],
            &path,
        )?;
        let name = identifier(&loan["name"], &format!("{path}.name"))?;
        loan_names.push(name);
        let region = loan["region"].as_str().unwrap_or("");
        let access = loan["access"].as_str().unwrap_or("");
        if !regions.contains_key(region) {
            return Err(format!("{path}.region: unknown region"));
        }
        if access == "unique" && regions[region]["access"] != "unique" {
            return Err(format!(
                "{path}.access: unique loan requires a unique region"
            ));
        }
        if !matches!(access, "shared" | "unique" | "raw")
            || loan["lifetime"] != "lexical"
            || !loan["unsafe"].is_boolean()
        {
            return Err(format!("{path}: invalid loan policy"));
        }
        if loan["unsafe"].as_bool() != Some(access == "raw") {
            return Err(format!(
                "{path}.unsafe: raw access requires explicit unsafe"
            ));
        }
        if access == "raw" && !matches!(profile, "systems" | "freestanding") {
            return Err(format!(
                "{path}: unsafe loan is unavailable in this profile"
            ));
        }
        has_unsafe_loan |= access == "raw";
    }
    let canonical_loans = loan_names.iter().cloned().collect::<BTreeSet<_>>();
    if loan_names != canonical_loans.iter().cloned().collect::<Vec<_>>() {
        return Err("$.loans: loan names must be unique and sorted".into());
    }
    // Loan declarations may share a region. The temporal program rejects only
    // overlapping active safe loans, allowing provably disjoint reuse.
    let mut layout_types = Vec::new();
    let mut has_unsafe_layout = false;
    for (index, raw) in array(&root["layouts"], "$.layouts")?.iter().enumerate() {
        let path = format!("$.layouts[{index}]");
        let layout = object(raw, &path)?;
        exact(
            layout,
            &[
                "type_sha256",
                "size_bytes",
                "alignment",
                "endianness",
                "representation",
                "unsafe",
            ],
            &path,
        )?;
        let identity = layout["type_sha256"].as_str().unwrap_or("");
        if identity.len() != 64
            || !identity
                .bytes()
                .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        {
            return Err(format!("{path}.type_sha256: invalid type identity"));
        }
        layout_types.push(identity.to_owned());
        unsigned(&layout["size_bytes"], &format!("{path}.size_bytes"), false)?;
        let alignment = unsigned(&layout["alignment"], &format!("{path}.alignment"), true)?;
        if !alignment.is_power_of_two() || alignment > maximum_alignment {
            return Err(format!("{path}.alignment: unsupported alignment"));
        }
        if !matches!(layout["endianness"].as_str(), Some("not-applicable"))
            && layout["endianness"].as_str() != Some(endianness)
        {
            return Err(format!("{path}.endianness: layout differs from target"));
        }
        let representation = layout["representation"].as_str().unwrap_or("");
        if !matches!(representation, "semantic" | "c" | "packed") {
            return Err(format!("{path}.representation: unsupported representation"));
        }
        let requires_unsafe = matches!(representation, "c" | "packed");
        if layout["unsafe"].as_bool() != Some(requires_unsafe) {
            return Err(format!("{path}.unsafe: unsafe marker differs from layout"));
        }
        if requires_unsafe && !matches!(profile, "systems" | "freestanding") {
            return Err(format!(
                "{path}: physical layout is unavailable in this profile"
            ));
        }
        has_unsafe_layout |= requires_unsafe;
    }
    let canonical_layouts = layout_types.iter().cloned().collect::<BTreeSet<_>>();
    if layout_types != canonical_layouts.iter().cloned().collect::<Vec<_>>() {
        return Err("$.layouts: layout types must be unique and sorted".into());
    }
    let allowed = MEMORY_UNSAFE_OPERATIONS_0_3
        .iter()
        .copied()
        .collect::<BTreeSet<_>>();
    let operations = array(&root["unsafe_operations"], "$.unsafe_operations")?;
    let names = operations
        .iter()
        .map(|operation| operation.as_str().unwrap_or(""))
        .collect::<Vec<_>>();
    let canonical = names.iter().copied().collect::<BTreeSet<_>>();
    if names != canonical.iter().copied().collect::<Vec<_>>()
        || names.iter().any(|operation| !allowed.contains(operation))
    {
        return Err("$.unsafe_operations: invalid unsafe operation set".into());
    }
    if !names.is_empty() && !matches!(profile, "systems" | "freestanding") {
        return Err("$.unsafe_operations: unsafe operations unavailable in profile".into());
    }
    if (regions.values().any(|region| region["unsafe"] == true)
        || has_unsafe_loan
        || has_unsafe_layout)
        && names.is_empty()
    {
        return Err("$.unsafe_operations: unsafe memory requires an explicit boundary".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("memory_sha256");
    if root["memory_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.memory_sha256: memory model identity mismatch".into());
    }
    Ok(())
}
