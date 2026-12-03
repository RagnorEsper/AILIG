//! Fail-closed validation for AILIG 0.1 artifacts.

use ed25519_dalek::{Signature, VerifyingKey};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::sync::OnceLock;

use crate::Result;

const PROFILES: &[&str] = &[
    "pure", "system", "boot", "core", "device", "agent", "web", "compute",
];
const OPERATION_REGISTRY: &str = include_str!("../../spec/OPERATION_REGISTRY_0_1.json");
static PARSED_OPERATION_REGISTRY: OnceLock<Result<Value>> = OnceLock::new();
const KINDS: &[&str] = &[
    "filesystem",
    "network",
    "device",
    "clock",
    "random",
    "process",
    "agent",
];
const RIGHTS: &[&str] = &["read", "write", "send", "receive", "execute", "control"];
const MODES: &[&str] = &["read", "write", "send", "receive", "irreversible"];

fn registry_names(section: &str) -> Result<BTreeSet<String>> {
    let registry = PARSED_OPERATION_REGISTRY
        .get_or_init(|| {
            serde_json::from_str(OPERATION_REGISTRY)
                .map_err(|error| format!("operation registry: {error}"))
        })
        .as_ref()
        .map_err(Clone::clone)?;
    let value = registry
        .get(section)
        .ok_or_else(|| format!("operation registry: missing {section}"))?;
    match value {
        Value::Array(values) => values
            .iter()
            .map(|item| {
                item.as_str()
                    .map(str::to_owned)
                    .ok_or_else(|| format!("operation registry: invalid {section}"))
            })
            .collect(),
        Value::Object(values) => Ok(values.keys().cloned().collect()),
        _ => Err(format!("operation registry: invalid {section}")),
    }
}

pub(crate) fn object<'a>(value: &'a Value, path: &str) -> Result<&'a Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| format!("{path}: must be an object"))
}

pub(crate) fn array<'a>(value: &'a Value, path: &str, nonempty: bool) -> Result<&'a Vec<Value>> {
    let values = value
        .as_array()
        .ok_or_else(|| format!("{path}: must be an array"))?;
    if nonempty && values.is_empty() {
        return Err(format!("{path}: must not be empty"));
    }
    Ok(values)
}

pub(crate) fn string<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    let text = value
        .as_str()
        .ok_or_else(|| format!("{path}: must be a string"))?;
    if text.is_empty() {
        return Err(format!("{path}: must not be empty"));
    }
    Ok(text)
}

fn identifier<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    let text = string(value, path)?;
    let mut chars = text.chars();
    let valid_first = chars.next().is_some_and(|c| c.is_ascii_lowercase());
    let valid_rest =
        chars.all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || "._-".contains(c));
    if !valid_first || !valid_rest || text.len() > 96 {
        return Err(format!("{path}: invalid AILIG identifier"));
    }
    Ok(text)
}

pub(crate) fn member<'a>(map: &'a Map<String, Value>, key: &str, path: &str) -> Result<&'a Value> {
    map.get(key)
        .ok_or_else(|| format!("{path}: missing key {key}"))
}

fn exact_keys(
    map: &Map<String, Value>,
    path: &str,
    required: &[&str],
    optional: &[&str],
) -> Result<()> {
    for key in required {
        if !map.contains_key(*key) {
            return Err(format!("{path}: missing key {key}"));
        }
    }
    for key in map.keys() {
        if !required.contains(&key.as_str()) && !optional.contains(&key.as_str()) {
            return Err(format!("{path}: unknown key {key}"));
        }
    }
    Ok(())
}

fn exact_integer_number(number: &serde_json::Number) -> bool {
    let text = number.to_string();
    text.parse::<i128>()
        .is_ok_and(|value| value.to_string() == text)
        || text
            .parse::<u128>()
            .is_ok_and(|value| value.to_string() == text)
}

fn reject_floats(value: &Value, path: &str) -> Result<()> {
    match value {
        Value::Number(number) if !exact_integer_number(number) => {
            Err(format!("{path}: floating-point numbers are forbidden"))
        }
        Value::Array(values) => {
            for (index, item) in values.iter().enumerate() {
                reject_floats(item, &format!("{path}[{index}]"))?;
            }
            Ok(())
        }
        Value::Object(map) => {
            for (key, item) in map {
                reject_floats(item, &format!("{path}.{key}"))?;
            }
            Ok(())
        }
        _ => Ok(()),
    }
}

fn validate_hash(value: &Value, path: &str) -> Result<()> {
    let text = string(value, path)?;
    if text.len() != 64
        || !text
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(format!("{path}: must be a lowercase SHA-256"));
    }
    Ok(())
}

fn decode_hex<const N: usize>(encoded: &str, path: &str) -> Result<[u8; N]> {
    if encoded.len() != N * 2
        || !encoded
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err(format!("{path}: invalid lowercase hexadecimal value"));
    }
    let mut decoded = [0_u8; N];
    for (index, item) in decoded.iter_mut().enumerate() {
        *item = u8::from_str_radix(&encoded[index * 2..index * 2 + 2], 16)
            .map_err(|_| format!("{path}: invalid lowercase hexadecimal value"))?;
    }
    Ok(decoded)
}

fn validate_integer_literal(value: &Value, value_type: &str, path: &str) -> Result<()> {
    let integer = value
        .as_i64()
        .ok_or_else(|| format!("{path}: must be a {value_type} integer"))?;
    if value_type == "i32" && i32::try_from(integer).is_err() {
        return Err(format!("{path}: is outside the i32 range"));
    }
    Ok(())
}

#[derive(Clone)]
struct Capability {
    kind: String,
    rights: BTreeSet<String>,
}

#[derive(Clone)]
struct Port {
    name: String,
    value_type: String,
    source: Option<String>,
    has_literal: bool,
}

fn validate_port(value: &Value, path: &str) -> Result<Port> {
    let port = object(value, path)?;
    exact_keys(port, path, &["name", "type"], &["value", "from"])?;
    let name = identifier(member(port, "name", path)?, &format!("{path}.name"))?.to_owned();
    let value_type = string(member(port, "type", path)?, &format!("{path}.type"))?.to_owned();
    if !registry_names("value_types")?.contains(&value_type) {
        return Err(format!("{path}.type: unsupported type {value_type}"));
    }
    if port.contains_key("value") && port.contains_key("from") {
        return Err(format!("{path}: value and from are mutually exclusive"));
    }
    let source = port
        .get("from")
        .map(|v| identifier(v, &format!("{path}.from")).map(str::to_owned))
        .transpose()?;
    if let Some(literal) = port.get("value")
        && (literal.is_array()
            || literal.is_object()
            || literal
                .as_f64()
                .is_some_and(|_| !literal.is_i64() && !literal.is_u64()))
    {
        return Err(format!("{path}.value: invalid scalar literal"));
    }
    if let Some(literal) = port.get("value")
        && ["i32", "i64"].contains(&value_type.as_str())
    {
        validate_integer_literal(literal, &value_type, &format!("{path}.value"))?;
    }
    if let Some(literal) = port.get("value")
        && value_type == "bool"
        && !literal.is_boolean()
    {
        return Err(format!("{path}.value: must be a bool literal"));
    }
    Ok(Port {
        name,
        value_type,
        source,
        has_literal: port.contains_key("value"),
    })
}

fn validate_contract(value: &Value, path: &str) -> Result<()> {
    let contract = object(value, path)?;
    exact_keys(contract, path, &["phase", "predicate", "severity"], &[])?;
    let phase = string(member(contract, "phase", path)?, &format!("{path}.phase"))?;
    if !["requires", "ensures", "invariant"].contains(&phase) {
        return Err(format!("{path}.phase: unsupported contract phase"));
    }
    string(
        member(contract, "predicate", path)?,
        &format!("{path}.predicate"),
    )?;
    let severity = string(
        member(contract, "severity", path)?,
        &format!("{path}.severity"),
    )?;
    if !["error", "warning"].contains(&severity) {
        return Err(format!("{path}.severity: unsupported severity"));
    }
    Ok(())
}

pub(crate) fn validate_module_impl(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let module = object(value, "$")?;
    exact_keys(
        module,
        "$",
        &[
            "schema",
            "module",
            "profile",
            "capabilities",
            "operations",
            "entrypoints",
            "provenance",
        ],
        &[],
    )?;
    if string(member(module, "schema", "$")?, "$.schema")? != "ailig.module/0.1" {
        return Err("$.schema: unsupported module schema".into());
    }
    identifier(member(module, "module", "$")?, "$.module")?;
    let profile = string(member(module, "profile", "$")?, "$.profile")?;
    if !PROFILES.contains(&profile) {
        return Err(format!("$.profile: unsupported profile {profile}"));
    }

    let mut capabilities = BTreeMap::<String, Capability>::new();
    for (index, value) in array(
        member(module, "capabilities", "$")?,
        "$.capabilities",
        false,
    )?
    .iter()
    .enumerate()
    {
        let path = format!("$.capabilities[{index}]");
        let cap = object(value, &path)?;
        exact_keys(cap, &path, &["id", "kind", "rights", "resource"], &[])?;
        let id = identifier(member(cap, "id", &path)?, &format!("{path}.id"))?.to_owned();
        let kind = string(member(cap, "kind", &path)?, &format!("{path}.kind"))?.to_owned();
        if !KINDS.contains(&kind.as_str()) {
            return Err(format!("{path}.kind: unsupported kind {kind}"));
        }
        let mut rights = BTreeSet::new();
        for (right_index, right) in array(
            member(cap, "rights", &path)?,
            &format!("{path}.rights"),
            true,
        )?
        .iter()
        .enumerate()
        {
            let right = string(right, &format!("{path}.rights[{right_index}]"))?;
            if !RIGHTS.contains(&right) || !rights.insert(right.to_owned()) {
                return Err(format!(
                    "{path}.rights[{right_index}]: invalid or duplicate right {right}"
                ));
            }
        }
        string(member(cap, "resource", &path)?, &format!("{path}.resource"))?;
        if capabilities
            .insert(id.clone(), Capability { kind, rights })
            .is_some()
        {
            return Err(format!("{path}.id: duplicate capability {id}"));
        }
    }
    if profile == "pure" && !capabilities.is_empty() {
        return Err("$.capabilities: pure modules cannot declare capabilities".into());
    }

    let mut operations = BTreeMap::<String, (Vec<Port>, Vec<Port>)>::new();
    let mut has_effects = false;
    for (index, value) in array(member(module, "operations", "$")?, "$.operations", true)?
        .iter()
        .enumerate()
    {
        let path = format!("$.operations[{index}]");
        let operation = object(value, &path)?;
        exact_keys(
            operation,
            &path,
            &["id", "op", "inputs", "outputs", "effects", "contracts"],
            &["attributes"],
        )?;
        let id = identifier(member(operation, "id", &path)?, &format!("{path}.id"))?.to_owned();
        if operations.contains_key(&id) {
            return Err(format!("{path}.id: duplicate operation {id}"));
        }
        let op = string(member(operation, "op", &path)?, &format!("{path}.op"))?;
        if !registry_names("operations")?.contains(op) {
            return Err(format!("{path}.op: unsupported operation {op}"));
        }
        let inputs = array(
            member(operation, "inputs", &path)?,
            &format!("{path}.inputs"),
            false,
        )?
        .iter()
        .enumerate()
        .map(|(i, v)| validate_port(v, &format!("{path}.inputs[{i}]")))
        .collect::<Result<Vec<_>>>()?;
        let outputs = array(
            member(operation, "outputs", &path)?,
            &format!("{path}.outputs"),
            false,
        )?
        .iter()
        .enumerate()
        .map(|(i, v)| validate_port(v, &format!("{path}.outputs[{i}]")))
        .collect::<Result<Vec<_>>>()?;
        for (input_index, input) in inputs.iter().enumerate() {
            if input.source.is_none() && !input.has_literal {
                return Err(format!(
                    "{path}.inputs[{input_index}]: must contain from or value"
                ));
            }
        }
        let effects = array(
            member(operation, "effects", &path)?,
            &format!("{path}.effects"),
            false,
        )?;
        has_effects |= !effects.is_empty();
        let expected_kind = if op.starts_with("fs.") {
            Some("filesystem")
        } else if op.starts_with("net.") || op.starts_with("http.") {
            Some("network")
        } else if op.starts_with("device.") {
            Some("device")
        } else {
            None
        };
        let mut matching_effect = false;
        for (effect_index, value) in effects.iter().enumerate() {
            let effect_path = format!("{path}.effects[{effect_index}]");
            let effect = object(value, &effect_path)?;
            exact_keys(effect, &effect_path, &["kind", "mode", "capability"], &[])?;
            let kind = string(
                member(effect, "kind", &effect_path)?,
                &format!("{effect_path}.kind"),
            )?;
            let mode = string(
                member(effect, "mode", &effect_path)?,
                &format!("{effect_path}.mode"),
            )?;
            let cap_id = identifier(
                member(effect, "capability", &effect_path)?,
                &format!("{effect_path}.capability"),
            )?;
            if !KINDS.contains(&kind) || !MODES.contains(&mode) {
                return Err(format!("{effect_path}: unsupported effect"));
            }
            let cap = capabilities.get(cap_id).ok_or_else(|| {
                format!("{effect_path}.capability: undeclared capability {cap_id}")
            })?;
            let required_right = if mode == "irreversible" {
                "control"
            } else {
                mode
            };
            if cap.kind != kind || !cap.rights.contains(required_right) {
                return Err(format!("{effect_path}: incompatible capability"));
            }
            matching_effect |= expected_kind == Some(kind);
        }
        if expected_kind.is_some() && !matching_effect {
            return Err(format!("{path}.effects: missing required effect"));
        }
        for (contract_index, contract) in array(
            member(operation, "contracts", &path)?,
            &format!("{path}.contracts"),
            false,
        )?
        .iter()
        .enumerate()
        {
            validate_contract(contract, &format!("{path}.contracts[{contract_index}]"))?;
        }
        if op == "const.int"
            && (!inputs.is_empty()
                || outputs.len() != 1
                || !["i32", "i64"].contains(&outputs[0].value_type.as_str())
                || operation["outputs"][0].get("value").is_none())
        {
            return Err(format!("{path}: invalid const.int"));
        }
        if op == "const.int" {
            validate_integer_literal(
                &operation["outputs"][0]["value"],
                &outputs[0].value_type,
                &format!("{path}.outputs[0].value"),
            )?;
        }
        if op == "const.bool"
            && (!inputs.is_empty()
                || outputs.len() != 1
                || outputs[0].value_type != "bool"
                || !operation["outputs"][0]["value"].is_boolean())
        {
            return Err(format!("{path}: invalid const.bool"));
        }
        if matches!(op, "arith.add" | "arith.sub" | "arith.mul")
            && (inputs.len() != 2
                || outputs.len() != 1
                || inputs.iter().any(|p| p.value_type != outputs[0].value_type))
        {
            return Err(format!("{path}: invalid {op}"));
        }
        if matches!(op, "cmp.eq" | "cmp.lt")
            && (inputs.len() != 2
                || outputs.len() != 1
                || !["i32", "i64"].contains(&inputs[0].value_type.as_str())
                || inputs[0].value_type != inputs[1].value_type
                || outputs[0].value_type != "bool")
        {
            return Err(format!("{path}: invalid {op}"));
        }
        if op == "value.select"
            && (inputs.len() != 3
                || outputs.len() != 1
                || inputs[0].value_type != "bool"
                || inputs[1].value_type != inputs[2].value_type
                || outputs[0].value_type != inputs[1].value_type)
        {
            return Err(format!("{path}: invalid value.select"));
        }
        if op == "result.return" && inputs.len() != 1 {
            return Err(format!("{path}: invalid result.return"));
        }
        if !matches!(op, "const.int" | "const.bool") {
            for (output_index, output) in outputs.iter().enumerate() {
                if output.source.is_some() || output.has_literal {
                    return Err(format!(
                        "{path}.outputs[{output_index}]: computed outputs cannot contain value or from"
                    ));
                }
            }
        }
        operations.insert(id, (inputs, outputs));
    }
    if profile == "pure" && has_effects {
        return Err("$.operations: pure modules cannot contain effects".into());
    }

    for (id, (inputs, outputs)) in &operations {
        let mut input_names = BTreeSet::new();
        let mut output_names = BTreeSet::new();
        for output in outputs {
            if !output_names.insert(&output.name) {
                return Err(format!(
                    "$.operations.{id}: duplicate output {}",
                    output.name
                ));
            }
        }
        for input in inputs {
            if !input_names.insert(&input.name) {
                return Err(format!("$.operations.{id}: duplicate input {}", input.name));
            }
            if let Some(source) = &input.source {
                let (_, source_outputs) = operations.get(source).ok_or_else(|| {
                    format!("$.operations.{id}: unknown source operation {source}")
                })?;
                let source_port = source_outputs
                    .iter()
                    .find(|p| p.name == input.name)
                    .ok_or_else(|| {
                        format!(
                            "$.operations.{id}: source {source} does not produce {}",
                            input.name
                        )
                    })?;
                if source_port.value_type != input.value_type {
                    return Err(format!("$.operations.{id}: source type mismatch"));
                }
            }
        }
    }

    fn visit_dependency(
        operation_id: &str,
        operations: &BTreeMap<String, (Vec<Port>, Vec<Port>)>,
        states: &mut BTreeMap<String, u8>,
    ) -> Result<()> {
        match states.get(operation_id).copied().unwrap_or(0) {
            1 => {
                return Err(format!(
                    "$.operations.{operation_id}: dependency cycle detected"
                ));
            }
            2 => return Ok(()),
            _ => {}
        }
        states.insert(operation_id.to_owned(), 1);
        for input in &operations[operation_id].0 {
            if let Some(source) = &input.source {
                visit_dependency(source, operations, states)?;
            }
        }
        states.insert(operation_id.to_owned(), 2);
        Ok(())
    }
    let mut dependency_states = BTreeMap::new();
    for id in operations.keys() {
        visit_dependency(id, &operations, &mut dependency_states)?;
    }
    let mut entries = BTreeSet::new();
    for (index, value) in array(member(module, "entrypoints", "$")?, "$.entrypoints", true)?
        .iter()
        .enumerate()
    {
        let entry = identifier(value, &format!("$.entrypoints[{index}]"))?;
        if !entries.insert(entry) {
            return Err(format!("$.entrypoints[{index}]: duplicate entrypoint"));
        }
        if !operations.contains_key(entry) {
            return Err(format!("$.entrypoints[{index}]: unknown operation {entry}"));
        }
    }
    let provenance = object(member(module, "provenance", "$")?, "$.provenance")?;
    exact_keys(
        provenance,
        "$.provenance",
        &["author", "license", "source"],
        &[],
    )?;
    for key in ["author", "license", "source"] {
        string(
            member(provenance, key, "$.provenance")?,
            &format!("$.provenance.{key}"),
        )?;
    }
    Ok(())
}

pub(crate) fn validate_patch(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let patch = object(value, "$")?;
    exact_keys(
        patch,
        "$",
        &[
            "schema",
            "base_hash",
            "objective",
            "changes",
            "expected_effects",
            "requested_evidence",
        ],
        &[],
    )?;
    if string(member(patch, "schema", "$")?, "$.schema")? != "ailig.patch/0.1" {
        return Err("$.schema: unsupported patch schema".into());
    }
    validate_hash(member(patch, "base_hash", "$")?, "$.base_hash")?;
    string(member(patch, "objective", "$")?, "$.objective")?;
    let mut targets = BTreeSet::new();
    for (index, value) in array(member(patch, "changes", "$")?, "$.changes", true)?
        .iter()
        .enumerate()
    {
        let path = format!("$.changes[{index}]");
        let change = object(value, &path)?;
        exact_keys(change, &path, &["action", "target"], &["node"])?;
        let action = string(member(change, "action", &path)?, &format!("{path}.action"))?;
        if !["add", "replace", "remove"].contains(&action) {
            return Err(format!("{path}.action: unsupported action"));
        }
        let target = identifier(member(change, "target", &path)?, &format!("{path}.target"))?;
        if !targets.insert(target) {
            return Err(format!("{path}.target: duplicate target"));
        }
        if ["add", "replace"].contains(&action) && !change.contains_key("node") {
            return Err(format!("{path}: node required"));
        }
        if action == "remove" && change.contains_key("node") {
            return Err(format!("{path}: remove forbids node"));
        }
    }
    let expected_effects = array(
        member(patch, "expected_effects", "$")?,
        "$.expected_effects",
        false,
    )?;
    let mut effect_names = BTreeSet::new();
    for (index, item) in expected_effects.iter().enumerate() {
        let item = string(item, &format!("$.expected_effects[{index}]"))?;
        if !effect_names.insert(item) {
            return Err(format!("$.expected_effects[{index}]: duplicate effect"));
        }
    }
    let evidence = array(
        member(patch, "requested_evidence", "$")?,
        "$.requested_evidence",
        true,
    )?;
    let mut found_validate = false;
    let mut evidence_names = BTreeSet::new();
    for (index, item) in evidence.iter().enumerate() {
        let item = string(item, &format!("$.requested_evidence[{index}]"))?;
        if !["validate", "build", "test", "simulate", "proof", "review"].contains(&item) {
            return Err(format!(
                "$.requested_evidence[{index}]: unsupported evidence"
            ));
        }
        if !evidence_names.insert(item) {
            return Err(format!("$.requested_evidence[{index}]: duplicate evidence"));
        }
        found_validate |= item == "validate";
    }
    if !found_validate {
        return Err("$.requested_evidence: validate is mandatory".into());
    }
    Ok(())
}

pub(crate) fn validate_evidence(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let evidence = object(value, "$")?;
    exact_keys(
        evidence,
        "$",
        &[
            "schema",
            "id",
            "subject_hash",
            "event",
            "status",
            "actor",
            "parents",
            "observations",
        ],
        &[],
    )?;
    if string(member(evidence, "schema", "$")?, "$.schema")? != "ailig.evidence/0.1" {
        return Err("$.schema: unsupported evidence schema".into());
    }
    identifier(member(evidence, "id", "$")?, "$.id")?;
    validate_hash(member(evidence, "subject_hash", "$")?, "$.subject_hash")?;
    let event = string(member(evidence, "event", "$")?, "$.event")?;
    if ![
        "validated",
        "built",
        "tested",
        "simulated",
        "authorized",
        "executed",
        "rolled_back",
    ]
    .contains(&event)
    {
        return Err("$.event: unsupported event".into());
    }
    let status = string(member(evidence, "status", "$")?, "$.status")?;
    if !["passed", "failed", "blocked"].contains(&status) {
        return Err("$.status: unsupported status".into());
    }
    string(member(evidence, "actor", "$")?, "$.actor")?;
    let mut parent_ids = BTreeSet::new();
    for (index, parent) in array(member(evidence, "parents", "$")?, "$.parents", false)?
        .iter()
        .enumerate()
    {
        let parent = identifier(parent, &format!("$.parents[{index}]"))?;
        if !parent_ids.insert(parent) {
            return Err(format!("$.parents[{index}]: duplicate parent"));
        }
    }
    let observations = array(
        member(evidence, "observations", "$")?,
        "$.observations",
        false,
    )?;
    if status == "passed" && observations.is_empty() {
        return Err("$.observations: passed evidence requires observations".into());
    }
    let mut keys = BTreeSet::new();
    for (index, value) in observations.iter().enumerate() {
        let path = format!("$.observations[{index}]");
        let observation = object(value, &path)?;
        exact_keys(observation, &path, &["key", "value"], &[])?;
        let key = identifier(member(observation, "key", &path)?, &format!("{path}.key"))?;
        if !keys.insert(key) {
            return Err(format!("{path}.key: duplicate observation"));
        }
        let observed = member(observation, "value", &path)?;
        if observed.is_array()
            || observed.is_object()
            || observed
                .as_f64()
                .is_some_and(|_| !observed.is_i64() && !observed.is_u64())
        {
            return Err(format!("{path}.value: invalid scalar"));
        }
    }
    Ok(())
}

