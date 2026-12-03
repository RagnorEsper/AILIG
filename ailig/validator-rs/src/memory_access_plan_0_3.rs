//! Typed layout, alignment and bounds proof for temporal memory operations.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value};

use crate::{Result, canonical_hash};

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

fn text<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    value
        .as_str()
        .ok_or_else(|| format!("{path}: must be a string"))
}

fn exact(item: &Map<String, Value>, expected: &[&str], path: &str) -> Result<()> {
    let actual = item.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let expected = expected.iter().copied().collect::<BTreeSet<_>>();
    if actual != expected {
        return Err(format!("{path}: members differ"));
    }
    Ok(())
}

fn validate_interface(value: &Value) -> Result<()> {
    match value.get("schema").and_then(Value::as_str) {
        Some("ailig.typed-module-interface/0.2") => {
            crate::typed_module_0_2::validate_typed_module_interface(value)
        }
        Some("ailig.typed-module-interface/0.3") => {
            crate::typed_module_0_3::validate_typed_module_interface_0_3(value)
        }
        _ => Err("$.interface.schema: unsupported typed module interface".into()),
    }
}

fn identifier<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    let value = text(value, path)?;
    let valid = !value.is_empty()
        && value.len() <= 96
        && value.as_bytes()[0].is_ascii_lowercase()
        && value.bytes().all(|byte| {
            byte.is_ascii_lowercase() || byte.is_ascii_digit() || b"._-".contains(&byte)
        });
    if !valid {
        return Err(format!("{path}: invalid identifier"));
    }
    Ok(value)
}

pub fn validate_memory_access_plan_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "interface",
            "program",
            "allocations",
            "accesses",
            "read_only",
            "plan_sha256",
        ],
        "$",
    )?;
    if root["schema"] != "ailig.memory-access-plan/0.3" || root["read_only"] != true {
        return Err("$.schema: unsupported memory access plan".into());
    }
    validate_interface(&root["interface"])?;
    crate::memory_program_0_3::validate_memory_program_0_3(&root["program"])?;
    let interface = object(&root["interface"], "$.interface")?;
    let program = object(&root["program"], "$.program")?;
    let memory = object(&program["memory"], "$.program.memory")?;
    if interface["profile"] != memory["profile"] {
        return Err("$.interface.profile: interface and memory profiles differ".into());
    }

    let declared_types = array(&interface["types"], "$.interface.types")?
        .iter()
        .filter_map(|item| item.get("type_sha256").and_then(Value::as_str))
        .collect::<BTreeSet<_>>();
    let mut layouts = BTreeMap::new();
    for layout in array(&memory["layouts"], "$.program.memory.layouts")? {
        let layout = object(layout, "$.program.memory.layouts[]")?;
        layouts.insert(text(&layout["type_sha256"], "$.type_sha256")?, layout);
    }
    let mut regions = BTreeMap::new();
    for region in array(&memory["regions"], "$.program.memory.regions")? {
        let policy = object(region, "$.program.memory.regions[]")?;
        regions.insert(text(&policy["name"], "$.name")?, region);
    }
    let mut loans = BTreeMap::new();
    for loan in array(&memory["loans"], "$.program.memory.loans")? {
        let loan = object(loan, "$.program.memory.loans[]")?;
        loans.insert(
            text(&loan["name"], "$.name")?,
            text(&loan["region"], "$.region")?,
        );
    }
    let operations = array(&program["operations"], "$.program.operations")?;
    let created = operations
        .iter()
        .filter(|operation| operation["op"] == "memory.create")
        .filter_map(|operation| operation["region"].as_str())
        .collect::<BTreeSet<_>>();

    let mut capacities = BTreeMap::new();
    let mut allocation_names = Vec::new();
    let mut capabilities = BTreeMap::new();
    let mut region_capabilities = BTreeMap::new();
    for (index, allocation) in array(&root["allocations"], "$.allocations")?
        .iter()
        .enumerate()
    {
        let path = format!("$.allocations[{index}]");
        let allocation = object(allocation, &path)?;
        exact(
            allocation,
            &["region", "capacity_bytes", "capability"],
            &path,
        )?;
        let region = identifier(&allocation["region"], &format!("{path}.region"))?;
        let region_policy = object(
            regions
                .get(region)
                .ok_or_else(|| format!("{path}.region: unknown region"))?,
            &format!("{path}.region"),
        )?;
        let capacity = allocation["capacity_bytes"]
            .as_u64()
            .filter(|value| *value > 0)
            .ok_or_else(|| format!("{path}.capacity_bytes: invalid unsigned integer"))?;
        let capability = object(&allocation["capability"], &format!("{path}.capability"))?;
        exact(
            capability,
            &[
                "id",
                "allocator",
                "max_allocations",
                "max_bytes",
                "alignment",
            ],
            &format!("{path}.capability"),
        )?;
        let capability_id = identifier(&capability["id"], &format!("{path}.capability.id"))?;
        let expected_allocator = match region_policy["allocation"].as_str() {
            Some("implicit-stack") => "stack",
            Some("static-image") => "static",
            Some("capability") => "heap",
            Some("external") => "external",
            _ => unreachable!(),
        };
        if capability["allocator"].as_str() != Some(expected_allocator) {
            return Err(format!(
                "{path}.capability.allocator: allocator differs from region policy"
            ));
        }
        let max_allocations = capability["max_allocations"]
            .as_u64()
            .filter(|value| *value > 0)
            .ok_or_else(|| {
                format!("{path}.capability.max_allocations: invalid unsigned integer")
            })?;
        let max_bytes = capability["max_bytes"]
            .as_u64()
            .filter(|value| *value > 0)
            .ok_or_else(|| format!("{path}.capability.max_bytes: invalid unsigned integer"))?;
        if max_allocations < 1 || max_bytes < capacity {
            return Err(format!(
                "{path}.capability: allocation exceeds capability budget"
            ));
        }
        let alignment = capability["alignment"]
            .as_u64()
            .filter(|value| *value > 0)
            .ok_or_else(|| format!("{path}.capability.alignment: invalid unsigned integer"))?;
        let maximum_alignment = memory["target"]["maximum_alignment"].as_u64().unwrap();
        if !alignment.is_power_of_two() || alignment > maximum_alignment {
            return Err(format!(
                "{path}.capability.alignment: unsupported capability alignment"
            ));
        }
        let definition = (expected_allocator, max_allocations, max_bytes, alignment);
        if capabilities
            .get(capability_id)
            .is_some_and(|existing| *existing != definition)
        {
            return Err(format!(
                "{path}.capability: shared capability definition differs"
            ));
        }
        capabilities.insert(capability_id, definition);
        region_capabilities.insert(region, capability_id);
        allocation_names.push(region);
        capacities.insert(region, capacity);
    }
    if !allocation_names.windows(2).all(|pair| pair[0] < pair[1])
        || allocation_names.iter().copied().collect::<BTreeSet<_>>() != created
    {
        return Err(
            "$.allocations: allocations must be unique, sorted and cover created regions".into(),
        );
    }
    let mut live_usage = capabilities
        .keys()
        .map(|identity| (*identity, (0_u64, 0_u64)))
        .collect::<BTreeMap<_, _>>();
    let mut live_regions = BTreeSet::new();
    for operation in operations {
        if operation["op"] == "memory.create" {
            let region = operation["region"].as_str().unwrap();
            let capability_id = region_capabilities[region];
            let usage = live_usage.get_mut(capability_id).unwrap();
            usage.0 += 1;
            usage.1 = usage
                .1
                .checked_add(capacities[region])
                .ok_or_else(|| "$.allocations: live capability byte usage overflow".to_owned())?;
            live_regions.insert(region);
            let (_, max_allocations, max_bytes, _) = capabilities[capability_id];
            if usage.0 > max_allocations || usage.1 > max_bytes {
                return Err(format!(
                    "$.allocations: live capability {capability_id} budget exceeded"
                ));
            }
        } else if operation["op"] == "memory.release-region" {
            let region = operation["region"].as_str().unwrap();
            if !live_regions.remove(region) {
                return Err("$.program.operations: capability release is not live".into());
            }
            let capability_id = region_capabilities[region];
            let usage = live_usage.get_mut(capability_id).unwrap();
            usage.0 -= 1;
            usage.1 -= capacities[region];
        }
    }

    let expected = operations
        .iter()
        .filter(|operation| {
            matches!(
                operation["op"].as_str(),
                Some("memory.read" | "memory.write")
            )
        })
        .collect::<Vec<_>>();
    let accesses = array(&root["accesses"], "$.accesses")?;
    if accesses.len() != expected.len() {
        return Err("$.accesses: accesses must cover every memory access".into());
    }
    let mut access_ids = BTreeSet::new();
    for (index, (access, operation)) in accesses.iter().zip(expected).enumerate() {
        let path = format!("$.accesses[{index}]");
        let access = object(access, &path)?;
        exact(
            access,
            &[
                "operation_id",
                "kind",
                "loan",
                "type_sha256",
                "offset_bytes",
            ],
            &path,
        )?;
        let operation_id = identifier(&access["operation_id"], &format!("{path}.operation_id"))?;
        let expected_kind = operation["op"]
            .as_str()
            .unwrap()
            .trim_start_matches("memory.");
        if operation["id"].as_str() != Some(operation_id)
            || access["kind"].as_str() != Some(expected_kind)
        {
            return Err(format!("{path}: access differs from temporal operation"));
        }
        if !access_ids.insert(operation_id) {
            return Err("$.accesses: access operation identities must be unique".into());
        }
        let loan = text(&access["loan"], &format!("{path}.loan"))?;
        if operation["loan"].as_str() != Some(loan) || !loans.contains_key(loan) {
            return Err(format!("{path}.loan: access loan differs from operation"));
        }
        let identity = text(&access["type_sha256"], &format!("{path}.type_sha256"))?;
        if !declared_types.contains(identity) {
            return Err(format!("{path}.type_sha256: type is not declared"));
        }
        let layout = layouts
            .get(identity)
            .ok_or_else(|| format!("{path}.type_sha256: type has no memory layout"))?;
        let offset = access["offset_bytes"]
            .as_u64()
            .ok_or_else(|| format!("{path}.offset_bytes: invalid unsigned integer"))?;
        let alignment = layout["alignment"].as_u64().unwrap();
        if offset % alignment != 0 {
            return Err(format!("{path}.offset_bytes: access is misaligned"));
        }
        let capacity = capacities[loans[loan]];
        let size = layout["size_bytes"].as_u64().unwrap();
        if offset > capacity || size > capacity - offset {
            return Err(format!("{path}.offset_bytes: access exceeds region bounds"));
        }
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("plan_sha256");
    if root["plan_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.plan_sha256: memory access plan identity mismatch".into());
    }
    Ok(())
}