fn positive_coordinate(value: &Value, path: &str) -> Result<u64> {
    let coordinate = value
        .as_u64()
        .filter(|coordinate| *coordinate > 0)
        .ok_or_else(|| format!("{path}: must be a positive integer"))?;
    Ok(coordinate)
}

fn validate_source_location(value: &Value, path: &str) -> Result<()> {
    let location = object(value, path)?;
    exact_keys(location, path, &["line", "column", "end_column"], &[])?;
    positive_coordinate(member(location, "line", path)?, &format!("{path}.line"))?;
    let column = positive_coordinate(member(location, "column", path)?, &format!("{path}.column"))?;
    let end_column = positive_coordinate(
        member(location, "end_column", path)?,
        &format!("{path}.end_column"),
    )?;
    if end_column < column {
        return Err(format!("{path}.end_column: must not precede column"));
    }
    Ok(())
}

pub(crate) fn validate_source_map(value: &Value, module: Option<&Value>) -> Result<()> {
    reject_floats(value, "$")?;
    let source_map = object(value, "$")?;
    exact_keys(
        source_map,
        "$",
        &["schema", "source", "module_sha256", "operations"],
        &[],
    )?;
    if string(member(source_map, "schema", "$")?, "$.schema")? != "ailig.source-map/0.1" {
        return Err("$.schema: unsupported source map schema".into());
    }
    string(member(source_map, "source", "$")?, "$.source")?;
    validate_hash(member(source_map, "module_sha256", "$")?, "$.module_sha256")?;
    let mut operation_ids = Vec::new();
    let mut unique = BTreeSet::new();
    for (index, value) in array(member(source_map, "operations", "$")?, "$.operations", true)?
        .iter()
        .enumerate()
    {
        let path = format!("$.operations[{index}]");
        let entry = object(value, &path)?;
        exact_keys(
            entry,
            &path,
            &["operation_id", "statement"],
            &["expression"],
        )?;
        let operation_id = identifier(
            member(entry, "operation_id", &path)?,
            &format!("{path}.operation_id"),
        )?;
        if !unique.insert(operation_id.to_owned()) {
            return Err(format!("{path}.operation_id: duplicate operation"));
        }
        operation_ids.push(operation_id.to_owned());
        validate_source_location(
            member(entry, "statement", &path)?,
            &format!("{path}.statement"),
        )?;
        if let Some(expression) = entry.get("expression") {
            validate_source_location(expression, &format!("{path}.expression"))?;
        }
    }
    if let Some(module) = module {
        validate_module_impl(module)?;
        let actual_hash = canonical_hash(module)?;
        let declared_hash = string(member(source_map, "module_sha256", "$")?, "$.module_sha256")?;
        if declared_hash != actual_hash {
            return Err(format!(
                "$.module_sha256: module hash mismatch: expected {actual_hash}"
            ));
        }
        let module_object = object(module, "$")?;
        let expected_ids = array(
            member(module_object, "operations", "$")?,
            "$.operations",
            true,
        )?
        .iter()
        .enumerate()
        .map(|(index, operation)| {
            let path = format!("$.operations[{index}]");
            let operation = object(operation, &path)?;
            Ok(identifier(member(operation, "id", &path)?, &format!("{path}.id"))?.to_owned())
        })
        .collect::<Result<Vec<_>>>()?;
        if operation_ids != expected_ids {
            return Err("$.operations: operation IDs/order differ from module".into());
        }
    }
    Ok(())
}

pub(crate) fn validate_bundle_manifest(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let manifest = object(value, "$")?;
    exact_keys(
        manifest,
        "$",
        &["schema", "module_sha256", "source_map_sha256"],
        &[],
    )?;
    if string(member(manifest, "schema", "$")?, "$.schema")? != "ailig.bundle-manifest/0.1" {
        return Err("$.schema: unsupported bundle manifest schema".into());
    }
    validate_hash(member(manifest, "module_sha256", "$")?, "$.module_sha256")?;
    validate_hash(
        member(manifest, "source_map_sha256", "$")?,
        "$.source_map_sha256",
    )?;
    Ok(())
}

pub(crate) fn validate_store_recovery_plan(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let plan = object(value, "$")?;
    exact_keys(
        plan,
        "$",
        &[
            "schema",
            "generations_preserved",
            "temporary_files",
            "orphan_objects",
            "plan_sha256",
        ],
        &[],
    )?;
    if string(member(plan, "schema", "$")?, "$.schema")? != "ailig.store-recovery-plan/0.1" {
        return Err("$.schema: unsupported store recovery plan schema".into());
    }
    for field in ["generations_preserved", "orphan_objects"] {
        let path = format!("$.{field}");
        let mut identities = Vec::new();
        for (index, item) in array(member(plan, field, "$")?, &path, false)?
            .iter()
            .enumerate()
        {
            validate_hash(item, &format!("{path}[{index}]"))?;
            identities.push(string(item, &format!("{path}[{index}]"))?.to_owned());
        }
        let mut ordered = identities.clone();
        ordered.sort();
        ordered.dedup();
        if identities != ordered {
            return Err(format!("{path}: must be sorted and unique"));
        }
    }
    let mut temporary_files = Vec::new();
    for (index, item) in array(
        member(plan, "temporary_files", "$")?,
        "$.temporary_files",
        false,
    )?
    .iter()
    .enumerate()
    {
        let path = string(item, &format!("$.temporary_files[{index}]"))?;
        let Some((directory, name)) = path.split_once('/') else {
            return Err(format!(
                "$.temporary_files[{index}]: invalid temporary store path"
            ));
        };
        if !matches!(directory, "objects" | "generations" | "refs")
            || !name.starts_with('.')
            || name.len() < 2
            || name.len() > 256
            || name.contains('/')
        {
            return Err(format!(
                "$.temporary_files[{index}]: invalid temporary store path"
            ));
        }
        temporary_files.push(path.to_owned());
    }
    let mut ordered = temporary_files.clone();
    ordered.sort();
    ordered.dedup();
    if temporary_files != ordered {
        return Err("$.temporary_files: must be sorted and unique".into());
    }
    validate_hash(member(plan, "plan_sha256", "$")?, "$.plan_sha256")?;
    let mut unsigned = plan.clone();
    unsigned.remove("plan_sha256");
    let actual_hash = canonical_hash(&Value::Object(unsigned))?;
    if string(member(plan, "plan_sha256", "$")?, "$.plan_sha256")? != actual_hash {
        return Err("$.plan_sha256: recovery plan identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_store_usage(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let usage = object(value, "$")?;
    exact_keys(
        usage,
        "$",
        &[
            "schema",
            "generations",
            "objects",
            "object_bytes",
            "generation_bytes",
            "current_bundle",
            "state_sha256",
            "usage_sha256",
        ],
        &[],
    )?;
    if string(member(usage, "schema", "$")?, "$.schema")? != "ailig.store-usage/0.1" {
        return Err("$.schema: unsupported store usage schema".into());
    }
    for field in ["generations", "objects", "object_bytes", "generation_bytes"] {
        if member(usage, field, "$")?.as_u64().is_none() {
            return Err(format!("$.{field}: must be a non-negative integer"));
        }
    }
    let current = member(usage, "current_bundle", "$")?;
    if !current.is_null() {
        validate_hash(current, "$.current_bundle")?;
    }
    validate_hash(member(usage, "state_sha256", "$")?, "$.state_sha256")?;
    validate_hash(member(usage, "usage_sha256", "$")?, "$.usage_sha256")?;
    let mut unsigned = usage.clone();
    unsigned.remove("usage_sha256");
    let actual = canonical_hash(&Value::Object(unsigned))?;
    if string(member(usage, "usage_sha256", "$")?, "$.usage_sha256")? != actual {
        return Err("$.usage_sha256: store usage identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_store_quota_evaluation(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let evaluation = object(value, "$")?;
    exact_keys(
        evaluation,
        "$",
        &[
            "schema",
            "scope",
            "limits",
            "observed",
            "usage_sha256",
            "allowed",
            "violations",
            "evaluation_sha256",
        ],
        &[],
    )?;
    if string(member(evaluation, "schema", "$")?, "$.schema")? != "ailig.store-quota-evaluation/0.1"
        || !matches!(
            string(member(evaluation, "scope", "$")?, "$.scope")?,
            "store" | "current"
        )
    {
        return Err("$.schema: unsupported store quota evaluation".into());
    }
    let limits = object(member(evaluation, "limits", "$")?, "$.limits")?;
    let observed = object(member(evaluation, "observed", "$")?, "$.observed")?;
    exact_keys(
        limits,
        "$.limits",
        &["max_generations", "max_objects", "max_bytes"],
        &[],
    )?;
    exact_keys(
        observed,
        "$.observed",
        &["generations", "objects", "bytes"],
        &[],
    )?;
    let number = |map: &serde_json::Map<String, Value>, key: &str, path: &str| {
        member(map, key, path)?
            .as_u64()
            .ok_or_else(|| format!("{path}.{key}: must be a non-negative integer"))
    };
    let mut expected = Vec::new();
    if number(observed, "generations", "$.observed")?
        > number(limits, "max_generations", "$.limits")?
    {
        expected.push("generations");
    }
    if number(observed, "objects", "$.observed")? > number(limits, "max_objects", "$.limits")? {
        expected.push("objects");
    }
    if number(observed, "bytes", "$.observed")? > number(limits, "max_bytes", "$.limits")? {
        expected.push("bytes");
    }
    let violations = array(
        member(evaluation, "violations", "$")?,
        "$.violations",
        false,
    )?
    .iter()
    .map(|v| string(v, "$.violations").map(str::to_owned))
    .collect::<Result<Vec<_>>>()?;
    if violations != expected
        || member(evaluation, "allowed", "$")?.as_bool() != Some(expected.is_empty())
    {
        return Err("$.violations: quota decision does not match limits".into());
    }
    validate_hash(member(evaluation, "usage_sha256", "$")?, "$.usage_sha256")?;
    validate_hash(
        member(evaluation, "evaluation_sha256", "$")?,
        "$.evaluation_sha256",
    )?;
    let mut unsigned = evaluation.clone();
    unsigned.remove("evaluation_sha256");
    if string(
        member(evaluation, "evaluation_sha256", "$")?,
        "$.evaluation_sha256",
    )? != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.evaluation_sha256: quota evaluation identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_namespace_policy(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let policy = object(value, "$")?;
    exact_keys(
        policy,
        "$",
        &[
            "schema",
            "namespace",
            "owner",
            "capabilities",
            "policy_sha256",
        ],
        &[],
    )?;
    if string(member(policy, "schema", "$")?, "$.schema")? != "ailig.namespace-policy/0.1" {
        return Err("$.schema: unsupported namespace policy schema".into());
    }
    identifier(member(policy, "namespace", "$")?, "$.namespace")?;
    identifier(member(policy, "owner", "$")?, "$.owner")?;
    let original = array(
        member(policy, "capabilities", "$")?,
        "$.capabilities",
        false,
    )?
    .iter()
    .map(|v| string(v, "$.capabilities").map(str::to_owned))
    .collect::<Result<Vec<_>>>()?;
    let mut ordered = original.clone();
    ordered.sort();
    ordered.dedup();
    if original != ordered
        || original.iter().any(|v| {
            !matches!(
                v.as_str(),
                "namespace.bind" | "namespace.read" | "quota.evaluate"
            )
        })
    {
        return Err("$.capabilities: unsupported, unsorted or duplicate capability".into());
    }
    validate_hash(member(policy, "policy_sha256", "$")?, "$.policy_sha256")?;
    let mut unsigned = policy.clone();
    unsigned.remove("policy_sha256");
    if string(member(policy, "policy_sha256", "$")?, "$.policy_sha256")?
        != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.policy_sha256: namespace policy identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_principal(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let principal = object(value, "$")?;
    exact_keys(
        principal,
        "$",
        &[
            "schema",
            "principal",
            "algorithm",
            "public_key",
            "principal_sha256",
        ],
        &[],
    )?;
    if string(member(principal, "schema", "$")?, "$.schema")? != "ailig.principal/0.1" {
        return Err("$.schema: unsupported principal schema".into());
    }
    if string(member(principal, "algorithm", "$")?, "$.algorithm")? != "ed25519" {
        return Err("$.algorithm: unsupported principal algorithm".into());
    }
    let public_key = string(member(principal, "public_key", "$")?, "$.public_key")?;
    validate_hash(member(principal, "public_key", "$")?, "$.public_key")?;
    let key_bytes = (0..public_key.len())
        .step_by(2)
        .map(|index| u8::from_str_radix(&public_key[index..index + 2], 16))
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| "$.public_key: invalid Ed25519 public key".to_owned())?;
    let key_hash = format!("{:x}", Sha256::digest(key_bytes));
    let expected = format!("principal.{}", &key_hash[..32]);
    if string(member(principal, "principal", "$")?, "$.principal")? != expected {
        return Err("$.principal: principal does not derive from public key".into());
    }
    validate_hash(
        member(principal, "principal_sha256", "$")?,
        "$.principal_sha256",
    )?;
    let mut unsigned = principal.clone();
    unsigned.remove("principal_sha256");
    if string(
        member(principal, "principal_sha256", "$")?,
        "$.principal_sha256",
    )? != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.principal_sha256: principal artifact identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_principal_proof(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let proof = object(value, "$")?;
    exact_keys(
        proof,
        "$",
        &[
            "schema",
            "principal",
            "algorithm",
            "public_key",
            "audience",
            "action",
            "nonce",
            "issued_at",
            "expires_at",
            "signature",
            "proof_sha256",
        ],
        &[],
    )?;
    if string(member(proof, "schema", "$")?, "$.schema")? != "ailig.principal-proof/0.1"
        || string(member(proof, "algorithm", "$")?, "$.algorithm")? != "ed25519"
    {
        return Err("$.schema: unsupported principal proof".into());
    }
    let public_key = string(member(proof, "public_key", "$")?, "$.public_key")?;
    validate_hash(member(proof, "public_key", "$")?, "$.public_key")?;
    let key_bytes = decode_hex::<32>(public_key, "$.public_key")?;
    let key_hash = format!("{:x}", Sha256::digest(key_bytes));
    let expected = format!("principal.{}", &key_hash[..32]);
    if string(member(proof, "principal", "$")?, "$.principal")? != expected {
        return Err("$.principal: principal does not derive from public key".into());
    }
    identifier(member(proof, "audience", "$")?, "$.audience")?;
    identifier(member(proof, "action", "$")?, "$.action")?;
    validate_hash(member(proof, "nonce", "$")?, "$.nonce")?;
    let issued_at = member(proof, "issued_at", "$")?
        .as_u64()
        .ok_or_else(|| "$.issued_at: must be a non-negative Unix timestamp".to_owned())?;
    let expires_at = member(proof, "expires_at", "$")?
        .as_u64()
        .ok_or_else(|| "$.expires_at: must be a non-negative Unix timestamp".to_owned())?;
    if expires_at <= issued_at || expires_at > issued_at.saturating_add(300) {
        return Err("$.expires_at: proof lifetime must be between 1 and 300 seconds".into());
    }
    let signature_bytes = decode_hex::<64>(
        string(member(proof, "signature", "$")?, "$.signature")?,
        "$.signature",
    )?;
    let mut signed = proof.clone();
    signed.remove("signature");
    signed.remove("proof_sha256");
    let message = serde_json::to_vec(&Value::Object(signed)).map_err(|error| error.to_string())?;
    VerifyingKey::from_bytes(&key_bytes)
        .and_then(|key| key.verify_strict(&message, &Signature::from_bytes(&signature_bytes)))
        .map_err(|_| "$.signature: Ed25519 proof verification failed".to_owned())?;
    validate_hash(member(proof, "proof_sha256", "$")?, "$.proof_sha256")?;
    let mut unsigned = proof.clone();
    unsigned.remove("proof_sha256");
    if string(member(proof, "proof_sha256", "$")?, "$.proof_sha256")?
        != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.proof_sha256: principal proof identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_principal_acceptance(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let receipt = object(value, "$")?;
    exact_keys(
        receipt,
        "$",
        &[
            "schema",
            "proof_sha256",
            "principal",
            "audience",
            "action",
            "nonce",
            "accepted_at",
            "acceptance_sha256",
        ],
        &[],
    )?;
    if string(member(receipt, "schema", "$")?, "$.schema")? != "ailig.principal-acceptance/0.1" {
        return Err("$.schema: unsupported principal acceptance schema".into());
    }
    validate_hash(member(receipt, "proof_sha256", "$")?, "$.proof_sha256")?;
    let principal = string(member(receipt, "principal", "$")?, "$.principal")?;
    if principal.len() != 42
        || !principal.starts_with("principal.")
        || !principal[10..]
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err("$.principal: invalid principal identity".into());
    }
    identifier(member(receipt, "audience", "$")?, "$.audience")?;
    identifier(member(receipt, "action", "$")?, "$.action")?;
    validate_hash(member(receipt, "nonce", "$")?, "$.nonce")?;
    if member(receipt, "accepted_at", "$")?.as_u64().is_none() {
        return Err("$.accepted_at: must be a non-negative Unix timestamp".into());
    }
    validate_hash(
        member(receipt, "acceptance_sha256", "$")?,
        "$.acceptance_sha256",
    )?;
    let mut unsigned = receipt.clone();
    unsigned.remove("acceptance_sha256");
    if string(
        member(receipt, "acceptance_sha256", "$")?,
        "$.acceptance_sha256",
    )? != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.acceptance_sha256: principal acceptance identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_authorization_decision(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let decision = object(value, "$")?;
    exact_keys(
        decision,
        "$",
        &[
            "schema",
            "acceptance",
            "policy",
            "capability",
            "allowed",
            "reasons",
            "decision_sha256",
        ],
        &[],
    )?;
    if string(member(decision, "schema", "$")?, "$.schema")? != "ailig.authorization-decision/0.1" {
        return Err("$.schema: unsupported authorization decision schema".into());
    }
    validate_principal_acceptance(member(decision, "acceptance", "$")?)?;
    validate_namespace_policy(member(decision, "policy", "$")?)?;
    let acceptance = object(member(decision, "acceptance", "$")?, "$.acceptance")?;
    let policy = object(member(decision, "policy", "$")?, "$.policy")?;
    let capability = identifier(member(decision, "capability", "$")?, "$.capability")?;
    let capabilities = array(
        member(policy, "capabilities", "$.policy")?,
        "$.policy.capabilities",
        false,
    )?;
    let mut expected = Vec::new();
    if member(acceptance, "principal", "$.acceptance")? != member(policy, "owner", "$.policy")? {
        expected.push("principal_mismatch");
    }
    if string(
        member(acceptance, "action", "$.acceptance")?,
        "$.acceptance.action",
    )? != capability
    {
        expected.push("action_mismatch");
    }
    if !capabilities
        .iter()
        .any(|value| value.as_str() == Some(capability))
    {
        expected.push("capability_not_granted");
    }
    let reasons = array(member(decision, "reasons", "$")?, "$.reasons", false)?
        .iter()
        .map(|value| string(value, "$.reasons"))
        .collect::<Result<Vec<_>>>()?;
    if reasons != expected
        || member(decision, "allowed", "$")?.as_bool() != Some(expected.is_empty())
    {
        return Err("$.reasons: authorization decision does not match inputs".into());
    }
    validate_hash(
        member(decision, "decision_sha256", "$")?,
        "$.decision_sha256",
    )?;
    let mut unsigned = decision.clone();
    unsigned.remove("decision_sha256");
    if string(
        member(decision, "decision_sha256", "$")?,
        "$.decision_sha256",
    )? != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.decision_sha256: authorization decision identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_authorization_ticket(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let ticket = object(value, "$")?;
    exact_keys(
        ticket,
        "$",
        &[
            "schema",
            "decision_sha256",
            "principal",
            "namespace",
            "capability",
            "issued_at",
            "expires_at",
            "ticket_sha256",
        ],
        &[],
    )?;
    if string(member(ticket, "schema", "$")?, "$.schema")? != "ailig.authorization-ticket/0.1" {
        return Err("$.schema: unsupported authorization ticket schema".into());
    }
    validate_hash(member(ticket, "decision_sha256", "$")?, "$.decision_sha256")?;
    let principal = string(member(ticket, "principal", "$")?, "$.principal")?;
    if principal.len() != 42
        || !principal.starts_with("principal.")
        || !principal[10..]
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err("$.principal: invalid principal identity".into());
    }
    identifier(member(ticket, "namespace", "$")?, "$.namespace")?;
    identifier(member(ticket, "capability", "$")?, "$.capability")?;
    let issued = member(ticket, "issued_at", "$")?
        .as_u64()
        .ok_or("$.issued_at: must be a non-negative Unix timestamp")?;
    let expires = member(ticket, "expires_at", "$")?
        .as_u64()
        .ok_or("$.expires_at: must be a non-negative Unix timestamp")?;
    if expires <= issued || expires > issued.saturating_add(300) {
        return Err("$.expires_at: ticket lifetime must be between 1 and 300 seconds".into());
    }
    validate_hash(member(ticket, "ticket_sha256", "$")?, "$.ticket_sha256")?;
    let mut unsigned = ticket.clone();
    unsigned.remove("ticket_sha256");
    if string(member(ticket, "ticket_sha256", "$")?, "$.ticket_sha256")?
        != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.ticket_sha256: authorization ticket identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_authorization_record(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let record = object(value, "$")?;
    exact_keys(
        record,
        "$",
        &[
            "schema",
            "decision",
            "recorded_at",
            "ticket",
            "record_sha256",
        ],
        &[],
    )?;
    if string(member(record, "schema", "$")?, "$.schema")? != "ailig.authorization-record/0.1" {
        return Err("$.schema: unsupported authorization record schema".into());
    }
    let decision_value = member(record, "decision", "$")?;
    validate_authorization_decision(decision_value)?;
    let decision = object(decision_value, "$.decision")?;
    let recorded = member(record, "recorded_at", "$")?
        .as_u64()
        .ok_or("$.recorded_at: must be a non-negative Unix timestamp")?;
    let ticket_value = member(record, "ticket", "$")?;
    if member(decision, "allowed", "$.decision")?.as_bool() == Some(true) {
        validate_authorization_ticket(ticket_value)?;
        let ticket = object(ticket_value, "$.ticket")?;
        let acceptance = object(
            member(decision, "acceptance", "$.decision")?,
            "$.decision.acceptance",
        )?;
        let policy = object(
            member(decision, "policy", "$.decision")?,
            "$.decision.policy",
        )?;
        if member(ticket, "decision_sha256", "$.ticket")?
            != member(decision, "decision_sha256", "$.decision")?
            || member(ticket, "principal", "$.ticket")?
                != member(acceptance, "principal", "$.decision.acceptance")?
            || member(ticket, "namespace", "$.ticket")?
                != member(policy, "namespace", "$.decision.policy")?
            || member(ticket, "capability", "$.ticket")?
                != member(decision, "capability", "$.decision")?
            || member(ticket, "issued_at", "$.ticket")?.as_u64() != Some(recorded)
        {
            return Err("$.ticket: ticket does not match authorization decision".into());
        }
    } else if !ticket_value.is_null() {
        return Err("$.ticket: denied decision cannot issue a ticket".into());
    }
    validate_hash(member(record, "record_sha256", "$")?, "$.record_sha256")?;
    let mut unsigned = record.clone();
    unsigned.remove("record_sha256");
    if string(member(record, "record_sha256", "$")?, "$.record_sha256")?
        != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.record_sha256: authorization record identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_ticket_consumption(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let receipt = object(value, "$")?;
    exact_keys(
        receipt,
        "$",
        &[
            "schema",
            "ticket_sha256",
            "decision_sha256",
            "principal",
            "namespace",
            "capability",
            "consumed_at",
            "consumption_sha256",
        ],
        &[],
    )?;
    if string(member(receipt, "schema", "$")?, "$.schema")? != "ailig.ticket-consumption/0.1" {
        return Err("$.schema: unsupported ticket consumption schema".into());
    }
    validate_hash(member(receipt, "ticket_sha256", "$")?, "$.ticket_sha256")?;
    validate_hash(
        member(receipt, "decision_sha256", "$")?,
        "$.decision_sha256",
    )?;
    let principal = string(member(receipt, "principal", "$")?, "$.principal")?;
    if principal.len() != 42
        || !principal.starts_with("principal.")
        || !principal[10..]
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
    {
        return Err("$.principal: invalid principal identity".into());
    }
    identifier(member(receipt, "namespace", "$")?, "$.namespace")?;
    identifier(member(receipt, "capability", "$")?, "$.capability")?;
    if member(receipt, "consumed_at", "$")?.as_u64().is_none() {
        return Err("$.consumed_at: must be a non-negative Unix timestamp".into());
    }
    validate_hash(
        member(receipt, "consumption_sha256", "$")?,
        "$.consumption_sha256",
    )?;
    let mut unsigned = receipt.clone();
    unsigned.remove("consumption_sha256");
    if string(
        member(receipt, "consumption_sha256", "$")?,
        "$.consumption_sha256",
    )? != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.consumption_sha256: ticket consumption identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate_simulated_effect(value: &Value) -> Result<()> {
    reject_floats(value, "$")?;
    let effect = object(value, "$")?;
    exact_keys(
        effect,
        "$",
        &[
            "schema",
            "consumption_sha256",
            "operation",
            "namespace",
            "simulated",
            "result",
            "effect_sha256",
        ],
        &[],
    )?;
    if string(member(effect, "schema", "$")?, "$.schema")? != "ailig.simulated-effect/0.1"
        || string(member(effect, "operation", "$")?, "$.operation")? != "namespace.read"
        || member(effect, "simulated", "$")?.as_bool() != Some(true)
    {
        return Err("$.schema: unsupported or non-simulated effect".into());
    }
    validate_hash(
        member(effect, "consumption_sha256", "$")?,
        "$.consumption_sha256",
    )?;
    identifier(member(effect, "namespace", "$")?, "$.namespace")?;
    let result = object(member(effect, "result", "$")?, "$.result")?;
    exact_keys(result, "$.result", &["exists"], &[])?;
    if member(result, "exists", "$.result")?.as_bool() != Some(true) {
        return Err("$.result.exists: simulation result must be true".into());
    }
    validate_hash(member(effect, "effect_sha256", "$")?, "$.effect_sha256")?;
    let mut unsigned = effect.clone();
    unsigned.remove("effect_sha256");
    if string(member(effect, "effect_sha256", "$")?, "$.effect_sha256")?
        != canonical_hash(&Value::Object(unsigned))?
    {
        return Err("$.effect_sha256: simulated effect identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn validate(kind: &str, value: &Value) -> Result<()> {
    match kind {
        "project" => crate::project_manifest_0_1::validate_project_manifest_0_1(value),
        "project-v3" => crate::project_manifest_0_3::validate_project_manifest_0_3(value),
        "project-lock" => crate::project_lock_0_1::validate_project_lock_0_1(value, None),
        "project-build" => crate::project_build_0_1::validate_project_build_0_1(value),
        "test-case" => crate::project_test_0_1::validate_project_test_case_0_1(value),
        "test-report" => crate::project_test_0_1::validate_project_test_report_0_1(value),
        "test-report-v2" => crate::project_test_0_2::validate_project_test_report_0_2(value),
        "language-type-descriptor" => {
            crate::type_system_0_2::validate_language_type_descriptor(value)
        }
        "language-type-descriptor-v3" => {
            crate::type_system_0_2::validate_language_type_descriptor_0_3(value)
        }
        "typed-module-interface" => crate::typed_module_0_2::validate_typed_module_interface(value),
        "typed-module-interface-v3" => {
            crate::typed_module_0_2::validate_typed_module_interface_0_3(value)
        }
        "typed-function-body" => {
            crate::typed_function_body_0_2::validate_typed_function_body(value)
        }
        "typed-function-body-v3" => {
            crate::typed_function_body_0_3::validate_typed_function_body_0_3(value)
        }
        "typed-execution-receipt" => {
            crate::cir_executor_0_2::validate_typed_execution_receipt(value)
        }
        "executor-capacity" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "executor_id",
                    "observed_epoch_sha256",
                    "max_wall_time_ms",
                    "max_cpu_time_ms",
                    "max_memory_bytes",
                    "max_read_bytes",
                    "max_write_bytes",
                    "max_output_bytes",
                    "max_processes",
                    "queue_capacity",
                    "queue_depth",
                    "recovery_reserved",
                    "supports_hard_budget",
                    "read_only",
                    "capacity_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.executor-capacity/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
                || member(item, "supports_hard_budget", "$")?
                    .as_bool()
                    .is_none()
            {
                return Err("$.schema: unsupported or mutating executor capacity".into());
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            validate_hash(
                member(item, "observed_epoch_sha256", "$")?,
                "$.observed_epoch_sha256",
            )?;
            let limits = [
                ("max_wall_time_ms", 1, 86_400_000),
                ("max_cpu_time_ms", 1, 86_400_000),
                ("max_memory_bytes", 1_048_576, 1_099_511_627_776),
                ("max_read_bytes", 0, 1_099_511_627_776),
                ("max_write_bytes", 0, 1_099_511_627_776),
                ("max_output_bytes", 0, 1_073_741_824),
                ("max_processes", 1, 4_096),
                ("queue_capacity", 1, 65_536),
                ("queue_depth", 0, 65_536),
                ("recovery_reserved", 0, 65_535),
            ];
            for (name, minimum, maximum) in limits {
                let current = member(item, name, "$")?
                    .as_u64()
                    .ok_or_else(|| format!("$.{name}: executor capacity limit out of range"))?;
                if current < minimum || current > maximum {
                    return Err(format!("$.{name}: executor capacity limit out of range"));
                }
            }
            let wall = member(item, "max_wall_time_ms", "$")?.as_u64().unwrap();
            let cpu = member(item, "max_cpu_time_ms", "$")?.as_u64().unwrap();
            let processes = member(item, "max_processes", "$")?.as_u64().unwrap();
            if cpu > wall * processes {
                return Err(
                    "$.max_cpu_time_ms: executor CPU capacity exceeds process-wall envelope".into(),
                );
            }
            let queue_capacity = member(item, "queue_capacity", "$")?.as_u64().unwrap();
            let queue_depth = member(item, "queue_depth", "$")?.as_u64().unwrap();
            let recovery_reserved = member(item, "recovery_reserved", "$")?.as_u64().unwrap();
            if queue_depth > queue_capacity || recovery_reserved >= queue_capacity {
                return Err("$.queue_capacity: invalid executor queue capacity".into());
            }
            validate_hash(member(item, "capacity_sha256", "$")?, "$.capacity_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("capacity_sha256");
            if string(member(item, "capacity_sha256", "$")?, "$.capacity_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.capacity_sha256: executor capacity identity mismatch".into());
            }
            Ok(())
        }
        "task-admission" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            let schema = string(member(item, "schema", "$")?, "$.schema")?;
            let v2 = schema == "ailig.task-admission/0.2";
            if schema != "ailig.task-admission/0.1" && !v2 {
                return Err("$.schema: unsupported or effectful task admission".into());
            }
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "task_sha256",
                    "resource_budget_sha256",
                    "capacity_sha256",
                    "decision",
                    "reason",
                    "enqueue",
                    "authorize",
                    "apply",
                    "read_only",
                    "admission_sha256",
                ],
                if v2 {
                    &["schedule_sha256", "observed_elapsed_ms"]
                } else {
                    &[]
                },
            )?;
            if member(item, "enqueue", "$")?.as_bool() != Some(false)
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or effectful task admission".into());
            }
            for name in ["task_sha256", "resource_budget_sha256", "capacity_sha256"] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?;
            }
            if v2 {
                validate_hash(member(item, "schedule_sha256", "$")?, "$.schedule_sha256")?;
                let elapsed = member(item, "observed_elapsed_ms", "$")?
                    .as_u64()
                    .ok_or("$.observed_elapsed_ms: observed elapsed time out of range")?;
                if elapsed > 604_800_000 {
                    return Err("$.observed_elapsed_ms: observed elapsed time out of range".into());
                }
            }
            let pair = (
                string(member(item, "decision", "$")?, "$.decision")?,
                string(member(item, "reason", "$")?, "$.reason")?,
            );
            let valid_pair = if v2 {
                matches!(
                    pair,
                    ("accepted", "capacity-and-schedule-available")
                        | ("deferred", "not-yet-eligible")
                        | ("deferred", "general-queue-capacity-reserved")
                        | ("rejected-budget", "hard-budget-unsupported")
                        | ("rejected-budget", "budget-exceeds-capacity")
                        | ("rejected-schedule", "schedule-expired")
                )
            } else {
                matches!(
                    pair,
                    ("accepted", "capacity-available")
                        | ("deferred", "general-queue-capacity-reserved")
                        | ("rejected-budget", "hard-budget-unsupported")
                        | ("rejected-budget", "budget-exceeds-capacity")
                )
            };
            if !valid_pair {
                return Err("$.decision: invalid task admission decision/reason pair".into());
            }
            validate_hash(member(item, "admission_sha256", "$")?, "$.admission_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("admission_sha256");
            if string(member(item, "admission_sha256", "$")?, "$.admission_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.admission_sha256: task admission identity mismatch".into());
            }
            Ok(())
        }
        "task-schedule" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "observed_epoch_sha256",
                    "eligible_after_ms",
                    "deadline_ms",
                    "priority_class",
                    "criticality",
                    "cancellation_policy",
                    "cancellation_grace_ms",
                    "authorize",
                    "enqueue",
                    "read_only",
                    "schedule_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.task-schedule/0.1"
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "enqueue", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or effectful task schedule".into());
            }
            validate_hash(
                member(item, "observed_epoch_sha256", "$")?,
                "$.observed_epoch_sha256",
            )?;
            let eligible = member(item, "eligible_after_ms", "$")?
                .as_u64()
                .ok_or("$.eligible_after_ms: task schedule time out of range")?;
            let deadline = member(item, "deadline_ms", "$")?
                .as_u64()
                .ok_or("$.deadline_ms: task schedule time out of range")?;
            let grace = member(item, "cancellation_grace_ms", "$")?
                .as_u64()
                .ok_or("$.cancellation_grace_ms: task schedule time out of range")?;
            if eligible > 604_800_000 || !(1..=604_800_000).contains(&deadline) || grace > 60_000 {
                return Err("$.deadline_ms: task schedule time out of range".into());
            }
            if eligible >= deadline {
                return Err("$.deadline_ms: task deadline must follow eligibility".into());
            }
            let priority = string(member(item, "priority_class", "$")?, "$.priority_class")?;
            if !matches!(priority, "background" | "normal" | "urgent") {
                return Err("$.priority_class: invalid task priority class".into());
            }
            let criticality = string(member(item, "criticality", "$")?, "$.criticality")?;
            if !matches!(criticality, "cognitive" | "infrastructure" | "recovery") {
                return Err("$.criticality: invalid task criticality".into());
            }
            let cancellation = string(
                member(item, "cancellation_policy", "$")?,
                "$.cancellation_policy",
            )?;
            if !matches!(cancellation, "cooperative" | "terminate-after-grace") {
                return Err("$.cancellation_policy: invalid task cancellation policy".into());
            }
            if cancellation == "cooperative" && grace != 0 {
                return Err("$.cancellation_grace_ms: cooperative cancellation cannot declare termination grace".into());
            }
            validate_hash(member(item, "schedule_sha256", "$")?, "$.schedule_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("schedule_sha256");
            if string(member(item, "schedule_sha256", "$")?, "$.schedule_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.schedule_sha256: task schedule identity mismatch".into());
            }
            Ok(())
        }
        "task-queue-entry" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "queue_id",
                    "task_sha256",
                    "admission_sha256",
                    "schedule_sha256",
                    "idempotency_key_sha256",
                    "observed_epoch_sha256",
                    "queued_elapsed_ms",
                    "state",
                    "authorize",
                    "apply",
                    "read_only",
                    "entry_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.task-queue-entry/0.1"
                || string(member(item, "state", "$")?, "$.state")? != "queued"
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or effectful task queue entry".into());
            }
            identifier(member(item, "queue_id", "$")?, "$.queue_id")?;
            for name in [
                "task_sha256",
                "admission_sha256",
                "schedule_sha256",
                "idempotency_key_sha256",
                "observed_epoch_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            let elapsed = member(item, "queued_elapsed_ms", "$")?
                .as_u64()
                .ok_or("$.queued_elapsed_ms: queued elapsed time out of range")?;
            if elapsed > 604_800_000 {
                return Err("$.queued_elapsed_ms: queued elapsed time out of range".into());
            }
            validate_hash(member(item, "entry_sha256", "$")?, "$.entry_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("entry_sha256");
            if string(member(item, "entry_sha256", "$")?, "$.entry_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.entry_sha256: task queue entry identity mismatch".into());
            }
            Ok(())
        }
        "task-queue-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "entries",
                    "total",
                    "criticality_counts",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.task-queue-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating task queue inventory".into());
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            if entries.len() > 65_536 {
                return Err("$.entries: too many task queue entries".into());
            }
            let mut identities = vec![];
            let mut counts =
                BTreeMap::from([("cognitive", 0_u64), ("infrastructure", 0), ("recovery", 0)]);
            for (index, current) in entries.iter().enumerate() {
                let path = format!("$.entries[{index}]");
                let pair = object(current, &path)?;
                exact_keys(pair, &path, &["entry", "schedule"], &[])?;
                let entry = member(pair, "entry", &path)?;
                let schedule = member(pair, "schedule", &path)?;
                validate("task-queue-entry", entry)?;
                validate("task-schedule", schedule)?;
                if entry["schedule_sha256"] != schedule["schedule_sha256"]
                    || entry["observed_epoch_sha256"] != schedule["observed_epoch_sha256"]
                {
                    return Err(format!("{path}: task queue schedule binding mismatch"));
                }
                identities.push(entry["entry_sha256"].as_str().unwrap());
                *counts
                    .get_mut(schedule["criticality"].as_str().unwrap())
                    .unwrap() += 1
            }
            let mut ordered = identities.clone();
            ordered.sort();
            ordered.dedup();
            if identities != ordered {
                return Err("$.entries: task queue entries must be unique and sorted".into());
            }
            if member(item, "total", "$")?.as_u64() != Some(entries.len() as u64) {
                return Err("$.total: task queue inventory total mismatch".into());
            }
            let declared_counts = object(
                member(item, "criticality_counts", "$")?,
                "$.criticality_counts",
            )?;
            exact_keys(
                declared_counts,
                "$.criticality_counts",
                &["cognitive", "infrastructure", "recovery"],
                &[],
            )?;
            for (name, expected) in counts {
                if member(declared_counts, name, "$.criticality_counts")?.as_u64() != Some(expected)
                {
                    return Err("$.criticality_counts: task queue inventory counts mismatch".into());
                }
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.inventory_sha256: task queue inventory identity mismatch".into());
            }
            Ok(())
        }
        "task-queue-selection" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "inventory_sha256",
                    "observed_epoch_sha256",
                    "observed_elapsed_ms",
                    "max_priority_burst",
                    "consecutive_priority_picks",
                    "found",
                    "selected_entry_sha256",
                    "reason",
                    "next_consecutive_priority_picks",
                    "dequeue",
                    "authorize",
                    "read_only",
                    "selection_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.task-queue-selection/0.1"
                || member(item, "dequeue", "$")?.as_bool() != Some(false)
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or effectful task queue selection".into());
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            validate_hash(
                member(item, "observed_epoch_sha256", "$")?,
                "$.observed_epoch_sha256",
            )?;
            let elapsed = member(item, "observed_elapsed_ms", "$")?
                .as_u64()
                .ok_or("$.observed_elapsed_ms: task queue selection integer out of range")?;
            let maximum = member(item, "max_priority_burst", "$")?
                .as_u64()
                .ok_or("$.max_priority_burst: task queue selection integer out of range")?;
            let current = member(item, "consecutive_priority_picks", "$")?
                .as_u64()
                .ok_or("$.consecutive_priority_picks: task queue selection integer out of range")?;
            let next = member(item, "next_consecutive_priority_picks", "$")?
                .as_u64()
                .ok_or(
                    "$.next_consecutive_priority_picks: task queue selection integer out of range",
                )?;
            if elapsed > 604_800_000
                || !(1..=1024).contains(&maximum)
                || current > maximum
                || next > maximum
            {
                return Err(
                    "$.max_priority_burst: task queue priority burst state is inconsistent".into(),
                );
            }
            let found = member(item, "found", "$")?
                .as_bool()
                .ok_or("$.found: task queue selection found must be boolean")?;
            let selected = member(item, "selected_entry_sha256", "$")?;
            let reason = string(member(item, "reason", "$")?, "$.reason")?;
            if found {
                validate_hash(selected, "$.selected_entry_sha256")?;
                if !matches!(
                    reason,
                    "recovery-first" | "priority-order" | "priority-burst-relief"
                ) {
                    return Err("$.reason: invalid found task queue selection reason".into());
                }
            } else if !selected.is_null() || reason != "no-eligible-task" {
                return Err(
                    "$.selected_entry_sha256: empty task queue selection must be canonical".into(),
                );
            }
            validate_hash(member(item, "selection_sha256", "$")?, "$.selection_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("selection_sha256");
            if string(member(item, "selection_sha256", "$")?, "$.selection_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.selection_sha256: task queue selection identity mismatch".into());
            }
            Ok(())
        }
        "task-queue-claim" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "sequence",
                    "previous_claim_sha256",
                    "queue_entry_sha256",
                    "selection_sha256",
                    "executor_id",
                    "capacity_sha256",
                    "observed_epoch_sha256",
                    "claimed_elapsed_ms",
                    "lease_deadline_ms",
                    "fairness_before",
                    "fairness_after",
                    "state",
                    "start",
                    "authorize",
                    "apply",
                    "read_only",
                    "claim_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.task-queue-claim/0.1"
                || string(member(item, "state", "$")?, "$.state")? != "claimed"
                || member(item, "start", "$")?.as_bool() != Some(false)
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or executing task queue claim".into());
            }
            let sequence = member(item, "sequence", "$")?
                .as_u64()
                .ok_or("$.sequence: task queue claim sequence out of range")?;
            if sequence > u32::MAX as u64 {
                return Err("$.sequence: task queue claim sequence out of range".into());
            }
            let previous = member(item, "previous_claim_sha256", "$")?;
            if !previous.is_null() {
                validate_hash(previous, "$.previous_claim_sha256")?
            }
            if (sequence == 0) != previous.is_null() {
                return Err(
                    "$.previous_claim_sha256: task queue claim predecessor mismatch".into(),
                );
            }
            for name in [
                "queue_entry_sha256",
                "selection_sha256",
                "capacity_sha256",
                "observed_epoch_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            let claimed = member(item, "claimed_elapsed_ms", "$")?
                .as_u64()
                .ok_or("$.claimed_elapsed_ms: task queue claim integer out of range")?;
            let deadline = member(item, "lease_deadline_ms", "$")?
                .as_u64()
                .ok_or("$.lease_deadline_ms: task queue claim integer out of range")?;
            let before = member(item, "fairness_before", "$")?
                .as_u64()
                .ok_or("$.fairness_before: task queue claim integer out of range")?;
            let after = member(item, "fairness_after", "$")?
                .as_u64()
                .ok_or("$.fairness_after: task queue claim integer out of range")?;
            if claimed > 604_800_000
                || deadline > 604_800_000
                || deadline <= claimed
                || before > 1024
                || after > 1024
            {
                return Err("$.lease_deadline_ms: task queue claim lease must follow claim".into());
            }
            validate_hash(member(item, "claim_sha256", "$")?, "$.claim_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("claim_sha256");
            if string(member(item, "claim_sha256", "$")?, "$.claim_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.claim_sha256: task queue claim identity mismatch".into());
            }
            Ok(())
        }
        "task-queue-claim-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "observed_epoch_sha256",
                    "observed_elapsed_ms",
                    "entries",
                    "total",
                    "status_counts",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-queue-claim-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating task queue claim inventory".into());
            }
            validate_hash(
                member(item, "observed_epoch_sha256", "$")?,
                "$.observed_epoch_sha256",
            )?;
            let epoch = string(
                member(item, "observed_epoch_sha256", "$")?,
                "$.observed_epoch_sha256",
            )?;
            let elapsed = member(item, "observed_elapsed_ms", "$")?
                .as_u64()
                .ok_or("$.observed_elapsed_ms: observed elapsed time out of range")?;
            if elapsed > 604_800_000 {
                return Err("$.observed_elapsed_ms: observed elapsed time out of range".into());
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            if entries.len() > 65_536 {
                return Err("$.entries: too many task queue claims".into());
            }
            let mut previous = Value::Null;
            let mut seen = BTreeSet::new();
            let mut counts =
                BTreeMap::from([("active", 0_u64), ("expired", 0), ("stale-epoch", 0)]);
            for (index, current) in entries.iter().enumerate() {
                let path = format!("$.entries[{index}]");
                let pair = object(current, &path)?;
                exact_keys(pair, &path, &["claim", "status"], &[])?;
                let claim = member(pair, "claim", &path)?;
                validate("task-queue-claim", claim)?;
                if claim["sequence"].as_u64() != Some(index as u64)
                    || claim["previous_claim_sha256"] != previous
                    || !seen.insert(claim["queue_entry_sha256"].as_str().unwrap())
                {
                    return Err(format!("{path}: task queue claim chain is invalid"));
                }
                previous = claim["claim_sha256"].clone();
                let expected = if claim["observed_epoch_sha256"] != epoch {
                    "stale-epoch"
                } else if elapsed < claim["lease_deadline_ms"].as_u64().unwrap() {
                    "active"
                } else {
                    "expired"
                };
                if string(member(pair, "status", &path)?, &format!("{path}.status"))? != expected {
                    return Err(format!("{path}.status: task queue claim status mismatch"));
                }
                *counts.get_mut(expected).unwrap() += 1
            }
            if member(item, "total", "$")?.as_u64() != Some(entries.len() as u64) {
                return Err("$.total: task queue claim inventory total mismatch".into());
            }
            let declared = object(member(item, "status_counts", "$")?, "$.status_counts")?;
            exact_keys(
                declared,
                "$.status_counts",
                &["active", "expired", "stale-epoch"],
                &[],
            )?;
            for (name, expected) in counts {
                if member(declared, name, "$.status_counts")?.as_u64() != Some(expected) {
                    return Err(
                        "$.status_counts: task queue claim inventory counts mismatch".into(),
                    );
                }
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.inventory_sha256: task queue claim inventory identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-start-request" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "claim_sha256",
                    "claim_inventory_sha256",
                    "consumption_sha256",
                    "principal",
                    "executor_id",
                    "backend_operation",
                    "state",
                    "authorized",
                    "start",
                    "apply",
                    "read_only",
                    "request_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.task-start-request/0.1"
                || string(
                    member(item, "backend_operation", "$")?,
                    "$.backend_operation",
                )? != "process.start"
                || string(member(item, "state", "$")?, "$.state")? != "dispatch-requested"
                || member(item, "authorized", "$")?.as_bool() != Some(true)
                || member(item, "start", "$")?.as_bool() != Some(false)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or executing task start request".into());
            }
            for name in [
                "claim_sha256",
                "claim_inventory_sha256",
                "consumption_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            let principal = string(member(item, "principal", "$")?, "$.principal")?;
            let suffix = principal.strip_prefix("principal.").unwrap_or("");
            if suffix.len() != 32
                || !suffix
                    .bytes()
                    .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
            {
                return Err("$.principal: invalid principal identity".into());
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            validate_hash(member(item, "request_sha256", "$")?, "$.request_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("request_sha256");
            if string(member(item, "request_sha256", "$")?, "$.request_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.request_sha256: task start request identity mismatch".into());
            }
            Ok(())
        }
        "task-backend-start-evidence" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "request_sha256",
                    "claim_sha256",
                    "executor_id",
                    "observed_epoch_sha256",
                    "started_elapsed_ms",
                    "backend_instance_sha256",
                    "process_identity_sha256",
                    "control_channel_sha256",
                    "observation_sha256",
                    "observed_running",
                    "exit_observed",
                    "read_only",
                    "evidence_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-backend-start-evidence/0.1"
                || member(item, "observed_running", "$")?.as_bool() != Some(true)
                || member(item, "exit_observed", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported backend start evidence".into());
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            for name in [
                "request_sha256",
                "claim_sha256",
                "observed_epoch_sha256",
                "backend_instance_sha256",
                "process_identity_sha256",
                "control_channel_sha256",
                "observation_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            if member(item, "started_elapsed_ms", "$")?
                .as_u64()
                .is_none_or(|value| value > 604_800_000)
            {
                return Err("$.started_elapsed_ms: backend start time out of range".into());
            }
            validate_hash(member(item, "evidence_sha256", "$")?, "$.evidence_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("evidence_sha256");
            if string(member(item, "evidence_sha256", "$")?, "$.evidence_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.evidence_sha256: backend start evidence identity mismatch".into());
            }
            Ok(())
        }
        "task-running-receipt" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            let schema = string(member(item, "schema", "$")?, "$.schema")?;
            let v2 = schema == "ailig.task-running-receipt/0.2";
            if schema != "ailig.task-running-receipt/0.1" && !v2 {
                return Err("$.schema: unsupported task running receipt".into());
            }
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "request_sha256",
                    "claim_sha256",
                    "evidence_sha256",
                    "executor_id",
                    "process_identity_sha256",
                    "control_channel_sha256",
                    "state",
                    "start",
                    "apply",
                    "read_only",
                    "receipt_sha256",
                ],
                if v2 {
                    &["attestation_sha256", "trust_evaluation_sha256", "trusted"]
                } else {
                    &[]
                },
            )?;
            if string(member(item, "state", "$")?, "$.state")? != "running"
                || member(item, "start", "$")?.as_bool() != Some(true)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported task running receipt".into());
            }
            if v2 {
                validate_hash(
                    member(item, "attestation_sha256", "$")?,
                    "$.attestation_sha256",
                )?;
                validate_hash(
                    member(item, "trust_evaluation_sha256", "$")?,
                    "$.trust_evaluation_sha256",
                )?;
                if member(item, "trusted", "$")?.as_bool() != Some(true) {
                    return Err("$.trusted: running receipt 0.2 requires trusted evaluation".into());
                }
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            for name in [
                "request_sha256",
                "claim_sha256",
                "evidence_sha256",
                "process_identity_sha256",
                "control_channel_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            validate_hash(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("receipt_sha256");
            if string(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.receipt_sha256: task running receipt identity mismatch".into());
            }
            Ok(())
        }
        "task-process-outcome" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "running_receipt_sha256",
                    "executor_id",
                    "process_identity_sha256",
                    "control_channel_sha256",
                    "observed_elapsed_ms",
                    "termination",
                    "exit_code",
                    "success",
                    "cancelled",
                    "deadline_exceeded",
                    "terminal",
                    "read_only",
                    "outcome_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.task-process-outcome/0.1"
                || member(item, "terminal", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported task process outcome".into());
            }
            validate_hash(
                member(item, "running_receipt_sha256", "$")?,
                "$.running_receipt_sha256",
            )?;
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            validate_hash(
                member(item, "process_identity_sha256", "$")?,
                "$.process_identity_sha256",
            )?;
            validate_hash(
                member(item, "control_channel_sha256", "$")?,
                "$.control_channel_sha256",
            )?;
            if member(item, "observed_elapsed_ms", "$")?
                .as_u64()
                .is_none_or(|elapsed| elapsed > 604_800_000)
            {
                return Err("$.observed_elapsed_ms: process outcome time out of range".into());
            }
            let code = member(item, "exit_code", "$")?
                .as_i64()
                .filter(|code| (-2_147_483_648..=2_147_483_647).contains(code))
                .ok_or("$.exit_code: process exit code out of range")?;
            let termination = string(member(item, "termination", "$")?, "$.termination")?;
            let expected = match termination {
                "completed" => (true, false, false),
                "failed" => (false, false, false),
                "cancelled" => (false, true, false),
                "deadline" => (false, false, true),
                _ => return Err("$.termination: process outcome state mismatch".into()),
            };
            let actual = (
                member(item, "success", "$")?.as_bool(),
                member(item, "cancelled", "$")?.as_bool(),
                member(item, "deadline_exceeded", "$")?.as_bool(),
            );
            if actual != (Some(expected.0), Some(expected.1), Some(expected.2))
                || ((termination == "completed") != (code == 0))
            {
                return Err("$.termination: process outcome state mismatch".into());
            }
            validate_hash(member(item, "outcome_sha256", "$")?, "$.outcome_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("outcome_sha256");
            if string(member(item, "outcome_sha256", "$")?, "$.outcome_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.outcome_sha256: task process outcome identity mismatch".into());
            }
            Ok(())
        }
        "task-process-identity" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "pid",
                    "platform",
                    "start_token",
                    "executable_sha256",
                    "observer_nonce",
                    "read_only",
                    "identity_sha256",
                ],
                &[],
            )?;
            let platform = string(member(item, "platform", "$")?, "$.platform")?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-identity/0.1"
                || !matches!(platform, "windows" | "linux")
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported task process identity".into());
            }
            if member(item, "pid", "$")?
                .as_u64()
                .is_none_or(|pid| pid == 0 || pid > 4_294_967_295)
            {
                return Err("$.pid: invalid process id".into());
            }
            let token = string(member(item, "start_token", "$")?, "$.start_token")?;
            if token.is_empty()
                || token.len() > 32
                || !token.bytes().all(|byte| byte.is_ascii_digit())
            {
                return Err("$.start_token: invalid process start token".into());
            }
            validate_hash(
                member(item, "executable_sha256", "$")?,
                "$.executable_sha256",
            )?;
            validate_hash(member(item, "observer_nonce", "$")?, "$.observer_nonce")?;
            validate_hash(member(item, "identity_sha256", "$")?, "$.identity_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("identity_sha256");
            if string(member(item, "identity_sha256", "$")?, "$.identity_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.identity_sha256: task process identity mismatch".into());
            }
            Ok(())
        }
        "task-process-reconciliation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "entries",
                    "count",
                    "mutated",
                    "read_only",
                    "reconciliation_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-reconciliation/0.1"
                || member(item, "mutated", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating process reconciliation".into());
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            if entries.len() > 65_536 {
                return Err(
                    "$.entries: process reconciliation entries must be unique and sorted".into(),
                );
            }
            let mut identities = Vec::new();
            for (index, raw) in entries.iter().enumerate() {
                let path = format!("$.entries[{index}]");
                let entry = object(raw, &path)?;
                exact_keys(
                    entry,
                    &path,
                    &[
                        "request_sha256",
                        "running_receipt_sha256",
                        "process_identity_sha256",
                        "state",
                        "reattachable",
                        "action",
                    ],
                    &[],
                )?;
                validate_hash(
                    member(entry, "request_sha256", &path)?,
                    &format!("{path}.request_sha256"),
                )?;
                validate_hash(
                    member(entry, "running_receipt_sha256", &path)?,
                    &format!("{path}.running_receipt_sha256"),
                )?;
                let identity = member(entry, "process_identity_sha256", &path)?;
                if !identity.is_null() {
                    validate_hash(identity, &format!("{path}.process_identity_sha256"))?
                }
                let state = string(member(entry, "state", &path)?, &format!("{path}.state"))?;
                let expected = match state {
                    "running" => "live-unmanaged",
                    "gone" => "terminal-unobserved",
                    "reused-or-changed" => "identity-conflict",
                    "identity-unavailable" => "manual-reconciliation",
                    _ => {
                        return Err(format!(
                            "{path}: invalid process reconciliation classification"
                        ));
                    }
                };
                if string(member(entry, "action", &path)?, &format!("{path}.action"))? != expected
                    || member(entry, "reattachable", &path)?.as_bool() != Some(false)
                    || ((state == "identity-unavailable") != identity.is_null())
                {
                    return Err(format!(
                        "{path}: invalid process reconciliation classification"
                    ));
                }
                identities.push(
                    string(
                        member(entry, "request_sha256", &path)?,
                        &format!("{path}.request_sha256"),
                    )?
                    .to_string(),
                )
            }
            let mut sorted = identities.clone();
            sorted.sort();
            sorted.dedup();
            if identities != sorted {
                return Err(
                    "$.entries: process reconciliation entries must be unique and sorted".into(),
                );
            }
            if member(item, "count", "$")?.as_u64() != Some(entries.len() as u64) {
                return Err("$.count: process reconciliation count mismatch".into());
            }
            validate_hash(
                member(item, "reconciliation_sha256", "$")?,
                "$.reconciliation_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("reconciliation_sha256");
            if string(
                member(item, "reconciliation_sha256", "$")?,
                "$.reconciliation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.reconciliation_sha256: process reconciliation identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-process-adoption-request" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "reconciliation_sha256",
                    "request_sha256",
                    "running_receipt_sha256",
                    "process_identity_sha256",
                    "consumption_sha256",
                    "principal",
                    "executor_id",
                    "state",
                    "authorized",
                    "adopted",
                    "mutated",
                    "read_only",
                    "adoption_request_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-adoption-request/0.1"
                || string(member(item, "state", "$")?, "$.state")? != "adoption-requested"
                || member(item, "authorized", "$")?.as_bool() != Some(true)
                || member(item, "adopted", "$")?.as_bool() != Some(false)
                || member(item, "mutated", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating process adoption request".into());
            }
            for name in [
                "reconciliation_sha256",
                "request_sha256",
                "running_receipt_sha256",
                "process_identity_sha256",
                "consumption_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            let principal = string(member(item, "principal", "$")?, "$.principal")?;
            let suffix = principal.strip_prefix("principal.").unwrap_or("");
            if suffix.len() != 32
                || !suffix
                    .bytes()
                    .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
            {
                return Err("$.principal: invalid principal identity".into());
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            validate_hash(
                member(item, "adoption_request_sha256", "$")?,
                "$.adoption_request_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("adoption_request_sha256");
            if string(
                member(item, "adoption_request_sha256", "$")?,
                "$.adoption_request_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.adoption_request_sha256: process adoption request identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-process-adoption-evidence" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "adoption_request_sha256",
                    "process_identity_sha256",
                    "platform",
                    "handle_instance_sha256",
                    "rights",
                    "identity_revalidated",
                    "control_handle_opened",
                    "adopted",
                    "effect",
                    "read_only",
                    "evidence_sha256",
                ],
                &[],
            )?;
            let rights = array(member(item, "rights", "$")?, "$.rights", true)?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-adoption-evidence/0.1"
                || string(member(item, "platform", "$")?, "$.platform")? != "windows"
                || rights
                    != &vec![
                        Value::String("query".into()),
                        Value::String("synchronize".into()),
                        Value::String("terminate".into()),
                    ]
                || member(item, "identity_revalidated", "$")?.as_bool() != Some(true)
                || member(item, "control_handle_opened", "$")?.as_bool() != Some(true)
                || member(item, "adopted", "$")?.as_bool() != Some(true)
                || member(item, "effect", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(false)
            {
                return Err("$.schema: unsupported process adoption evidence".into());
            }
            for name in [
                "adoption_request_sha256",
                "process_identity_sha256",
                "handle_instance_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            validate_hash(member(item, "evidence_sha256", "$")?, "$.evidence_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("evidence_sha256");
            if string(member(item, "evidence_sha256", "$")?, "$.evidence_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.evidence_sha256: process adoption evidence identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-process-adoption-attestation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "evidence",
                    "algorithm",
                    "public_key",
                    "signature",
                    "read_only",
                    "attestation_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-adoption-attestation/0.1"
                || string(member(item, "algorithm", "$")?, "$.algorithm")? != "ed25519"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported process adoption attestation".into());
            }
            validate(
                "task-process-adoption-evidence",
                member(item, "evidence", "$")?,
            )?;
            let public = string(member(item, "public_key", "$")?, "$.public_key")?;
            validate_hash(member(item, "public_key", "$")?, "$.public_key")?;
            let key = decode_hex::<32>(public, "$.public_key")?;
            let signature = decode_hex::<64>(
                string(member(item, "signature", "$")?, "$.signature")?,
                "$.signature",
            )?;
            let mut signed = item.clone();
            signed.remove("signature");
            signed.remove("attestation_sha256");
            let message =
                serde_json::to_vec(&Value::Object(signed)).map_err(|error| error.to_string())?;
            VerifyingKey::from_bytes(&key)
                .and_then(|value| value.verify_strict(&message, &Signature::from_bytes(&signature)))
                .map_err(|_| {
                    "$.signature: Ed25519 process adoption attestation verification failed"
                        .to_owned()
                })?;
            validate_hash(
                member(item, "attestation_sha256", "$")?,
                "$.attestation_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("attestation_sha256");
            if string(
                member(item, "attestation_sha256", "$")?,
                "$.attestation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.attestation_sha256: process adoption attestation identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-process-adoption-trust-evaluation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "policy_sha256",
                    "adoption_request_sha256",
                    "attestation_sha256",
                    "executor_id",
                    "public_key",
                    "status",
                    "reason",
                    "read_only",
                    "evaluation_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-adoption-trust-evaluation/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported process adoption trust evaluation".into());
            }
            for name in [
                "policy_sha256",
                "adoption_request_sha256",
                "attestation_sha256",
                "public_key",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            let pair = (
                string(member(item, "status", "$")?, "$.status")?,
                string(member(item, "reason", "$")?, "$.reason")?,
            );
            if !matches!(
                pair,
                ("trusted", "trusted-key")
                    | ("untrusted", "untrusted-key")
                    | ("untrusted", "executor-mismatch")
            ) {
                return Err("$.status: invalid process adoption trust result".into());
            }
            validate_hash(
                member(item, "evaluation_sha256", "$")?,
                "$.evaluation_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("evaluation_sha256");
            if string(
                member(item, "evaluation_sha256", "$")?,
                "$.evaluation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.evaluation_sha256: process adoption trust evaluation identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "task-adopted-control-receipt" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "adoption_request_sha256",
                    "adoption_evidence_sha256",
                    "attestation_sha256",
                    "trust_evaluation_sha256",
                    "executor_id",
                    "process_identity_sha256",
                    "handle_instance_sha256",
                    "state",
                    "trusted",
                    "control_available",
                    "apply",
                    "read_only",
                    "receipt_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-adopted-control-receipt/0.1"
                || string(member(item, "state", "$")?, "$.state")? != "adopted-control"
                || member(item, "trusted", "$")?.as_bool() != Some(true)
                || member(item, "control_available", "$")?.as_bool() != Some(true)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported adopted control receipt".into());
            }
            for name in [
                "adoption_request_sha256",
                "adoption_evidence_sha256",
                "attestation_sha256",
                "trust_evaluation_sha256",
                "process_identity_sha256",
                "handle_instance_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            validate_hash(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("receipt_sha256");
            if string(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.receipt_sha256: adopted control receipt identity mismatch".into());
            }
            Ok(())
        }
        "task-adopted-termination-receipt" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "adoption_request_sha256",
                    "adopted_control_receipt_sha256",
                    "termination_consumption_sha256",
                    "process_outcome_sha256",
                    "executor_id",
                    "process_identity_sha256",
                    "termination",
                    "exit_code",
                    "effect",
                    "terminal",
                    "read_only",
                    "receipt_sha256",
                ],
                &[],
            )?;
            let termination = string(member(item, "termination", "$")?, "$.termination")?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-adopted-termination-receipt/0.1"
                || !["failed", "cancelled", "deadline"].contains(&termination)
                || member(item, "effect", "$")?.as_bool() != Some(true)
                || member(item, "terminal", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported adopted termination receipt".into());
            }
            for name in [
                "adoption_request_sha256",
                "adopted_control_receipt_sha256",
                "termination_consumption_sha256",
                "process_outcome_sha256",
                "process_identity_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?;
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            member(item, "exit_code", "$")?
                .as_i64()
                .ok_or("$.exit_code: must be a signed 32-bit integer")?
                .try_into()
                .map(|_: i32| ())
                .map_err(|_| "$.exit_code: must be a signed 32-bit integer")?;
            validate_hash(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("receipt_sha256");
            if string(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.receipt_sha256: adopted termination receipt identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-adopted-termination-intent" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "adoption_request_sha256",
                    "adopted_control_receipt_sha256",
                    "termination_consumption_sha256",
                    "executor_id",
                    "process_identity_sha256",
                    "exit_code",
                    "state",
                    "effect",
                    "terminal",
                    "read_only",
                    "intent_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-adopted-termination-intent/0.1"
                || string(member(item, "state", "$")?, "$.state")? != "termination-intent"
                || member(item, "effect", "$")?.as_bool() != Some(true)
                || member(item, "terminal", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported adopted termination intent".into());
            }
            for name in [
                "adoption_request_sha256",
                "adopted_control_receipt_sha256",
                "termination_consumption_sha256",
                "process_identity_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?;
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            let code = member(item, "exit_code", "$")?
                .as_i64()
                .ok_or("$.exit_code: must be a signed 32-bit integer")?;
            if i32::try_from(code).is_err() {
                return Err("$.exit_code: must be a signed 32-bit integer".into());
            }
            validate_hash(member(item, "intent_sha256", "$")?, "$.intent_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("intent_sha256");
            if string(member(item, "intent_sha256", "$")?, "$.intent_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.intent_sha256: adopted termination intent identity mismatch".into());
            }
            Ok(())
        }
        "task-adopted-termination-reconciliation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "adoption_request_sha256",
                    "termination_intent_sha256",
                    "process_identity_sha256",
                    "observation",
                    "action",
                    "retry_automatic",
                    "mutated",
                    "read_only",
                    "reconciliation_sha256",
                ],
                &[],
            )?;
            let observation = string(member(item, "observation", "$")?, "$.observation")?;
            let action = match observation {
                "running" => "manual-review",
                "gone" => "terminal-outcome-missing",
                "reused-or-changed" => "identity-conflict",
                _ => return Err("$.observation: invalid adopted termination observation".into()),
            };
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-adopted-termination-reconciliation/0.1"
                || string(member(item, "action", "$")?, "$.action")? != action
                || member(item, "retry_automatic", "$")?.as_bool() != Some(false)
                || member(item, "mutated", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported adopted termination reconciliation".into());
            }
            for name in [
                "adoption_request_sha256",
                "termination_intent_sha256",
                "process_identity_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?;
            }
            validate_hash(
                member(item, "reconciliation_sha256", "$")?,
                "$.reconciliation_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("reconciliation_sha256");
            if string(
                member(item, "reconciliation_sha256", "$")?,
                "$.reconciliation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.reconciliation_sha256: adopted termination reconciliation identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "task-adopted-termination-resolution" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "adoption_request_sha256",
                    "termination_reconciliation_sha256",
                    "resolution_consumption_sha256",
                    "executor_id",
                    "process_identity_sha256",
                    "observation",
                    "resolution",
                    "state",
                    "closed",
                    "effect",
                    "read_only",
                    "resolution_sha256",
                ],
                &[],
            )?;
            let observation = string(member(item, "observation", "$")?, "$.observation")?;
            let expected = match observation {
                "running" => ("retain-pending", "pending", false),
                "gone" => ("close-terminal-unobserved", "resolved-unobserved", true),
                "reused-or-changed" => ("quarantine-identity-conflict", "resolved-conflict", true),
                _ => return Err("$.observation: invalid adopted termination observation".into()),
            };
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-adopted-termination-resolution/0.1"
                || string(member(item, "resolution", "$")?, "$.resolution")? != expected.0
                || string(member(item, "state", "$")?, "$.state")? != expected.1
                || member(item, "closed", "$")?.as_bool() != Some(expected.2)
                || member(item, "effect", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported adopted termination resolution".into());
            }
            for name in [
                "adoption_request_sha256",
                "termination_reconciliation_sha256",
                "resolution_consumption_sha256",
                "process_identity_sha256",
            ] {
                validate_hash(member(item, name, "$")?, &format!("$.{name}"))?;
            }
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            validate_hash(
                member(item, "resolution_sha256", "$")?,
                "$.resolution_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("resolution_sha256");
            if string(
                member(item, "resolution_sha256", "$")?,
                "$.resolution_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.resolution_sha256: adopted termination resolution identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-process-adoption-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "observed_elapsed_ms",
                    "entries",
                    "counts",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-adoption-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported process adoption inventory".into());
            }
            let observed = member(item, "observed_elapsed_ms", "$")?
                .as_u64()
                .ok_or("$.observed_elapsed_ms: invalid observation time")?;
            if observed > 604800000 {
                return Err("$.observed_elapsed_ms: invalid observation time".into());
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            if entries.len() > 65536 {
                return Err("$.entries: too many adoption entries".into());
            }
            let mut previous = None;
            let mut open = 0;
            let mut pending = 0;
            let mut resolved = 0;
            let mut terminal = 0;
            for (index, raw) in entries.iter().enumerate() {
                let path = format!("$.entries[{index}]");
                let entry = object(raw, &path)?;
                exact_keys(
                    entry,
                    &path,
                    &[
                        "adoption_request_sha256",
                        "process_identity_sha256",
                        "status",
                        "head_sha256",
                        "open",
                    ],
                    &[],
                )?;
                for name in [
                    "adoption_request_sha256",
                    "process_identity_sha256",
                    "head_sha256",
                ] {
                    validate_hash(member(entry, name, &path)?, &format!("{path}.{name}"))?;
                }
                let key = string(
                    member(entry, "adoption_request_sha256", &path)?,
                    &format!("{path}.adoption_request_sha256"),
                )?;
                if previous.is_some_and(|value: &str| value >= key) {
                    return Err(
                        "$.entries: adoption inventory entries must be unique and sorted".into(),
                    );
                }
                previous = Some(key);
                let status = string(member(entry, "status", &path)?, &format!("{path}.status"))?;
                let closed = [
                    "resolved-unobserved",
                    "resolved-conflict",
                    "cancelled",
                    "failed",
                    "deadline",
                ]
                .contains(&status);
                if member(entry, "open", &path)?.as_bool() != Some(!closed) {
                    return Err(format!("{path}.status: invalid adoption inventory state"));
                }
                if !closed {
                    open += 1;
                }
                if [
                    "termination-pending",
                    "termination-pending:running",
                    "termination-pending:gone",
                    "termination-pending:reused-or-changed",
                    "pending",
                ]
                .contains(&status)
                {
                    pending += 1;
                }
                if ["resolved-unobserved", "resolved-conflict"].contains(&status) {
                    resolved += 1;
                }
                if ["cancelled", "failed", "deadline"].contains(&status) {
                    terminal += 1;
                }
            }
            let counts = object(member(item, "counts", "$")?, "$.counts")?;
            exact_keys(
                counts,
                "$.counts",
                &["total", "open", "pending", "resolved", "terminal"],
                &[],
            )?;
            for (name, expected) in [
                ("total", entries.len()),
                ("open", open),
                ("pending", pending),
                ("resolved", resolved),
                ("terminal", terminal),
            ] {
                if member(counts, name, "$.counts")?.as_u64() != Some(expected as u64) {
                    return Err("$.counts: adoption inventory counts mismatch".into());
                }
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.inventory_sha256: process adoption inventory identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-process-adoption-inventory-diff" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "previous_inventory_sha256",
                    "current_inventory_sha256",
                    "transitions",
                    "counts",
                    "changed",
                    "read_only",
                    "diff_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-adoption-inventory-diff/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported process adoption inventory diff".into());
            }
            if !item["previous_inventory_sha256"].is_null() {
                validate_hash(
                    &item["previous_inventory_sha256"],
                    "$.previous_inventory_sha256",
                )?;
            }
            validate_hash(
                &item["current_inventory_sha256"],
                "$.current_inventory_sha256",
            )?;
            let transitions = array(member(item, "transitions", "$")?, "$.transitions", false)?;
            if transitions.len() > 65536 {
                return Err("$.transitions: too many inventory transitions".into());
            }
            let mut previous = None;
            let mut added = 0;
            let mut changed = 0;
            let mut removed = 0;
            for (index, raw) in transitions.iter().enumerate() {
                let path = format!("$.transitions[{index}]");
                let entry = object(raw, &path)?;
                exact_keys(
                    entry,
                    &path,
                    &[
                        "adoption_request_sha256",
                        "kind",
                        "from_status",
                        "to_status",
                        "from_head_sha256",
                        "to_head_sha256",
                    ],
                    &[],
                )?;
                validate_hash(
                    member(entry, "adoption_request_sha256", &path)?,
                    &format!("{path}.adoption_request_sha256"),
                )?;
                let key = entry["adoption_request_sha256"].as_str().unwrap();
                if previous.is_some_and(|value: &str| value >= key) {
                    return Err(
                        "$.transitions: inventory transitions must be unique and sorted".into(),
                    );
                }
                previous = Some(key);
                let kind = string(member(entry, "kind", &path)?, &format!("{path}.kind"))?;
                match kind {
                    "added" => added += 1,
                    "changed" => changed += 1,
                    "removed" => removed += 1,
                    _ => return Err(format!("{path}.kind: invalid inventory transition kind")),
                };
                for name in ["from_head_sha256", "to_head_sha256"] {
                    if !entry[name].is_null() {
                        validate_hash(&entry[name], &format!("{path}.{name}"))?;
                    }
                }
                if (kind == "added")
                    != (entry["from_status"].is_null() && entry["from_head_sha256"].is_null())
                    || (kind == "removed")
                        != (entry["to_status"].is_null() && entry["to_head_sha256"].is_null())
                {
                    return Err(format!("{path}: inventory transition shape mismatch"));
                }
            }
            let counts = object(member(item, "counts", "$")?, "$.counts")?;
            exact_keys(
                counts,
                "$.counts",
                &["added", "changed", "removed", "total"],
                &[],
            )?;
            for (name, expected) in [
                ("added", added),
                ("changed", changed),
                ("removed", removed),
                ("total", transitions.len()),
            ] {
                if counts[name].as_u64() != Some(expected as u64) {
                    return Err("$.counts: inventory diff counts mismatch".into());
                }
            }
            if item["changed"].as_bool() != Some(!transitions.is_empty()) {
                return Err("$.counts: inventory diff counts mismatch".into());
            }
            validate_hash(&item["diff_sha256"], "$.diff_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("diff_sha256");
            let expected_hash = canonical_hash(&Value::Object(unsigned))?;
            if item["diff_sha256"].as_str() != Some(expected_hash.as_str()) {
                return Err(
                    "$.diff_sha256: process adoption inventory diff identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-process-adoption-watchdog-evaluation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "inventory_diff_sha256",
                    "severity",
                    "alerts",
                    "counts",
                    "effect",
                    "read_only",
                    "evaluation_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-process-adoption-watchdog-evaluation/0.1"
                || item["effect"].as_bool() != Some(false)
                || item["read_only"].as_bool() != Some(true)
            {
                return Err("$.schema: unsupported process adoption watchdog evaluation".into());
            }
            validate_hash(&item["inventory_diff_sha256"], "$.inventory_diff_sha256")?;
            let alerts = array(&item["alerts"], "$.alerts", false)?;
            if alerts.len() > 65536 {
                return Err("$.alerts: too many watchdog alerts".into());
            }
            let mut previous = None;
            let mut info = 0;
            let mut warning = 0;
            let mut critical = 0;
            for (index, raw) in alerts.iter().enumerate() {
                let path = format!("$.alerts[{index}]");
                let alert = object(raw, &path)?;
                exact_keys(
                    alert,
                    &path,
                    &[
                        "adoption_request_sha256",
                        "severity",
                        "reason",
                        "route",
                        "action",
                    ],
                    &[],
                )?;
                validate_hash(
                    &alert["adoption_request_sha256"],
                    &format!("{path}.adoption_request_sha256"),
                )?;
                let key = alert["adoption_request_sha256"].as_str().unwrap();
                if previous.is_some_and(|value: &str| value >= key) {
                    return Err("$.alerts: watchdog alerts must be unique and sorted".into());
                }
                previous = Some(key);
                match alert["severity"].as_str() {
                    Some("info") => info += 1,
                    Some("warning") => warning += 1,
                    Some("critical") => critical += 1,
                    _ => return Err(format!("{path}: invalid watchdog alert")),
                };
                if ![
                    "chain-added",
                    "state-changed",
                    "termination-pending",
                    "terminal-outcome-missing",
                    "identity-conflict",
                    "chain-removed",
                ]
                .contains(&alert["reason"].as_str().unwrap_or(""))
                    || !["orchestrator", "operator"]
                        .contains(&alert["route"].as_str().unwrap_or(""))
                    || alert["action"] != "notify-only"
                {
                    return Err(format!("{path}: invalid watchdog alert"));
                }
            }
            let counts = object(&item["counts"], "$.counts")?;
            exact_keys(
                counts,
                "$.counts",
                &["info", "warning", "critical", "total"],
                &[],
            )?;
            for (name, expected) in [
                ("info", info),
                ("warning", warning),
                ("critical", critical),
                ("total", alerts.len()),
            ] {
                if counts[name].as_u64() != Some(expected as u64) {
                    return Err("$.counts: watchdog severity counts mismatch".into());
                }
            }
            let severity = if critical > 0 {
                "critical"
            } else if warning > 0 {
                "warning"
            } else if info > 0 {
                "info"
            } else {
                "none"
            };
            if item["severity"] != severity {
                return Err("$.counts: watchdog severity counts mismatch".into());
            }
            validate_hash(&item["evaluation_sha256"], "$.evaluation_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("evaluation_sha256");
            let expected = canonical_hash(&Value::Object(unsigned))?;
            if item["evaluation_sha256"].as_str() != Some(expected.as_str()) {
                return Err("$.evaluation_sha256: watchdog evaluation identity mismatch".into());
            }
            Ok(())
        }
        "task-process-adoption-watchdog-acknowledgement" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "watchdog_evaluation_sha256",
                    "acknowledgement_consumption_sha256",
                    "principal",
                    "namespace",
                    "severity",
                    "alert_count",
                    "state",
                    "effect",
                    "read_only",
                    "acknowledgement_sha256",
                ],
                &[],
            )?;
            if string(&item["schema"], "$.schema")?
                != "ailig.task-process-adoption-watchdog-acknowledgement/0.1"
                || item["namespace"] != "watchdog.process-adoption"
                || !["none", "info", "warning", "critical"]
                    .contains(&item["severity"].as_str().unwrap_or(""))
                || item["state"] != "acknowledged"
                || item["effect"].as_bool() != Some(false)
                || item["read_only"].as_bool() != Some(true)
            {
                return Err("$.schema: unsupported watchdog acknowledgement".into());
            }
            validate_hash(
                &item["watchdog_evaluation_sha256"],
                "$.watchdog_evaluation_sha256",
            )?;
            validate_hash(
                &item["acknowledgement_consumption_sha256"],
                "$.acknowledgement_consumption_sha256",
            )?;
            string(&item["principal"], "$.principal")?;
            if item["alert_count"]
                .as_u64()
                .is_none_or(|count| count > 65536)
            {
                return Err("$.alert_count: invalid watchdog alert count".into());
            }
            validate_hash(&item["acknowledgement_sha256"], "$.acknowledgement_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("acknowledgement_sha256");
            let expected = canonical_hash(&Value::Object(unsigned))?;
            if item["acknowledgement_sha256"].as_str() != Some(expected.as_str()) {
                return Err(
                    "$.acknowledgement_sha256: watchdog acknowledgement identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-process-adoption-watchdog-backlog" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "observed_elapsed_ms",
                    "entries",
                    "counts",
                    "read_only",
                    "backlog_sha256",
                ],
                &[],
            )?;
            if item["schema"] != "ailig.task-process-adoption-watchdog-backlog/0.1"
                || item["read_only"].as_bool() != Some(true)
            {
                return Err("$.schema: unsupported watchdog backlog".into());
            }
            if item["observed_elapsed_ms"]
                .as_u64()
                .is_none_or(|value| value > 604800000)
            {
                return Err("$.observed_elapsed_ms: invalid backlog observation time".into());
            }
            let entries = array(&item["entries"], "$.entries", false)?;
            if entries.len() > 65536 {
                return Err("$.entries: too many backlog entries".into());
            }
            let mut previous = None;
            let mut pending = 0;
            let mut acknowledged = 0;
            let mut pending_info = 0;
            let mut pending_warning = 0;
            let mut pending_critical = 0;
            for (index, raw) in entries.iter().enumerate() {
                let path = format!("$.entries[{index}]");
                let entry = object(raw, &path)?;
                exact_keys(
                    entry,
                    &path,
                    &[
                        "watchdog_evaluation_sha256",
                        "severity",
                        "alert_count",
                        "status",
                        "head_sha256",
                    ],
                    &[],
                )?;
                for name in ["watchdog_evaluation_sha256", "head_sha256"] {
                    validate_hash(&entry[name], &format!("{path}.{name}"))?;
                }
                let key = entry["watchdog_evaluation_sha256"].as_str().unwrap();
                if previous.is_some_and(|value: &str| value >= key) {
                    return Err("$.entries: backlog entries must be unique and sorted".into());
                }
                previous = Some(key);
                let severity = entry["severity"].as_str().unwrap_or("");
                let status = entry["status"].as_str().unwrap_or("");
                if !["none", "info", "warning", "critical"].contains(&severity)
                    || !["pending", "acknowledged"].contains(&status)
                    || entry["alert_count"]
                        .as_u64()
                        .is_none_or(|value| value > 65536)
                {
                    return Err(format!("{path}: invalid watchdog backlog entry"));
                }
                if status == "pending" {
                    pending += 1;
                    if severity == "info" {
                        pending_info += 1
                    } else if severity == "warning" {
                        pending_warning += 1
                    } else if severity == "critical" {
                        pending_critical += 1
                    }
                } else {
                    acknowledged += 1
                }
            }
            let counts = object(&item["counts"], "$.counts")?;
            exact_keys(
                counts,
                "$.counts",
                &[
                    "total",
                    "pending",
                    "acknowledged",
                    "pending_info",
                    "pending_warning",
                    "pending_critical",
                ],
                &[],
            )?;
            for (name, expected) in [
                ("total", entries.len()),
                ("pending", pending),
                ("acknowledged", acknowledged),
                ("pending_info", pending_info),
                ("pending_warning", pending_warning),
                ("pending_critical", pending_critical),
            ] {
                if counts[name].as_u64() != Some(expected as u64) {
                    return Err("$.counts: watchdog backlog counts mismatch".into());
                }
            }
            validate_hash(&item["backlog_sha256"], "$.backlog_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("backlog_sha256");
            let expected = canonical_hash(&Value::Object(unsigned))?;
            if item["backlog_sha256"].as_str() != Some(expected.as_str()) {
                return Err("$.backlog_sha256: watchdog backlog identity mismatch".into());
            }
            Ok(())
        }
        "task-backend-start-attestation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "evidence",
                    "algorithm",
                    "public_key",
                    "signature",
                    "read_only",
                    "attestation_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-backend-start-attestation/0.1"
                || string(member(item, "algorithm", "$")?, "$.algorithm")? != "ed25519"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported backend start attestation".into());
            }
            validate(
                "task-backend-start-evidence",
                member(item, "evidence", "$")?,
            )?;
            let public = string(member(item, "public_key", "$")?, "$.public_key")?;
            validate_hash(member(item, "public_key", "$")?, "$.public_key")?;
            let key = decode_hex::<32>(public, "$.public_key")?;
            let signature = decode_hex::<64>(
                string(member(item, "signature", "$")?, "$.signature")?,
                "$.signature",
            )?;
            let mut signed = item.clone();
            signed.remove("signature");
            signed.remove("attestation_sha256");
            let message =
                serde_json::to_vec(&Value::Object(signed)).map_err(|error| error.to_string())?;
            VerifyingKey::from_bytes(&key)
                .and_then(|value| value.verify_strict(&message, &Signature::from_bytes(&signature)))
                .map_err(|_| {
                    "$.signature: Ed25519 backend attestation verification failed".to_owned()
                })?;
            validate_hash(
                member(item, "attestation_sha256", "$")?,
                "$.attestation_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("attestation_sha256");
            if string(
                member(item, "attestation_sha256", "$")?,
                "$.attestation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.attestation_sha256: backend start attestation identity mismatch".into(),
                );
            }
            Ok(())
        }
        "task-backend-trust-policy" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "policy_id",
                    "executor_id",
                    "trusted_public_keys",
                    "read_only",
                    "policy_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-backend-trust-policy/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported backend trust policy".into());
            }
            identifier(member(item, "policy_id", "$")?, "$.policy_id")?;
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            let keys = array(
                member(item, "trusted_public_keys", "$")?,
                "$.trusted_public_keys",
                true,
            )?;
            if keys.len() > 64 {
                return Err("$.trusted_public_keys: trusted backend keys must be nonempty, unique and sorted".into());
            }
            let mut identities = vec![];
            for (index, key) in keys.iter().enumerate() {
                validate_hash(key, &format!("$.trusted_public_keys[{index}]"))?;
                identities.push(key.as_str().unwrap())
            }
            let mut ordered = identities.clone();
            ordered.sort();
            ordered.dedup();
            if identities != ordered {
                return Err("$.trusted_public_keys: trusted backend keys must be nonempty, unique and sorted".into());
            }
            validate_hash(member(item, "policy_sha256", "$")?, "$.policy_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("policy_sha256");
            if string(member(item, "policy_sha256", "$")?, "$.policy_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.policy_sha256: backend trust policy identity mismatch".into());
            }
            Ok(())
        }
        "task-backend-trust-evaluation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "policy_sha256",
                    "attestation_sha256",
                    "executor_id",
                    "public_key",
                    "status",
                    "reason",
                    "read_only",
                    "evaluation_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.task-backend-trust-evaluation/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported backend trust evaluation".into());
            }
            validate_hash(member(item, "policy_sha256", "$")?, "$.policy_sha256")?;
            validate_hash(
                member(item, "attestation_sha256", "$")?,
                "$.attestation_sha256",
            )?;
            identifier(member(item, "executor_id", "$")?, "$.executor_id")?;
            validate_hash(member(item, "public_key", "$")?, "$.public_key")?;
            let pair = (
                string(member(item, "status", "$")?, "$.status")?,
                string(member(item, "reason", "$")?, "$.reason")?,
            );
            if !matches!(
                pair,
                ("trusted", "trusted-key")
                    | ("untrusted", "untrusted-key")
                    | ("untrusted", "executor-mismatch")
            ) {
                return Err("$.status: invalid backend trust result".into());
            }
            validate_hash(
                member(item, "evaluation_sha256", "$")?,
                "$.evaluation_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("evaluation_sha256");
            if string(
                member(item, "evaluation_sha256", "$")?,
                "$.evaluation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.evaluation_sha256: backend trust evaluation identity mismatch".into(),
                );
            }
            Ok(())
        }
        "async-task" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "operation",
                    "arguments",
                    "resource_budget_sha256",
                    "idempotency_key_sha256",
                    "dependencies",
                    "state",
                    "authorize",
                    "apply",
                    "read_only",
                    "task_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.async-task/0.1"
                || string(member(item, "state", "$")?, "$.state")? != "proposed"
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or executable asynchronous task".into());
            }
            identifier(member(item, "operation", "$")?, "$.operation")?;
            let arguments = object(member(item, "arguments", "$")?, "$.arguments")?;
            if arguments.len() > 32 {
                return Err("$.arguments: too many asynchronous task arguments".into());
            }
            for (name, current) in arguments {
                identifier(&Value::String(name.clone()), &format!("$.arguments.{name}"))?;
                if !(current.is_null()
                    || current.is_string()
                    || current.is_boolean()
                    || current.as_i64().is_some()
                    || current.as_u64().is_some())
                {
                    return Err(format!(
                        "$.arguments.{name}: asynchronous task arguments must be scalar"
                    ));
                }
            }
            validate_hash(
                member(item, "resource_budget_sha256", "$")?,
                "$.resource_budget_sha256",
            )?;
            validate_hash(
                member(item, "idempotency_key_sha256", "$")?,
                "$.idempotency_key_sha256",
            )?;
            let dependencies = array(member(item, "dependencies", "$")?, "$.dependencies", false)?;
            if dependencies.len() > 64 {
                return Err("$.dependencies: too many asynchronous task dependencies".into());
            }
            let mut identities = vec![];
            for (index, value_dependency) in dependencies.iter().enumerate() {
                let path = format!("$.dependencies[{index}]");
                let dependency = object(value_dependency, &path)?;
                exact_keys(dependency, &path, &["task_sha256", "policy"], &[])?;
                validate_hash(
                    member(dependency, "task_sha256", &path)?,
                    &format!("{path}.task_sha256"),
                )?;
                identities.push(dependency["task_sha256"].as_str().unwrap());
                if ![
                    "require-success",
                    "require-completion",
                    "optional",
                    "continue-on-failure",
                    "cancel-with-parent",
                ]
                .contains(&string(
                    member(dependency, "policy", &path)?,
                    &format!("{path}.policy"),
                )?) {
                    return Err(format!(
                        "{path}.policy: invalid asynchronous dependency policy"
                    ));
                }
            }
            let mut ordered = identities.clone();
            ordered.sort();
            ordered.dedup();
            if identities != ordered {
                return Err(
                    "$.dependencies: asynchronous task dependencies must be unique and sorted"
                        .into(),
                );
            }
            validate_hash(member(item, "task_sha256", "$")?, "$.task_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("task_sha256");
            if string(member(item, "task_sha256", "$")?, "$.task_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.task_sha256: asynchronous task identity mismatch".into());
            }
            Ok(())
        }
        "resource-budget" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "max_wall_time_ms",
                    "max_cpu_time_ms",
                    "max_memory_bytes",
                    "max_read_bytes",
                    "max_write_bytes",
                    "max_output_bytes",
                    "max_processes",
                    "enforcement",
                    "authorize",
                    "read_only",
                    "budget_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.resource-budget/0.1"
                || string(member(item, "enforcement", "$")?, "$.enforcement")? != "hard"
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or authorizing resource budget".into());
            }
            let limits = [
                ("max_wall_time_ms", 1, 86_400_000),
                ("max_cpu_time_ms", 1, 86_400_000),
                ("max_memory_bytes", 1_048_576, 1_099_511_627_776),
                ("max_read_bytes", 0, 1_099_511_627_776),
                ("max_write_bytes", 0, 1_099_511_627_776),
                ("max_output_bytes", 0, 1_073_741_824),
                ("max_processes", 1, 4096),
            ];
            for (key, minimum, maximum) in limits {
                let current = member(item, key, "$")?
                    .as_u64()
                    .ok_or_else(|| format!("$.{key}: resource budget limit out of range"))?;
                if current < minimum || current > maximum {
                    return Err(format!("$.{key}: resource budget limit out of range"));
                }
            }
            let wall = item["max_wall_time_ms"].as_u64().unwrap();
            let processes = item["max_processes"].as_u64().unwrap();
            if item["max_cpu_time_ms"].as_u64().unwrap() > wall * processes {
                return Err(
                    "$.max_cpu_time_ms: resource budget CPU time exceeds process-wall envelope"
                        .into(),
                );
            }
            validate_hash(member(item, "budget_sha256", "$")?, "$.budget_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("budget_sha256");
            if string(member(item, "budget_sha256", "$")?, "$.budget_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.budget_sha256: resource budget identity mismatch".into());
            }
            Ok(())
        }
        "module" => validate_module_impl(value),
        "project-v2" => crate::validate_project_manifest_0_2(value),
        "project-build-v2" => crate::validate_project_build_0_2(value),
        "project-build-v3" => crate::validate_project_build_0_3(value),
        "project-build-v4" => crate::validate_project_build_0_4(value),
        "patch" => validate_patch(value),
        "evidence" => validate_evidence(value),
        "source-map" => validate_source_map(value, None),
        "bundle-manifest" => validate_bundle_manifest(value),
        "store-recovery-plan" => validate_store_recovery_plan(value),
        "store-usage" => validate_store_usage(value),
        "store-quota-evaluation" => validate_store_quota_evaluation(value),
        "namespace-policy" => validate_namespace_policy(value),
        "principal" => validate_principal(value),
        "principal-proof" => validate_principal_proof(value),
        "principal-acceptance" => validate_principal_acceptance(value),
        "authorization-decision" => validate_authorization_decision(value),
        "authorization-ticket" => validate_authorization_ticket(value),
        "authorization-record" => validate_authorization_record(value),
        "ticket-consumption" => validate_ticket_consumption(value),
        "simulated-effect" => validate_simulated_effect(value),
        "read-effect" => {
            reject_floats(value, "$")?;
            let e = object(value, "$")?;
            exact_keys(
                e,
                "$",
                &[
                    "schema",
                    "consumption_sha256",
                    "operation",
                    "namespace",
                    "generation",
                    "read_only",
                    "effect_sha256",
                ],
                &[],
            )?;
            if string(member(e, "schema", "$")?, "$.schema")? != "ailig.read-effect/0.1"
                || string(member(e, "operation", "$")?, "$.operation")? != "namespace.read"
                || member(e, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating read effect".into());
            }
            validate_hash(
                member(e, "consumption_sha256", "$")?,
                "$.consumption_sha256",
            )?;
            identifier(member(e, "namespace", "$")?, "$.namespace")?;
            validate_hash(member(e, "generation", "$")?, "$.generation")?;
            validate_hash(member(e, "effect_sha256", "$")?, "$.effect_sha256")?;
            let mut u = e.clone();
            u.remove("effect_sha256");
            if string(member(e, "effect_sha256", "$")?, "$.effect_sha256")?
                != canonical_hash(&Value::Object(u))?
            {
                return Err("$.effect_sha256: read effect identity mismatch".into());
            }
            Ok(())
        }
        "effect-context" => {
            reject_floats(value, "$")?;
            let c = object(value, "$")?;
            exact_keys(
                c,
                "$",
                &[
                    "schema",
                    "authorization_root",
                    "store_root",
                    "context_sha256",
                ],
                &[],
            )?;
            if string(member(c, "schema", "$")?, "$.schema")? != "ailig.effect-context/0.1" {
                return Err("$.schema: unsupported effect context schema".into());
            }
            let a = identifier(
                member(c, "authorization_root", "$")?,
                "$.authorization_root",
            )?;
            let s = identifier(member(c, "store_root", "$")?, "$.store_root")?;
            if a == s {
                return Err("$.store_root: authorization and store roots must be distinct".into());
            }
            validate_hash(member(c, "context_sha256", "$")?, "$.context_sha256")?;
            let mut u = c.clone();
            u.remove("context_sha256");
            if string(member(c, "context_sha256", "$")?, "$.context_sha256")?
                != canonical_hash(&Value::Object(u))?
            {
                return Err("$.context_sha256: effect context identity mismatch".into());
            }
            Ok(())
        }
        "effect-session-receipt" => {
            reject_floats(value, "$")?;
            let r = object(value, "$")?;
            exact_keys(
                r,
                "$",
                &[
                    "schema",
                    "context_sha256",
                    "operator_config_sha256",
                    "authorization_root",
                    "store_root",
                    "receipt_sha256",
                ],
                &[],
            )?;
            if string(member(r, "schema", "$.")?, "$.schema")? != "ailig.effect-session-receipt/0.1"
            {
                return Err("$.schema: unsupported effect session receipt schema".into());
            }
            validate_hash(member(r, "context_sha256", "$")?, "$.context_sha256")?;
            validate_hash(
                member(r, "operator_config_sha256", "$")?,
                "$.operator_config_sha256",
            )?;
            let a = identifier(
                member(r, "authorization_root", "$")?,
                "$.authorization_root",
            )?;
            let s = identifier(member(r, "store_root", "$")?, "$.store_root")?;
            if a == s {
                return Err("$.store_root: authorization and store roots must be distinct".into());
            }
            validate_hash(member(r, "receipt_sha256", "$")?, "$.receipt_sha256")?;
            let mut u = r.clone();
            u.remove("receipt_sha256");
            if string(member(r, "receipt_sha256", "$")?, "$.receipt_sha256")?
                != canonical_hash(&Value::Object(u))?
            {
                return Err("$.receipt_sha256: effect session receipt identity mismatch".into());
            }
            Ok(())
        }
        "effect-outcome" => {
            reject_floats(value, "$")?;
            let o = object(value, "$")?;
            exact_keys(
                o,
                "$",
                &[
                    "schema",
                    "operation",
                    "request_sha256",
                    "status",
                    "effect",
                    "error",
                    "outcome_sha256",
                ],
                &[],
            )?;
            if string(member(o, "schema", "$")?, "$.schema")? != "ailig.effect-outcome/0.1"
                || string(member(o, "operation", "$")?, "$.operation")? != "namespace.read"
            {
                return Err("$.schema: unsupported effect outcome".into());
            }
            validate_hash(member(o, "request_sha256", "$")?, "$.request_sha256")?;
            match string(member(o, "status", "$")?, "$.status")? {
                "ok" => {
                    validate("read-effect", member(o, "effect", "$")?)?;
                    if !member(o, "error", "$")?.is_null() {
                        return Err("$.error: success outcome cannot contain error".into());
                    }
                }
                "error" => {
                    if !member(o, "effect", "$")?.is_null() {
                        return Err("$.effect: error outcome cannot contain effect".into());
                    }
                    let error = object(member(o, "error", "$")?, "$.error")?;
                    exact_keys(error, "$.error", &["code", "retryable"], &[])?;
                    let code = string(member(error, "code", "$.error")?, "$.error.code")?;
                    if ![
                        "authorization_unavailable",
                        "authorization_mismatch",
                        "namespace_unbound",
                        "invalid_context",
                        "invalid_request",
                        "store_unavailable",
                    ]
                    .contains(&code)
                    {
                        return Err("$.error.code: unknown effect error code".into());
                    }
                    if member(error, "retryable", "$.error")?.as_bool().is_none() {
                        return Err("$.error.retryable: expected boolean".into());
                    }
                }
                _ => return Err("$.status: unknown effect outcome status".into()),
            }
            validate_hash(member(o, "outcome_sha256", "$")?, "$.outcome_sha256")?;
            let mut unsigned = o.clone();
            unsigned.remove("outcome_sha256");
            if string(member(o, "outcome_sha256", "$")?, "$.outcome_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.outcome_sha256: effect outcome identity mismatch".into());
            }
            Ok(())
        }
        "retry-policy" => {
            reject_floats(value, "$")?;
            let p = object(value, "$")?;
            exact_keys(
                p,
                "$",
                &[
                    "schema",
                    "operation",
                    "retryable_codes",
                    "max_attempts",
                    "initial_delay_ms",
                    "backoff_multiplier",
                    "max_delay_ms",
                    "require_idempotency_key",
                    "policy_sha256",
                ],
                &[],
            )?;
            if string(member(p, "schema", "$")?, "$.schema")? != "ailig.retry-policy/0.1"
                || string(member(p, "operation", "$")?, "$.operation")? != "namespace.read"
            {
                return Err("$.schema: unsupported retry policy".into());
            }
            let codes = array(
                member(p, "retryable_codes", "$")?,
                "$.retryable_codes",
                true,
            )?;
            let mut unique = BTreeSet::new();
            for code in codes {
                let code = string(code, "$.retryable_codes[]")?;
                if !["authorization_unavailable", "store_unavailable"].contains(&code)
                    || !unique.insert(code)
                {
                    return Err("$.retryable_codes: unsafe or duplicate retry code".into());
                }
            }
            for (field, minimum, maximum) in [
                ("max_attempts", 1, 5),
                ("initial_delay_ms", 1, 10_000),
                ("backoff_multiplier", 1, 4),
                ("max_delay_ms", 1, 60_000),
            ] {
                let number = member(p, field, "$")?
                    .as_u64()
                    .ok_or_else(|| format!("$.{field}: expected integer"))?;
                if number < minimum || number > maximum {
                    return Err(format!("$.{field}: retry bound out of range"));
                }
            }
            if member(p, "max_delay_ms", "$")?.as_u64()
                < member(p, "initial_delay_ms", "$")?.as_u64()
            {
                return Err("$.max_delay_ms: maximum delay precedes initial delay".into());
            }
            if member(p, "require_idempotency_key", "$")?.as_bool() != Some(false) {
                return Err(
                    "$.require_idempotency_key: read policy must not require mutation key".into(),
                );
            }
            validate_hash(member(p, "policy_sha256", "$")?, "$.policy_sha256")?;
            let mut unsigned = p.clone();
            unsigned.remove("policy_sha256");
            if string(member(p, "policy_sha256", "$")?, "$.policy_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.policy_sha256: retry policy identity mismatch".into());
            }
            Ok(())
        }
        "retry-plan" => {
            reject_floats(value, "$")?;
            let p = object(value, "$")?;
            exact_keys(
                p,
                "$",
                &[
                    "schema",
                    "policy_sha256",
                    "outcome_sha256",
                    "decision",
                    "reason",
                    "delays_ms",
                    "plan_sha256",
                ],
                &[],
            )?;
            if string(member(p, "schema", "$")?, "$.schema")? != "ailig.retry-plan/0.1" {
                return Err("$.schema: unsupported retry plan".into());
            }
            validate_hash(member(p, "policy_sha256", "$")?, "$.policy_sha256")?;
            validate_hash(member(p, "outcome_sha256", "$")?, "$.outcome_sha256")?;
            let decision = string(member(p, "decision", "$")?, "$.decision")?;
            let reason = string(member(p, "reason", "$")?, "$.reason")?;
            let delays = array(member(p, "delays_ms", "$")?, "$.delays_ms", false)?;
            if delays.len() > 4
                || delays.iter().any(|delay| {
                    delay
                        .as_u64()
                        .is_none_or(|number| !(1..=60000).contains(&number))
                })
            {
                return Err("$.delays_ms: invalid retry delays".into());
            }
            match decision {
                "retry" if reason == "transient" && !delays.is_empty() => {}
                "stop" if ["success", "non_retryable"].contains(&reason) && delays.is_empty() => {}
                "retry" => return Err("$.decision: retry requires transient delays".into()),
                "stop" => return Err("$.decision: stop cannot contain delays".into()),
                _ => return Err("$.decision: unknown retry decision".into()),
            }
            validate_hash(member(p, "plan_sha256", "$")?, "$.plan_sha256")?;
            let mut unsigned = p.clone();
            unsigned.remove("plan_sha256");
            if string(member(p, "plan_sha256", "$")?, "$.plan_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.plan_sha256: retry plan identity mismatch".into());
            }
            Ok(())
        }
        "idempotency-key" => {
            reject_floats(value, "$")?;
            let k = object(value, "$")?;
            exact_keys(
                k,
                "$",
                &[
                    "schema",
                    "principal_sha256",
                    "operation",
                    "target",
                    "request_sha256",
                    "key_sha256",
                ],
                &[],
            )?;
            if string(member(k, "schema", "$")?, "$.schema")? != "ailig.idempotency-key/0.1" {
                return Err("$.schema: unsupported idempotency key".into());
            }
            validate_hash(member(k, "principal_sha256", "$")?, "$.principal_sha256")?;
            identifier(member(k, "operation", "$")?, "$.operation")?;
            identifier(member(k, "target", "$")?, "$.target")?;
            validate_hash(member(k, "request_sha256", "$")?, "$.request_sha256")?;
            validate_hash(member(k, "key_sha256", "$")?, "$.key_sha256")?;
            let mut unsigned = k.clone();
            unsigned.remove("key_sha256");
            if string(member(k, "key_sha256", "$")?, "$.key_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.key_sha256: idempotency key identity mismatch".into());
            }
            Ok(())
        }
        "idempotency-reservation" => {
            reject_floats(value, "$")?;
            let r = object(value, "$")?;
            exact_keys(
                r,
                "$",
                &[
                    "schema",
                    "key",
                    "reserved_at",
                    "state",
                    "reservation_sha256",
                ],
                &[],
            )?;
            if string(member(r, "schema", "$")?, "$.schema")? != "ailig.idempotency-reservation/0.1"
                || string(member(r, "state", "$")?, "$.state")? != "reserved"
            {
                return Err("$.schema: unsupported idempotency reservation".into());
            }
            validate("idempotency-key", member(r, "key", "$")?)?;
            if member(r, "reserved_at", "$")?.as_u64().is_none() {
                return Err("$.reserved_at: invalid reservation time".into());
            }
            validate_hash(
                member(r, "reservation_sha256", "$")?,
                "$.reservation_sha256",
            )?;
            let mut unsigned = r.clone();
            unsigned.remove("reservation_sha256");
            if string(
                member(r, "reservation_sha256", "$")?,
                "$.reservation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.reservation_sha256: reservation identity mismatch".into());
            }
            Ok(())
        }
        "idempotency-result" => {
            reject_floats(value, "$")?;
            let r = object(value, "$")?;
            exact_keys(
                r,
                "$",
                &[
                    "schema",
                    "reservation_sha256",
                    "completed_at",
                    "status",
                    "changed",
                    "result_sha256",
                ],
                &[],
            )?;
            if string(member(r, "schema", "$")?, "$.schema")? != "ailig.idempotency-result/0.1"
                || string(member(r, "status", "$")?, "$.status")? != "simulated"
                || member(r, "changed", "$")?.as_bool() != Some(false)
            {
                return Err("$.schema: unsupported or mutating idempotency result".into());
            }
            validate_hash(
                member(r, "reservation_sha256", "$")?,
                "$.reservation_sha256",
            )?;
            if member(r, "completed_at", "$")?.as_u64().is_none() {
                return Err("$.completed_at: invalid completion time".into());
            }
            validate_hash(member(r, "result_sha256", "$")?, "$.result_sha256")?;
            let mut unsigned = r.clone();
            unsigned.remove("result_sha256");
            if string(member(r, "result_sha256", "$")?, "$.result_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.result_sha256: idempotency result identity mismatch".into());
            }
            Ok(())
        }
        "mutation-plan" => {
            reject_floats(value, "$")?;
            let p = object(value, "$")?;
            exact_keys(
                p,
                "$",
                &[
                    "schema",
                    "reservation_sha256",
                    "idempotency_key",
                    "operation",
                    "target",
                    "precondition",
                    "request",
                    "dry_run",
                    "plan_sha256",
                ],
                &[],
            )?;
            if string(member(p, "schema", "$")?, "$.schema")? != "ailig.mutation-plan/0.1"
                || string(member(p, "operation", "$")?, "$.operation")? != "namespace.bind"
                || member(p, "dry_run", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or applying mutation plan".into());
            }
            validate_hash(
                member(p, "reservation_sha256", "$")?,
                "$.reservation_sha256",
            )?;
            let key = member(p, "idempotency_key", "$")?;
            validate("idempotency-key", key)?;
            let target = identifier(member(p, "target", "$")?, "$.target")?;
            if key["operation"] != "namespace.bind" || key["target"] != target {
                return Err("$.idempotency_key: key scope mismatch".into());
            }
            let pre = object(member(p, "precondition", "$")?, "$.precondition")?;
            exact_keys(pre, "$.precondition", &["current_generation"], &[])?;
            if !pre["current_generation"].is_null() {
                validate_hash(
                    &pre["current_generation"],
                    "$.precondition.current_generation",
                )?
            }
            let request = object(member(p, "request", "$")?, "$.request")?;
            exact_keys(request, "$.request", &["generation"], &[])?;
            validate_hash(
                member(request, "generation", "$.request")?,
                "$.request.generation",
            )?;
            if canonical_hash(member(p, "request", "$")?)? != key["request_sha256"] {
                return Err("$.request: request identity mismatch".into());
            }
            validate_hash(member(p, "plan_sha256", "$")?, "$.plan_sha256")?;
            let mut unsigned = p.clone();
            unsigned.remove("plan_sha256");
            if string(member(p, "plan_sha256", "$")?, "$.plan_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.plan_sha256: mutation plan identity mismatch".into());
            }
            Ok(())
        }
        "mutation-state" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "plan_sha256",
                    "state",
                    "previous_state",
                    "sequence",
                    "predecessor_sha256",
                    "authority_sha256",
                    "state_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.mutation-state/0.1" {
                return Err("$.schema: unsupported mutation state".into());
            }
            validate_hash(member(item, "plan_sha256", "$")?, "$.plan_sha256")?;
            let state = string(member(item, "state", "$")?, "$.state")?;
            let previous = member(item, "previous_state", "$")?;
            let sequence = member(item, "sequence", "$")?
                .as_u64()
                .ok_or("$.sequence: invalid sequence")?;
            let authority_required = match state {
                "planned" if previous.is_null() && sequence == 0 => false,
                "approved" if previous == "planned" && sequence >= 1 => true,
                "commit-ready" if previous == "approved" && sequence >= 1 => true,
                "simulated" if previous == "commit-ready" && sequence >= 1 => false,
                "rejected"
                    if matches!(
                        previous.as_str(),
                        Some("planned" | "approved" | "commit-ready")
                    ) && sequence >= 1 =>
                {
                    true
                }
                _ => return Err("$.previous_state: invalid mutation state transition shape".into()),
            };
            let predecessor = member(item, "predecessor_sha256", "$")?;
            if state == "planned" {
                if !predecessor.is_null() {
                    return Err("$.predecessor_sha256: initial state has predecessor".into());
                }
            } else {
                validate_hash(predecessor, "$.predecessor_sha256")?;
            }
            let authority = member(item, "authority_sha256", "$")?;
            if authority_required {
                validate_hash(authority, "$.authority_sha256")?;
            } else if !authority.is_null() {
                return Err("$.authority_sha256: unexpected transition authority".into());
            }
            validate_hash(member(item, "state_sha256", "$")?, "$.state_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("state_sha256");
            if string(member(item, "state_sha256", "$")?, "$.state_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.state_sha256: mutation state identity mismatch".into());
            }
            Ok(())
        }
        "mutation-precondition-evidence" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "plan_sha256",
                    "read_effect_sha256",
                    "expected_generation",
                    "observed_generation",
                    "observed_at",
                    "valid_until",
                    "matches",
                    "evidence_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-precondition-evidence/0.1"
            {
                return Err("$.schema: unsupported mutation precondition evidence".into());
            }
            validate_hash(member(item, "plan_sha256", "$")?, "$.plan_sha256")?;
            validate_hash(
                member(item, "read_effect_sha256", "$")?,
                "$.read_effect_sha256",
            )?;
            for key in ["expected_generation", "observed_generation"] {
                let value = member(item, key, "$")?;
                if !value.is_null() {
                    validate_hash(value, &format!("$.{key}"))?;
                }
            }
            let observed_at = member(item, "observed_at", "$")?
                .as_u64()
                .ok_or("$.observed_at: invalid observation time")?;
            let valid_until = member(item, "valid_until", "$")?
                .as_u64()
                .ok_or("$.valid_until: invalid evidence lifetime")?;
            if valid_until <= observed_at || valid_until > observed_at + 30 {
                return Err("$.valid_until: invalid evidence lifetime".into());
            }
            let matches = member(item, "matches", "$")?
                .as_bool()
                .ok_or("$.matches: must be boolean")?;
            if matches != (item["expected_generation"] == item["observed_generation"]) {
                return Err("$.matches: precondition comparison mismatch".into());
            }
            validate_hash(member(item, "evidence_sha256", "$")?, "$.evidence_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("evidence_sha256");
            if string(member(item, "evidence_sha256", "$")?, "$.evidence_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.evidence_sha256: precondition evidence identity mismatch".into());
            }
            Ok(())
        }
        "mutation-commit-intent" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "plan_sha256",
                    "state_sha256",
                    "evidence_sha256",
                    "target",
                    "expected_generation",
                    "new_generation",
                    "issued_at",
                    "expires_at",
                    "apply",
                    "intent_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-commit-intent/0.1"
                || member(item, "apply", "$")?.as_bool() != Some(false)
            {
                return Err("$.schema: unsupported or applying commit intent".into());
            }
            for key in [
                "plan_sha256",
                "state_sha256",
                "evidence_sha256",
                "new_generation",
            ] {
                validate_hash(member(item, key, "$")?, &format!("$.{key}"))?;
            }
            identifier(member(item, "target", "$")?, "$.target")?;
            if !item["expected_generation"].is_null() {
                validate_hash(&item["expected_generation"], "$.expected_generation")?
            }
            let issued = member(item, "issued_at", "$")?
                .as_u64()
                .ok_or("$.issued_at: invalid time")?;
            let expires = member(item, "expires_at", "$")?
                .as_u64()
                .ok_or("$.expires_at: invalid commit intent lifetime")?;
            if expires <= issued || expires > issued + 10 {
                return Err("$.expires_at: invalid commit intent lifetime".into());
            }
            validate_hash(member(item, "intent_sha256", "$")?, "$.intent_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("intent_sha256");
            if string(member(item, "intent_sha256", "$")?, "$.intent_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.intent_sha256: commit intent identity mismatch".into());
            }
            Ok(())
        }
        "mutation-commit-outcome" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "intent_sha256",
                    "status",
                    "reason",
                    "observed_generation",
                    "completed_at",
                    "changed",
                    "outcome_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-commit-outcome/0.1"
                || member(item, "changed", "$")?.as_bool() != Some(false)
            {
                return Err("$.schema: unsupported or mutating commit outcome".into());
            }
            validate_hash(member(item, "intent_sha256", "$")?, "$.intent_sha256")?;
            let status = string(member(item, "status", "$")?, "$.status")?;
            let reason = member(item, "reason", "$")?;
            let valid = (status == "simulated" && reason.is_null())
                || (status == "aborted"
                    && matches!(reason.as_str(), Some("expired" | "precondition_changed")));
            if !valid {
                return Err("$.status: invalid commit outcome".into());
            }
            if !item["observed_generation"].is_null() {
                validate_hash(&item["observed_generation"], "$.observed_generation")?
            }
            member(item, "completed_at", "$")?
                .as_u64()
                .ok_or("$.completed_at: invalid completion time")?;
            validate_hash(member(item, "outcome_sha256", "$")?, "$.outcome_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("outcome_sha256");
            if string(member(item, "outcome_sha256", "$")?, "$.outcome_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.outcome_sha256: commit outcome identity mismatch".into());
            }
            Ok(())
        }
        "mutation-pending-action" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "intent_sha256",
                    "intent_status",
                    "requested_action",
                    "allowed",
                    "reason",
                    "observed_at",
                    "apply",
                    "action_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-pending-action/0.1"
                || member(item, "apply", "$")?.as_bool() != Some(false)
            {
                return Err("$.schema: unsupported or applying pending action".into());
            }
            validate_hash(member(item, "intent_sha256", "$")?, "$.intent_sha256")?;
            let status = string(member(item, "intent_status", "$")?, "$.intent_status")?;
            let action = string(member(item, "requested_action", "$")?, "$.requested_action")?;
            let allowed = member(item, "allowed", "$")?
                .as_bool()
                .ok_or("$.allowed: must be boolean")?;
            if !matches!(status, "pending" | "expired")
                || !matches!(action, "inspect" | "abort-simulated")
            {
                return Err("$.requested_action: invalid pending action".into());
            }
            let expected = action == "inspect" || status == "expired";
            let reason = member(item, "reason", "$")?;
            if allowed != expected
                || reason.as_str()
                    != (if expected {
                        None
                    } else {
                        Some("intent_not_expired")
                    })
            {
                return Err("$.allowed: pending action policy mismatch".into());
            }
            member(item, "observed_at", "$")?
                .as_u64()
                .ok_or("$.observed_at: invalid observation time")?;
            validate_hash(member(item, "action_sha256", "$")?, "$.action_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("action_sha256");
            if string(member(item, "action_sha256", "$")?, "$.action_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.action_sha256: pending action identity mismatch".into());
            }
            Ok(())
        }
        "mutation-pending-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "observed_at",
                    "filter",
                    "entries",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-pending-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating pending inventory".into());
            }
            let observed = member(item, "observed_at", "$")?
                .as_u64()
                .ok_or("$.observed_at: invalid observation time")?;
            let status_filter = string(member(item, "filter", "$")?, "$.filter")?;
            if !matches!(status_filter, "all" | "pending" | "expired") {
                return Err("$.filter: invalid pending inventory filter".into());
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            let mut ids = vec![];
            for (index, raw) in entries.iter().enumerate() {
                let path = format!("$.entries[{index}]");
                let entry = object(raw, &path)?;
                exact_keys(
                    entry,
                    &path,
                    &["intent_sha256", "status", "expires_at", "action_sha256"],
                    &[],
                )?;
                validate_hash(
                    member(entry, "intent_sha256", &path)?,
                    &format!("{path}.intent_sha256"),
                )?;
                ids.push(
                    string(
                        member(entry, "intent_sha256", &path)?,
                        &format!("{path}.intent_sha256"),
                    )?
                    .to_owned(),
                );
                let expires = member(entry, "expires_at", &path)?
                    .as_u64()
                    .ok_or_else(|| format!("{path}.expires_at: invalid time"))?;
                let expected = if observed > expires {
                    "expired"
                } else {
                    "pending"
                };
                if string(member(entry, "status", &path)?, &format!("{path}.status"))? != expected {
                    return Err(format!("{path}.status: pending status mismatch"));
                }
                if status_filter != "all" && expected != status_filter {
                    return Err(format!("{path}.status: entry does not match filter"));
                }
                if !entry["action_sha256"].is_null() {
                    validate_hash(&entry["action_sha256"], &format!("{path}.action_sha256"))?;
                }
            }
            let mut sorted = ids.clone();
            sorted.sort();
            sorted.dedup();
            if ids != sorted {
                return Err("$.entries: entries must be unique and sorted".into());
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.inventory_sha256: pending inventory identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-session-evaluation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "session_receipt",
                    "evaluation",
                    "read_only",
                    "binding_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-session-evaluation/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating session-bound trust evaluation".into(),
                );
            }
            let receipt = member(item, "session_receipt", "$")?;
            let evaluation = member(item, "evaluation", "$")?;
            validate("mutation-recovery-audit-trust-session-receipt", receipt)?;
            validate("mutation-recovery-audit-trust-evaluation", evaluation)?;
            if receipt["policy_sha256"] != evaluation["policy"]["policy_sha256"] {
                return Err("$.evaluation.policy: session trust policy binding mismatch".into());
            }
            validate_hash(member(item, "binding_sha256", "$")?, "$.binding_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("binding_sha256");
            if string(member(item, "binding_sha256", "$")?, "$.binding_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.binding_sha256: session-bound trust evaluation identity mismatch".into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "requested_request_sha256",
                    "found",
                    "entry",
                    "read_only",
                    "selection_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating verification audit selection".into(),
                );
            }
            validate_hash(
                member(item, "requested_request_sha256", "$")?,
                "$.requested_request_sha256",
            )?;
            let found = member(item, "found", "$")?
                .as_bool()
                .ok_or("$.found: verification audit selection found must be boolean")?;
            let entry_value = member(item, "entry", "$")?;
            if found {
                let entry = object(entry_value, "$.entry")?;
                exact_keys(entry, "$.entry", &["request", "result", "status"], &[])?;
                let request = member(entry, "request", "$.entry")?;
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request",
                    request,
                )?;
                if request["request_sha256"] != item["requested_request_sha256"] {
                    return Err(
                        "$.entry.request: verification audit selection request mismatch".into(),
                    );
                }
                let result = member(entry, "result", "$.entry")?;
                match string(member(entry, "status", "$.entry")?, "$.entry.status")? {
                    "pending" => {
                        if !result.is_null() {
                            return Err("$.entry: pending verification audit selection must not have a result".into());
                        }
                    }
                    "complete" => {
                        validate(
                            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result",
                            result,
                        )?;
                        if result["request_sha256"] != item["requested_request_sha256"]
                            || result["verification_sha256"]
                                != request["selection"]["requested_verification_sha256"]
                        {
                            return Err("$.entry.result: verification audit selection result binding mismatch".into());
                        }
                    }
                    _ => {
                        return Err(
                            "$.entry.status: invalid verification audit selection status".into(),
                        );
                    }
                }
            } else if !entry_value.is_null() {
                return Err("$.entry: absent verification audit selection must be null".into());
            }
            validate_hash(member(item, "selection_sha256", "$")?, "$.selection_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("selection_sha256");
            if string(member(item, "selection_sha256", "$")?, "$.selection_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.selection_sha256: verification audit selection identity mismatch".into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "entries",
                    "pending_count",
                    "complete_count",
                    "count",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating verification audit inventory".into(),
                );
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            let mut ids = vec![];
            let mut pending = 0u64;
            let mut complete = 0u64;
            for entry_value in entries {
                let entry = object(entry_value, "$.entries[]")?;
                exact_keys(entry, "$.entries[]", &["request", "result", "status"], &[])?;
                let request = member(entry, "request", "$.entries[]")?;
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request",
                    request,
                )?;
                let status = string(
                    member(entry, "status", "$.entries[]")?,
                    "$.entries[].status",
                )?;
                let result = member(entry, "result", "$.entries[]")?;
                match status {
                    "pending" => {
                        if !result.is_null() {
                            return Err(
                                "$.entries: pending verification audit must not have a result"
                                    .into(),
                            );
                        }
                        pending += 1
                    }
                    "complete" => {
                        validate(
                            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result",
                            result,
                        )?;
                        if result["request_sha256"] != request["request_sha256"]
                            || result["verification_sha256"]
                                != request["selection"]["requested_verification_sha256"]
                        {
                            return Err(
                                "$.entries: verification audit result binding mismatch".into()
                            );
                        }
                        complete += 1
                    }
                    _ => return Err("$.entries.status: invalid verification audit status".into()),
                }
                ids.push(request["request_sha256"].as_str().unwrap())
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err(
                    "$.entries: verification audit requests must be unique and sorted".into(),
                );
            }
            if member(item, "pending_count", "$")?.as_u64() != Some(pending)
                || member(item, "complete_count", "$")?.as_u64() != Some(complete)
                || member(item, "count", "$")?.as_u64() != Some(entries.len() as u64)
            {
                return Err("$.count: verification audit inventory count mismatch".into());
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.inventory_sha256: verification audit inventory identity mismatch".into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "request_sha256",
                    "verification_sha256",
                    "status",
                    "authorize",
                    "apply",
                    "read_only",
                    "result_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result/0.1"
                || string(member(item, "status", "$")?, "$.status")? != "confirmed"
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or authorizing checkpoint chain verification audit result".into());
            }
            validate_hash(member(item, "request_sha256", "$")?, "$.request_sha256")?;
            validate_hash(
                member(item, "verification_sha256", "$")?,
                "$.verification_sha256",
            )?;
            validate_hash(member(item, "result_sha256", "$")?, "$.result_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("result_sha256");
            if string(member(item, "result_sha256", "$")?, "$.result_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.result_sha256: checkpoint chain verification audit result identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "selection",
                    "purpose",
                    "authorize",
                    "apply",
                    "read_only",
                    "request_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request/0.1"
                || string(member(item, "purpose", "$")?, "$.purpose")? != "integrity-review"
                || member(item, "authorize", "$")?.as_bool() != Some(false)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or authorizing checkpoint chain verification audit request".into());
            }
            validate(
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection",
                member(item, "selection", "$")?,
            )?;
            if item["selection"]["found"] != true {
                return Err("$.selection: checkpoint chain verification audit request requires an exact match".into());
            }
            validate_hash(member(item, "request_sha256", "$")?, "$.request_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("request_sha256");
            if string(member(item, "request_sha256", "$")?, "$.request_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.request_sha256: checkpoint chain verification audit request identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection" =>
        {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "requested_verification_sha256",
                    "found",
                    "verification",
                    "read_only",
                    "selection_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating checkpoint chain verification selection"
                        .into(),
                );
            }
            validate_hash(
                member(item, "requested_verification_sha256", "$")?,
                "$.requested_verification_sha256",
            )?;
            let found = member(item, "found", "$")?
                .as_bool()
                .ok_or("$.found: checkpoint chain verification selection found must be boolean")?;
            let verification = member(item, "verification", "$")?;
            if found {
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification",
                    verification,
                )?;
                if verification["verification_sha256"] != item["requested_verification_sha256"] {
                    return Err("$.verification: selected checkpoint chain verification does not match request".into());
                }
            } else if !verification.is_null() {
                return Err(
                    "$.verification: absent checkpoint chain verification selection must be null"
                        .into(),
                );
            }
            validate_hash(member(item, "selection_sha256", "$")?, "$.selection_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("selection_sha256");
            if string(member(item, "selection_sha256", "$")?, "$.selection_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.selection_sha256: checkpoint chain verification selection identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory" =>
        {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "supplied_chain_sha256",
                    "requested_receipt_sha256",
                    "entries",
                    "count",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating checkpoint chain verification inventory"
                        .into(),
                );
            }
            let chain = member(item, "supplied_chain_sha256", "$")?;
            let receipt = member(item, "requested_receipt_sha256", "$")?;
            if !chain.is_null() {
                validate_hash(chain, "$.supplied_chain_sha256")?
            }
            if !receipt.is_null() {
                validate_hash(receipt, "$.requested_receipt_sha256")?
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            let mut ids = vec![];
            for entry in entries {
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification",
                    entry,
                )?;
                if !chain.is_null() && entry["supplied_chain_sha256"] != *chain {
                    return Err(
                        "$.entries: checkpoint chain verification chain filter mismatch".into(),
                    );
                }
                if !receipt.is_null() && entry["selection"]["requested_receipt_sha256"] != *receipt
                {
                    return Err(
                        "$.entries: checkpoint chain verification receipt filter mismatch".into(),
                    );
                }
                ids.push(entry["verification_sha256"].as_str().unwrap())
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err(
                    "$.entries: checkpoint chain verifications must be unique and sorted".into(),
                );
            }
            if member(item, "count", "$")?.as_u64() != Some(entries.len() as u64) {
                return Err(
                    "$.count: checkpoint chain verification inventory count mismatch".into(),
                );
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.inventory_sha256: checkpoint chain verification inventory identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "selection",
                    "supplied_chain_sha256",
                    "receipt_matches",
                    "verified",
                    "read_only",
                    "verification_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification/0.1"
                || member(item, "receipt_matches", "$")?.as_bool() != Some(true)
                || member(item, "verified", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or unverified checkpoint chain selection verification"
                        .into(),
                );
            }
            let selection = member(item, "selection", "$")?;
            validate(
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection",
                selection,
            )?;
            let supplied = member(item, "supplied_chain_sha256", "$")?;
            validate_hash(supplied, "$.supplied_chain_sha256")?;
            if selection["found"] != true {
                return Err(
                    "$.selection: checkpoint chain selection verification requires a found receipt"
                        .into(),
                );
            }
            if selection["receipt"]["chain_sha256"] != *supplied {
                return Err("$.selection.receipt: selected checkpoint chain receipt does not match supplied chain".into());
            }
            validate_hash(
                member(item, "verification_sha256", "$")?,
                "$.verification_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("verification_sha256");
            if string(
                member(item, "verification_sha256", "$")?,
                "$.verification_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.verification_sha256: checkpoint chain selection verification identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "requested_receipt_sha256",
                    "found",
                    "receipt",
                    "read_only",
                    "selection_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating checkpoint chain receipt selection".into(),
                );
            }
            let requested = string(
                member(item, "requested_receipt_sha256", "$")?,
                "$.requested_receipt_sha256",
            )?;
            validate_hash(
                member(item, "requested_receipt_sha256", "$")?,
                "$.requested_receipt_sha256",
            )?;
            let found = member(item, "found", "$")?
                .as_bool()
                .ok_or("$.found: checkpoint chain receipt selection found must be boolean")?;
            let receipt = member(item, "receipt", "$")?;
            if found {
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt",
                    receipt,
                )?;
                if receipt["receipt_sha256"] != requested {
                    return Err(
                        "$.receipt: checkpoint chain receipt selection identity mismatch".into(),
                    );
                }
            } else if !receipt.is_null() {
                return Err(
                    "$.receipt: absent checkpoint chain receipt selection must contain null".into(),
                );
            }
            validate_hash(member(item, "selection_sha256", "$")?, "$.selection_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("selection_sha256");
            if string(member(item, "selection_sha256", "$")?, "$.selection_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.selection_sha256: checkpoint chain receipt selection identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "genesis_checkpoint_sha256",
                    "target_checkpoint_sha256",
                    "entries",
                    "count",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating checkpoint chain receipt inventory".into(),
                );
            }
            let genesis = member(item, "genesis_checkpoint_sha256", "$")?;
            let target = member(item, "target_checkpoint_sha256", "$")?;
            if !genesis.is_null() {
                validate_hash(genesis, "$.genesis_checkpoint_sha256")?
            }
            if !target.is_null() {
                validate_hash(target, "$.target_checkpoint_sha256")?
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            let mut ids = vec![];
            for entry in entries {
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt",
                    entry,
                )?;
                if !genesis.is_null() && entry["genesis_checkpoint_sha256"] != *genesis {
                    return Err(
                        "$.entries: checkpoint chain receipt genesis filter mismatch".into(),
                    );
                }
                if !target.is_null() && entry["target_checkpoint_sha256"] != *target {
                    return Err("$.entries: checkpoint chain receipt target filter mismatch".into());
                }
                ids.push(entry["receipt_sha256"].as_str().unwrap())
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err(
                    "$.entries: checkpoint chain receipts must be unique and sorted".into(),
                );
            }
            if member(item, "count", "$")?.as_u64() != Some(entries.len() as u64) {
                return Err("$.count: checkpoint chain receipt inventory count mismatch".into());
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.inventory_sha256: checkpoint chain receipt inventory identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "chain_sha256",
                    "genesis_checkpoint_sha256",
                    "target_checkpoint_sha256",
                    "terminal_checkpoint_sha256",
                    "checkpoint_path_sha256",
                    "length",
                    "verified",
                    "read_only",
                    "receipt_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt/0.1"
                || member(item, "verified", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or unverified checkpoint chain receipt".into());
            }
            for key in [
                "chain_sha256",
                "genesis_checkpoint_sha256",
                "target_checkpoint_sha256",
                "terminal_checkpoint_sha256",
                "checkpoint_path_sha256",
            ] {
                validate_hash(member(item, key, "$")?, &format!("$.{key}"))?
            }
            if item["terminal_checkpoint_sha256"] != item["target_checkpoint_sha256"] {
                return Err(
                    "$.terminal_checkpoint_sha256: checkpoint chain receipt terminal mismatch"
                        .into(),
                );
            }
            if member(item, "length", "$")?.as_u64().is_none() {
                return Err("$.length: invalid checkpoint chain receipt length".into());
            }
            validate_hash(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("receipt_sha256");
            if string(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.receipt_sha256: checkpoint chain receipt identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "genesis_checkpoint_sha256",
                    "target_checkpoint_sha256",
                    "transitions",
                    "checkpoint_path",
                    "length",
                    "reachable",
                    "read_only",
                    "chain_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain/0.1"
                || member(item, "reachable", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or unresolved checkpoint chain".into());
            }
            let genesis = string(
                member(item, "genesis_checkpoint_sha256", "$")?,
                "$.genesis_checkpoint_sha256",
            )?;
            validate_hash(
                member(item, "genesis_checkpoint_sha256", "$")?,
                "$.genesis_checkpoint_sha256",
            )?;
            let target = string(
                member(item, "target_checkpoint_sha256", "$")?,
                "$.target_checkpoint_sha256",
            )?;
            validate_hash(
                member(item, "target_checkpoint_sha256", "$")?,
                "$.target_checkpoint_sha256",
            )?;
            let transitions = array(member(item, "transitions", "$")?, "$.transitions", false)?;
            for transition in transitions {
                validate(
                    "mutation-recovery-audit-trust-evaluation-checkpoint-transition",
                    transition,
                )?
            }
            let path_values = array(
                member(item, "checkpoint_path", "$")?,
                "$.checkpoint_path",
                false,
            )?;
            let mut path = vec![];
            for (index, value) in path_values.iter().enumerate() {
                validate_hash(value, &format!("$.checkpoint_path[{index}]"))?;
                path.push(value.as_str().unwrap())
            }
            let unique = path.iter().copied().collect::<BTreeSet<_>>();
            if path.first().copied() != Some(genesis)
                || path.last().copied() != Some(target)
                || unique.len() != path.len()
            {
                return Err("$.checkpoint_path: checkpoint chain path is invalid".into());
            }
            if member(item, "length", "$")?.as_u64() != Some(transitions.len() as u64)
                || path.len() != transitions.len() + 1
            {
                return Err("$.length: checkpoint chain length mismatch".into());
            }
            for (index, transition) in transitions.iter().enumerate() {
                if transition["previous_checkpoint"]["checkpoint_sha256"] != path[index]
                    || transition["current_checkpoint"]["checkpoint_sha256"] != path[index + 1]
                {
                    return Err(format!(
                        "$.transitions[{index}]: checkpoint chain has a gap"
                    ));
                }
            }
            validate_hash(member(item, "chain_sha256", "$")?, "$.chain_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("chain_sha256");
            if string(member(item, "chain_sha256", "$")?, "$.chain_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.chain_sha256: checkpoint chain identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint-transition" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "previous_checkpoint",
                    "current_checkpoint",
                    "added_binding_sha256",
                    "append_only",
                    "changed",
                    "read_only",
                    "transition_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint-transition/0.1"
                || member(item, "append_only", "$")?.as_bool() != Some(true)
                || member(item, "changed", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or non-append-only checkpoint transition".into(),
                );
            }
            let previous = member(item, "previous_checkpoint", "$")?;
            let current = member(item, "current_checkpoint", "$")?;
            validate(
                "mutation-recovery-audit-trust-evaluation-checkpoint",
                previous,
            )?;
            validate(
                "mutation-recovery-audit-trust-evaluation-checkpoint",
                current,
            )?;
            let previous_ids = previous["inventory"]["entries"]
                .as_array()
                .unwrap()
                .iter()
                .map(|entry| entry["binding_sha256"].as_str().unwrap())
                .collect::<BTreeSet<_>>();
            let current_ids = current["inventory"]["entries"]
                .as_array()
                .unwrap()
                .iter()
                .map(|entry| entry["binding_sha256"].as_str().unwrap())
                .collect::<BTreeSet<_>>();
            if !previous_ids.is_subset(&current_ids) || previous_ids == current_ids {
                return Err(
                    "$.current_checkpoint: checkpoint transition must be strict append-only growth"
                        .into(),
                );
            }
            let added = array(
                member(item, "added_binding_sha256", "$")?,
                "$.added_binding_sha256",
                false,
            )?
            .iter()
            .enumerate()
            .map(|(index, value)| {
                validate_hash(value, &format!("$.added_binding_sha256[{index}]"))?;
                Ok(value.as_str().unwrap())
            })
            .collect::<Result<Vec<_>>>()?;
            let expected = current_ids
                .difference(&previous_ids)
                .copied()
                .collect::<Vec<_>>();
            if added != expected {
                return Err(
                    "$.added_binding_sha256: checkpoint transition additions mismatch".into(),
                );
            }
            validate_hash(
                member(item, "transition_sha256", "$")?,
                "$.transition_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("transition_sha256");
            if string(
                member(item, "transition_sha256", "$")?,
                "$.transition_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.transition_sha256: checkpoint transition identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-checkpoint" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "inventory",
                    "verified",
                    "read_only",
                    "checkpoint_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-checkpoint/0.1"
                || member(item, "verified", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating audit trust evaluation checkpoint".into(),
                );
            }
            let inventory = member(item, "inventory", "$")?;
            validate(
                "mutation-recovery-audit-trust-evaluation-inventory",
                inventory,
            )?;
            if !inventory["policy_sha256"].is_null() || !inventory["status"].is_null() {
                return Err(
                    "$.inventory: checkpoint requires an unfiltered evaluation inventory".into(),
                );
            }
            validate_hash(
                member(item, "checkpoint_sha256", "$")?,
                "$.checkpoint_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("checkpoint_sha256");
            if string(
                member(item, "checkpoint_sha256", "$")?,
                "$.checkpoint_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.checkpoint_sha256: audit trust evaluation checkpoint identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "policy_sha256",
                    "status",
                    "entries",
                    "count",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating audit trust evaluation inventory".into(),
                );
            }
            let policy = member(item, "policy_sha256", "$")?;
            if !policy.is_null() {
                validate_hash(policy, "$.policy_sha256")?
            }
            let status = member(item, "status", "$")?;
            if !status.is_null() && !matches!(status.as_str(), Some("trusted" | "untrusted")) {
                return Err("$.status: invalid audit trust evaluation status filter".into());
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            let mut ids = vec![];
            for entry in entries {
                validate("mutation-recovery-audit-trust-session-evaluation", entry)?;
                if !policy.is_null() && entry["session_receipt"]["policy_sha256"] != *policy {
                    return Err("$.entries: audit trust evaluation policy filter mismatch".into());
                }
                if !status.is_null() && entry["evaluation"]["status"] != *status {
                    return Err("$.entries: audit trust evaluation status filter mismatch".into());
                }
                ids.push(entry["binding_sha256"].as_str().unwrap())
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err("$.entries: audit trust evaluations must be unique and sorted".into());
            }
            if member(item, "count", "$")?.as_u64() != Some(entries.len() as u64) {
                return Err("$.count: audit trust evaluation inventory count mismatch".into());
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.inventory_sha256: audit trust evaluation inventory identity mismatch".into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-session-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "policy_sha256",
                    "entries",
                    "count",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-session-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating audit trust session inventory".into(),
                );
            }
            let policy = member(item, "policy_sha256", "$")?;
            if !policy.is_null() {
                validate_hash(policy, "$.policy_sha256")?
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            let mut ids = vec![];
            for entry in entries {
                validate("mutation-recovery-audit-trust-session-receipt", entry)?;
                if !policy.is_null() && entry["policy_sha256"] != *policy {
                    return Err("$.entries: audit trust session inventory filter mismatch".into());
                }
                ids.push(entry["receipt_sha256"].as_str().unwrap())
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err(
                    "$.entries: audit trust session receipts must be unique and sorted".into(),
                );
            }
            if member(item, "count", "$")?.as_u64() != Some(entries.len() as u64) {
                return Err("$.count: audit trust session inventory count mismatch".into());
            }
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.inventory_sha256: audit trust session inventory identity mismatch".into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-session-receipt" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "policy_sha256",
                    "max_policy_bytes",
                    "regular_file",
                    "symlink_allowed",
                    "immutable_snapshot",
                    "read_only",
                    "receipt_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-session-receipt/0.1"
                || member(item, "max_policy_bytes", "$")?.as_u64() != Some(65536)
                || member(item, "regular_file", "$")?.as_bool() != Some(true)
                || member(item, "symlink_allowed", "$")?.as_bool() != Some(false)
                || member(item, "immutable_snapshot", "$")?.as_bool() != Some(true)
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: invalid audit trust session guarantees".into());
            }
            validate_hash(member(item, "policy_sha256", "$")?, "$.policy_sha256")?;
            validate_hash(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("receipt_sha256");
            if string(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.receipt_sha256: audit trust session receipt identity mismatch".into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-evaluation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "policy",
                    "attestation",
                    "status",
                    "reason",
                    "read_only",
                    "evaluation_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-evaluation/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating audit trust evaluation".into());
            }
            let policy = member(item, "policy", "$")?;
            let attestation = member(item, "attestation", "$")?;
            validate("mutation-recovery-audit-trust-policy", policy)?;
            validate("mutation-recovery-simulation-attestation", attestation)?;
            let trusted = policy["trusted_public_keys"]
                .as_array()
                .unwrap()
                .contains(&attestation["public_key"]);
            if member(item, "status", "$")? != if trusted { "trusted" } else { "untrusted" }
                || member(item, "reason", "$")?
                    != if trusted {
                        "key_allowlisted"
                    } else {
                        "key_not_allowlisted"
                    }
            {
                return Err("$.status: audit trust evaluation mismatch".into());
            }
            validate_hash(
                member(item, "evaluation_sha256", "$")?,
                "$.evaluation_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("evaluation_sha256");
            if string(
                member(item, "evaluation_sha256", "$")?,
                "$.evaluation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.evaluation_sha256: audit trust evaluation identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-audit-trust-policy" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "policy",
                    "trusted_public_keys",
                    "read_only",
                    "policy_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-audit-trust-policy/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating audit trust policy".into());
            }
            identifier(member(item, "policy", "$")?, "$.policy")?;
            let keys = array(
                member(item, "trusted_public_keys", "$")?,
                "$.trusted_public_keys",
                false,
            )?;
            let mut identities = vec![];
            for key in keys {
                validate_hash(key, "$.trusted_public_keys[]")?;
                identities.push(key.as_str().unwrap())
            }
            let mut ordered = identities.clone();
            ordered.sort();
            ordered.dedup();
            if identities != ordered {
                return Err(
                    "$.trusted_public_keys: trusted public keys must be unique and sorted".into(),
                );
            }
            validate_hash(member(item, "policy_sha256", "$")?, "$.policy_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("policy_sha256");
            if string(member(item, "policy_sha256", "$")?, "$.policy_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.policy_sha256: audit trust policy identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-simulation-attestation" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "audit",
                    "algorithm",
                    "public_key",
                    "signature",
                    "read_only",
                    "attestation_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-simulation-attestation/0.1"
                || string(member(item, "algorithm", "$")?, "$.algorithm")? != "ed25519"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err(
                    "$.schema: unsupported or mutating recovery simulation attestation".into(),
                );
            }
            validate(
                "mutation-recovery-simulation-audit",
                member(item, "audit", "$")?,
            )?;
            let public = string(member(item, "public_key", "$")?, "$.public_key")?;
            validate_hash(member(item, "public_key", "$")?, "$.public_key")?;
            let key = decode_hex::<32>(public, "$.public_key")?;
            let signature = decode_hex::<64>(
                string(member(item, "signature", "$")?, "$.signature")?,
                "$.signature",
            )?;
            let mut signed = item.clone();
            signed.remove("signature");
            signed.remove("attestation_sha256");
            let message =
                serde_json::to_vec(&Value::Object(signed)).map_err(|error| error.to_string())?;
            VerifyingKey::from_bytes(&key)
                .and_then(|key| key.verify_strict(&message, &Signature::from_bytes(&signature)))
                .map_err(|_| "$.signature: Ed25519 attestation verification failed".to_owned())?;
            validate_hash(
                member(item, "attestation_sha256", "$")?,
                "$.attestation_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("attestation_sha256");
            if string(
                member(item, "attestation_sha256", "$")?,
                "$.attestation_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.attestation_sha256: recovery simulation attestation identity mismatch"
                        .into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-simulation-audit" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "plan_sha256",
                    "status",
                    "reason",
                    "receipts",
                    "read_only",
                    "audit_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-simulation-audit/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating recovery simulation audit".into());
            }
            validate_hash(member(item, "plan_sha256", "$")?, "$.plan_sha256")?;
            let receipts = array(member(item, "receipts", "$")?, "$.receipts", false)?;
            let mut ids = vec![];
            let mut created = 0;
            for receipt in receipts {
                validate("mutation-recovery-simulation-receipt", receipt)?;
                if receipt["plan"]["plan_sha256"] != item["plan_sha256"] {
                    return Err("$.receipts: foreign recovery simulation receipt".into());
                }
                ids.push(receipt["receipt_sha256"].as_str().unwrap());
                if receipt["created"] == true {
                    created += 1
                }
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err(
                    "$.receipts: recovery simulation receipts must be unique and sorted".into(),
                );
            }
            let replayed = receipts.len() - created;
            if created > 1 || replayed > 1 {
                return Err("$.receipts: ambiguous recovery simulation receipt history".into());
            }
            let (status, reason) = if created == 1 {
                (
                    "verified",
                    if replayed == 1 {
                        "creation_and_replay"
                    } else {
                        "creation_only"
                    },
                )
            } else {
                (
                    "blocked",
                    if replayed == 1 {
                        "missing_creation"
                    } else {
                        "no_receipts"
                    },
                )
            };
            if member(item, "status", "$")? != status || member(item, "reason", "$")? != reason {
                return Err("$.status: recovery simulation audit result mismatch".into());
            }
            validate_hash(member(item, "audit_sha256", "$")?, "$.audit_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("audit_sha256");
            if string(member(item, "audit_sha256", "$")?, "$.audit_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.audit_sha256: recovery simulation audit identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-simulation-receipt" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "plan",
                    "created",
                    "persisted",
                    "apply",
                    "changed",
                    "receipt_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-simulation-receipt/0.1"
                || member(item, "created", "$")?.as_bool().is_none()
                || member(item, "persisted", "$")?.as_bool() != Some(true)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "changed", "$")?.as_bool() != Some(false)
            {
                return Err("$.schema: invalid recovery simulation persistence receipt".into());
            }
            validate(
                "mutation-recovery-simulation-plan",
                member(item, "plan", "$")?,
            )?;
            validate_hash(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("receipt_sha256");
            if string(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err(
                    "$.receipt_sha256: recovery simulation receipt identity mismatch".into(),
                );
            }
            Ok(())
        }
        "mutation-recovery-simulation-plan" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "decision",
                    "status",
                    "reason",
                    "targets",
                    "invalid_entries",
                    "apply",
                    "changed",
                    "plan_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-simulation-plan/0.1"
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "changed", "$")?.as_bool() != Some(false)
            {
                return Err("$.schema: unsupported or mutating recovery simulation plan".into());
            }
            let decision = member(item, "decision", "$")?;
            validate("mutation-recovery-decision", decision)?;
            let targets = array(member(item, "targets", "$")?, "$.targets", false)?;
            let mut ids = vec![];
            for target in targets {
                let target = object(target, "$.targets[]")?;
                exact_keys(
                    target,
                    "$.targets[]",
                    &[
                        "plan_sha256",
                        "report_sha256",
                        "observed_status",
                        "recommendation",
                    ],
                    &[],
                )?;
                validate_hash(
                    member(target, "plan_sha256", "$.targets[]")?,
                    "$.targets[].plan_sha256",
                )?;
                validate_hash(
                    member(target, "report_sha256", "$.targets[]")?,
                    "$.targets[].report_sha256",
                )?;
                let observed = string(
                    member(target, "observed_status", "$.targets[]")?,
                    "$.targets[].observed_status",
                )?;
                let recommendation = string(
                    member(target, "recommendation", "$.targets[]")?,
                    "$.targets[].recommendation",
                )?;
                if !["incomplete", "corrupt"].contains(&observed)
                    || recommendation
                        != if observed == "incomplete" {
                            "inspect_missing_artifacts"
                        } else {
                            "quarantine_candidate"
                        }
                {
                    return Err("$.targets: invalid recovery target".into());
                }
                ids.push(
                    member(target, "plan_sha256", "$.targets[]")?
                        .as_str()
                        .unwrap(),
                );
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err("$.targets: recovery targets must be unique and sorted".into());
            }
            let invalid = member(item, "invalid_entries", "$")?
                .as_u64()
                .ok_or("$.invalid_entries: invalid recovery storage count")?;
            if decision["status"] == "ready" {
                let expected=decision["inventory"]["entries"].as_array().unwrap().iter().filter(|entry|entry["status"]!="complete").map(|entry|json!({"plan_sha256":entry["plan_sha256"],"report_sha256":entry["report_sha256"],"observed_status":entry["status"],"recommendation":if entry["status"]=="incomplete"{"inspect_missing_artifacts"}else{"quarantine_candidate"}})).collect::<Vec<_>>();
                if member(item, "status", "$")? != "planned"
                    || member(item, "reason", "$")? != "stable_inventory"
                    || targets != &expected
                    || invalid != decision["inventory"]["invalid_entries"].as_u64().unwrap()
                {
                    return Err(
                        "$.status: recovery simulation plan does not match ready decision".into(),
                    );
                }
            } else if member(item, "status", "$")? != "blocked"
                || member(item, "reason", "$")? != &decision["reason"]
                || !targets.is_empty()
                || invalid != 0
            {
                return Err("$.status: blocked recovery simulation plan mismatch".into());
            }
            validate_hash(member(item, "plan_sha256", "$")?, "$.plan_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("plan_sha256");
            if string(member(item, "plan_sha256", "$")?, "$.plan_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.plan_sha256: recovery simulation plan identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-decision" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "selection_sha256",
                    "status",
                    "reason",
                    "record_sha256s",
                    "inventory",
                    "read_only",
                    "decision_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-decision/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating recovery decision".into());
            }
            validate_hash(member(item, "selection_sha256", "$")?, "$.selection_sha256")?;
            let identities = array(
                member(item, "record_sha256s", "$")?,
                "$.record_sha256s",
                false,
            )?;
            let mut ids = vec![];
            for identity in identities {
                validate_hash(identity, "$.record_sha256s[]")?;
                ids.push(identity.as_str().unwrap());
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err(
                    "$.record_sha256s: recovery decision records must be unique and sorted".into(),
                );
            }
            let status = string(member(item, "status", "$")?, "$.status")?;
            let reason = string(member(item, "reason", "$")?, "$.reason")?;
            let inventory = member(item, "inventory", "$")?;
            if status == "ready" {
                if reason != "stable_inventory" || identities.is_empty() {
                    return Err("$.reason: invalid ready recovery decision".into());
                }
                validate("mutation-recovery-inventory", inventory)?
            } else if status == "blocked" {
                if ![
                    "no_matching_record",
                    "unstable_scan",
                    "conflicting_inventory",
                ]
                .contains(&reason)
                    || !inventory.is_null()
                {
                    return Err("$.reason: invalid blocked recovery decision".into());
                }
                if (reason == "no_matching_record") != identities.is_empty() {
                    return Err(
                        "$.record_sha256s: blocked recovery decision record mismatch".into(),
                    );
                }
            } else {
                return Err("$.status: invalid recovery decision status".into());
            }
            validate_hash(member(item, "decision_sha256", "$")?, "$.decision_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("decision_sha256");
            if string(member(item, "decision_sha256", "$")?, "$.decision_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.decision_sha256: recovery decision identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-scan-selection" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "context_sha256",
                    "storage_epoch_sha256",
                    "matched",
                    "records",
                    "selection_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-scan-selection/0.1"
            {
                return Err("$.schema: unsupported recovery scan selection".into());
            }
            validate_hash(member(item, "context_sha256", "$")?, "$.context_sha256")?;
            validate_hash(
                member(item, "storage_epoch_sha256", "$")?,
                "$.storage_epoch_sha256",
            )?;
            let records = array(member(item, "records", "$")?, "$.records", false)?;
            let mut ids = vec![];
            for record in records {
                validate("mutation-recovery-scan-record", record)?;
                if record["context_sha256"] != item["context_sha256"]
                    || record["storage_epoch_sha256"] != item["storage_epoch_sha256"]
                {
                    return Err("$.records: recovery scan selection binding mismatch".into());
                }
                ids.push(record["record_sha256"].as_str().unwrap());
            }
            let mut ordered = ids.clone();
            ordered.sort();
            ordered.dedup();
            if ids != ordered {
                return Err("$.records: recovery scan records must be unique and sorted".into());
            }
            if member(item, "matched", "$")?.as_bool() != Some(!records.is_empty()) {
                return Err("$.matched: recovery scan selection match mismatch".into());
            }
            validate_hash(member(item, "selection_sha256", "$")?, "$.selection_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("selection_sha256");
            if string(member(item, "selection_sha256", "$")?, "$.selection_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.selection_sha256: recovery scan selection identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-scan-record" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "context_sha256",
                    "storage_epoch_sha256",
                    "session",
                    "record_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-scan-record/0.1"
            {
                return Err("$.schema: unsupported recovery scan record".into());
            }
            validate_hash(member(item, "context_sha256", "$")?, "$.context_sha256")?;
            validate_hash(
                member(item, "storage_epoch_sha256", "$")?,
                "$.storage_epoch_sha256",
            )?;
            let session = member(item, "session", "$")?;
            validate("mutation-recovery-scan-session", session)?;
            if member(item, "storage_epoch_sha256", "$")?
                != &session["attempts"].as_array().unwrap().last().unwrap()["after_sha256"]
            {
                return Err("$.storage_epoch_sha256: recovery scan storage epoch mismatch".into());
            }
            validate_hash(member(item, "record_sha256", "$")?, "$.record_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("record_sha256");
            if string(member(item, "record_sha256", "$")?, "$.record_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.record_sha256: recovery scan record identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-scan-session" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "result",
                    "attempts",
                    "max_attempts",
                    "inventory",
                    "read_only",
                    "session_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-scan-session/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating scan session".into());
            }
            let maximum = member(item, "max_attempts", "$")?
                .as_u64()
                .ok_or("$.max_attempts: invalid retry limit")?;
            if !(1..=3).contains(&maximum) {
                return Err("$.max_attempts: invalid retry limit".into());
            }
            let attempts = array(member(item, "attempts", "$")?, "$.attempts", false)?;
            if attempts.is_empty() || attempts.len() as u64 > maximum {
                return Err("$.attempts: invalid scan attempt count".into());
            }
            for attempt in attempts {
                validate("mutation-recovery-scan", attempt)?
            }
            let result = string(member(item, "result", "$")?, "$.result")?;
            let inventory = member(item, "inventory", "$")?;
            if result == "stable" {
                if attempts.last().unwrap()["status"] != "stable"
                    || attempts[..attempts.len() - 1]
                        .iter()
                        .any(|attempt| attempt["status"] != "changed")
                    || inventory != &attempts.last().unwrap()["inventory"]
                {
                    return Err("$.result: invalid stable retry result".into());
                }
                validate("mutation-recovery-inventory", inventory)?
            } else if result == "exhausted" {
                if attempts.len() as u64 != maximum
                    || attempts
                        .iter()
                        .any(|attempt| attempt["status"] != "changed")
                    || !inventory.is_null()
                {
                    return Err("$.result: invalid exhausted retry result".into());
                }
            } else {
                return Err("$.result: invalid scan session result".into());
            }
            validate_hash(member(item, "session_sha256", "$")?, "$.session_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("session_sha256");
            if string(member(item, "session_sha256", "$")?, "$.session_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.session_sha256: scan session identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-scan" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "status",
                    "before_sha256",
                    "after_sha256",
                    "inventory",
                    "attempts",
                    "read_only",
                    "scan_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-scan/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating recovery scan".into());
            }
            let before = string(member(item, "before_sha256", "$")?, "$.before_sha256")?;
            let after = string(member(item, "after_sha256", "$")?, "$.after_sha256")?;
            validate_hash(member(item, "before_sha256", "$")?, "$.before_sha256")?;
            validate_hash(member(item, "after_sha256", "$")?, "$.after_sha256")?;
            let status = string(member(item, "status", "$")?, "$.status")?;
            if !matches!(status, "stable" | "changed") || (status == "stable") != (before == after)
            {
                return Err("$.status: recovery scan stability mismatch".into());
            }
            let inventory = member(item, "inventory", "$")?;
            if status == "stable" {
                validate("mutation-recovery-inventory", inventory)?
            } else if !inventory.is_null() {
                return Err("$.inventory: changed scan cannot expose inventory".into());
            }
            if member(item, "attempts", "$")?.as_u64() != Some(1) {
                return Err("$.attempts: unsupported scan attempt count".into());
            }
            validate_hash(member(item, "scan_sha256", "$")?, "$.scan_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("scan_sha256");
            if string(member(item, "scan_sha256", "$")?, "$.scan_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.scan_sha256: recovery scan identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-inventory" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "entries",
                    "counts",
                    "invalid_entries",
                    "read_only",
                    "inventory_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-inventory/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating recovery inventory".into());
            }
            let entries = array(member(item, "entries", "$")?, "$.entries", false)?;
            let mut plans = vec![];
            for entry in entries {
                validate("mutation-recovery-report", entry)?;
                plans.push(string(
                    member(object(entry, "$.entries[]")?, "plan_sha256", "$.entries[]")?,
                    "$.entries[].plan_sha256",
                )?)
            }
            if !plans.windows(2).all(|pair| pair[0] < pair[1]) {
                return Err("$.entries: recovery reports must be unique and sorted".into());
            }
            let counts = object(member(item, "counts", "$")?, "$.counts")?;
            exact_keys(
                counts,
                "$.counts",
                &["complete", "incomplete", "corrupt"],
                &[],
            )?;
            for status in ["complete", "incomplete", "corrupt"] {
                let count = member(counts, status, "$.counts")?
                    .as_u64()
                    .ok_or("$.counts: invalid recovery count")?;
                let actual = entries
                    .iter()
                    .filter(|entry| entry["status"] == status)
                    .count() as u64;
                if count != actual {
                    return Err(format!("$.counts.{status}: recovery count mismatch"));
                }
            }
            member(item, "invalid_entries", "$")?
                .as_u64()
                .ok_or("$.invalid_entries: invalid storage entry count")?;
            validate_hash(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("inventory_sha256");
            if string(member(item, "inventory_sha256", "$")?, "$.inventory_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.inventory_sha256: recovery inventory identity mismatch".into());
            }
            Ok(())
        }
        "mutation-recovery-report" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "plan_sha256",
                    "status",
                    "reason",
                    "transcript_sha256",
                    "receipt_count",
                    "latest_receipt_sha256",
                    "read_only",
                    "report_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-recovery-report/0.1"
                || member(item, "read_only", "$")?.as_bool() != Some(true)
            {
                return Err("$.schema: unsupported or mutating recovery report".into());
            }
            validate_hash(member(item, "plan_sha256", "$")?, "$.plan_sha256")?;
            let status = string(member(item, "status", "$")?, "$.status")?;
            let reason = member(item, "reason", "$")?.as_str();
            if !matches!(
                (status, reason),
                ("complete", None)
                    | ("incomplete", Some("transcript_missing" | "receipt_missing"))
                    | ("corrupt", Some("transcript_invalid" | "receipt_invalid"))
            ) {
                return Err("$.status: invalid recovery classification".into());
            }
            let transcript = member(item, "transcript_sha256", "$")?;
            if !transcript.is_null() {
                validate_hash(transcript, "$.transcript_sha256")?
            }
            let latest = member(item, "latest_receipt_sha256", "$")?;
            if !latest.is_null() {
                validate_hash(latest, "$.latest_receipt_sha256")?
            }
            let count = member(item, "receipt_count", "$")?
                .as_u64()
                .ok_or("$.receipt_count: invalid receipt count")?;
            if (status == "complete") != (!transcript.is_null() && count > 0 && !latest.is_null()) {
                return Err("$.status: recovery completeness mismatch".into());
            }
            if status == "incomplete" && (count != 0 || !latest.is_null()) {
                return Err("$.receipt_count: incomplete recovery cannot contain receipts".into());
            }
            if reason == Some("transcript_missing") && !transcript.is_null() {
                return Err(
                    "$.transcript_sha256: missing transcript must have null identity".into(),
                );
            }
            validate_hash(member(item, "report_sha256", "$")?, "$.report_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("report_sha256");
            if string(member(item, "report_sha256", "$")?, "$.report_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.report_sha256: recovery report identity mismatch".into());
            }
            Ok(())
        }
        "mutation-transcript-receipt" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "plan_sha256",
                    "transcript_sha256",
                    "recorded_at",
                    "persisted",
                    "created",
                    "apply",
                    "changed",
                    "receipt_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")?
                != "ailig.mutation-transcript-receipt/0.1"
                || member(item, "persisted", "$")?.as_bool() != Some(true)
                || member(item, "apply", "$")?.as_bool() != Some(false)
                || member(item, "changed", "$")?.as_bool() != Some(false)
            {
                return Err(
                    "$.schema: unsupported, unpersisted, or mutating transcript receipt".into(),
                );
            }
            validate_hash(member(item, "plan_sha256", "$")?, "$.plan_sha256")?;
            validate_hash(
                member(item, "transcript_sha256", "$")?,
                "$.transcript_sha256",
            )?;
            member(item, "recorded_at", "$")?
                .as_u64()
                .ok_or("$.recorded_at: invalid receipt time")?;
            member(item, "created", "$")?
                .as_bool()
                .ok_or("$.created: must be boolean")?;
            validate_hash(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?;
            let mut unsigned = item.clone();
            unsigned.remove("receipt_sha256");
            if string(member(item, "receipt_sha256", "$")?, "$.receipt_sha256")?
                != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.receipt_sha256: transcript receipt identity mismatch".into());
            }
            Ok(())
        }
        "mutation-transcript" => {
            reject_floats(value, "$")?;
            let item = object(value, "$")?;
            exact_keys(
                item,
                "$",
                &[
                    "schema",
                    "plan_sha256",
                    "events",
                    "result",
                    "changed",
                    "transcript_sha256",
                ],
                &[],
            )?;
            if string(member(item, "schema", "$")?, "$.schema")? != "ailig.mutation-transcript/0.1"
                || string(member(item, "result", "$")?, "$.result")? != "simulated"
                || member(item, "changed", "$")?.as_bool() != Some(false)
            {
                return Err("$.schema: unsupported or mutating transcript".into());
            }
            validate_hash(member(item, "plan_sha256", "$")?, "$.plan_sha256")?;
            let events = array(member(item, "events", "$")?, "$.events", true)?;
            let kinds = [
                "plan",
                "state.planned",
                "state.approved",
                "read-effect",
                "precondition-evidence",
                "state.commit-ready",
                "commit-intent",
                "commit-outcome",
            ];
            if events.len() != kinds.len() {
                return Err("$.events: incomplete mutation transcript".into());
            }
            for (index, (raw, kind)) in events.iter().zip(kinds).enumerate() {
                let path = format!("$.events[{index}]");
                let event = object(raw, &path)?;
                exact_keys(event, &path, &["kind", "sha256"], &[])?;
                if string(member(event, "kind", &path)?, &format!("{path}.kind"))? != kind {
                    return Err(format!("{path}.kind: mutation transcript order mismatch"));
                }
                validate_hash(member(event, "sha256", &path)?, &format!("{path}.sha256"))?;
            }
            if events[0]["sha256"] != item["plan_sha256"] {
                return Err("$.events[0].sha256: transcript plan mismatch".into());
            }
            validate_hash(
                member(item, "transcript_sha256", "$")?,
                "$.transcript_sha256",
            )?;
            let mut unsigned = item.clone();
            unsigned.remove("transcript_sha256");
            if string(
                member(item, "transcript_sha256", "$")?,
                "$.transcript_sha256",
            )? != canonical_hash(&Value::Object(unsigned))?
            {
                return Err("$.transcript_sha256: mutation transcript identity mismatch".into());
            }
            Ok(())
        }
        _ => Err(format!("unsupported artifact kind {kind}")),
    }
}

pub(crate) fn registry_rule(operation: &str) -> Result<String> {
    let registry = PARSED_OPERATION_REGISTRY
        .get_or_init(|| {
            serde_json::from_str(OPERATION_REGISTRY)
                .map_err(|error| format!("operation registry: {error}"))
        })
        .as_ref()
        .map_err(Clone::clone)?;
    registry["operations"][operation]["rule"]
        .as_str()
        .map(str::to_owned)
        .ok_or_else(|| format!("unknown operation {operation}"))
}

pub(crate) fn canonical_hash(value: &Value) -> Result<String> {
    reject_floats(value, "$")?;
    let bytes = serde_json::to_vec(value).map_err(|error| error.to_string())?;
    Ok(format!("{:x}", Sha256::digest(bytes)))
}
