//! Deterministic SemVer dependency solver and transitive package lock 0.4.
use crate::{Result, canonical_hash};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};
type Version = (u64, u64, u64);
type QueueItem = (String, String, Vec<String>);
type Selection = BTreeMap<String, Value>;
type Constraints = BTreeMap<String, Vec<String>>;
fn version(text: &str) -> Result<Version> {
    let raw = text.split('.').collect::<Vec<_>>();
    if raw.len() != 3
        || raw.iter().any(|v| {
            v.is_empty()
                || (v.len() > 1 && v.starts_with('0'))
                || !v.bytes().all(|b| b.is_ascii_digit())
        })
    {
        return Err(format!("invalid stable semantic version: {text}"));
    }
    Ok((
        raw[0].parse().map_err(|_| "invalid version")?,
        raw[1].parse().map_err(|_| "invalid version")?,
        raw[2].parse().map_err(|_| "invalid version")?,
    ))
}
fn constraint(text: &str) -> Result<(u8, Version)> {
    let bytes = text.as_bytes();
    if bytes.len() < 2 || !matches!(bytes[0], b'=' | b'^') {
        return Err(format!("invalid version constraint: {text}"));
    }
    Ok((bytes[0], version(&text[1..])?))
}
fn matches_rule(current: &str, rule: &str) -> Result<bool> {
    let current = version(current)?;
    let (kind, base) = constraint(rule)?;
    if kind == b'=' {
        return Ok(current == base);
    }
    let upper = if base.0 > 0 {
        (base.0 + 1, 0, 0)
    } else if base.1 > 0 {
        (0, base.1 + 1, 0)
    } else {
        (0, 0, base.2 + 1)
    };
    Ok(current >= base && current < upper)
}
fn valid_name(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 96
        && value.bytes().enumerate().all(|(i, b)| {
            b.is_ascii_lowercase() || b.is_ascii_digit() && i > 0 || matches!(b, b'.' | b'_' | b'-')
        })
}
fn requirements(value: &Value) -> Result<Vec<Value>> {
    let Some(values) = value.as_array() else {
        return Err("invalid dependency requirements".into());
    };
    let mut names = Vec::new();
    for item in values {
        let Some(object) = item.as_object() else {
            return Err("invalid dependency requirements".into());
        };
        if object.keys().map(String::as_str).collect::<BTreeSet<_>>()
            != BTreeSet::from(["constraint", "name"])
        {
            return Err("invalid dependency requirements".into());
        }
        let name = item["name"]
            .as_str()
            .filter(|v| valid_name(v))
            .ok_or("invalid dependency requirements")?;
        constraint(
            item["constraint"]
                .as_str()
                .ok_or("invalid dependency requirements")?,
        )?;
        names.push(name.to_owned());
    }
    let canonical = names
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    if names != canonical {
        return Err("dependency requirements must be unique and sorted".into());
    }
    Ok(values.clone())
}
pub fn build_structured_package_release_0_4(
    name: &str,
    release_version: &str,
    artifact_sha256: &str,
    dependencies: &Value,
) -> Result<Value> {
    if !valid_name(name) {
        return Err("invalid package name".into());
    }
    version(release_version)?;
    if artifact_sha256.len() != 64
        || !artifact_sha256
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
    {
        return Err("invalid artifact identity".into());
    }
    let dependencies = requirements(dependencies)?;
    let mut value = json!({"schema":"ailig.structured-package-release/0.4","name":name,"version":release_version,"artifact_sha256":artifact_sha256,"dependencies":dependencies,"read_only":true});
    value["release_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_structured_package_release_0_4(value: &Value) -> Result<()> {
    let expected = build_structured_package_release_0_4(
        value["name"].as_str().unwrap_or(""),
        value["version"].as_str().unwrap_or(""),
        value["artifact_sha256"].as_str().unwrap_or(""),
        &value["dependencies"],
    )?;
    if value != &expected {
        return Err("structured package release mismatch".into());
    }
    Ok(())
}
fn search(
    queue: Vec<QueueItem>,
    selected: Selection,
    constraints: Constraints,
    registry: &BTreeMap<String, Vec<Value>>,
    cycles: &mut Vec<String>,
) -> Result<Option<(Selection, Constraints)>> {
    if queue.is_empty() {
        return Ok(Some((selected, constraints)));
    }
    let (name, rule, path) = queue[0].clone();
    let remaining = queue[1..].to_vec();
    if path.contains(&name) {
        cycles.push(
            path.into_iter()
                .chain(std::iter::once(name))
                .collect::<Vec<_>>()
                .join(" -> "),
        );
        return Ok(None);
    }
    let mut rules = constraints.clone();
    let entry = rules.entry(name.clone()).or_default();
    entry.push(rule);
    entry.sort();
    entry.dedup();
    if let Some(chosen) = selected.get(&name) {
        return if rules[&name]
            .iter()
            .all(|r| matches_rule(chosen["version"].as_str().unwrap(), r).unwrap_or(false))
        {
            search(remaining, selected, rules, registry, cycles)
        } else {
            Ok(None)
        };
    }
    let candidates = registry.get(&name).cloned().unwrap_or_default();
    for candidate in candidates {
        if !rules[&name]
            .iter()
            .all(|r| matches_rule(candidate["version"].as_str().unwrap(), r).unwrap_or(false))
        {
            continue;
        }
        let mut chosen = selected.clone();
        chosen.insert(name.clone(), candidate.clone());
        let mut pending = candidate["dependencies"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| {
                (
                    v["name"].as_str().unwrap().to_owned(),
                    v["constraint"].as_str().unwrap().to_owned(),
                    path.iter()
                        .cloned()
                        .chain(std::iter::once(name.clone()))
                        .collect(),
                )
            })
            .collect::<Vec<_>>();
        pending.extend(remaining.clone());
        if let Some(result) = search(pending, chosen, rules.clone(), registry, cycles)? {
            return Ok(Some(result));
        }
    }
    Ok(None)
}
pub fn solve_structured_package_lock_0_4(
    root_manifest_sha256: &str,
    root_requirements: &Value,
    releases: &Value,
) -> Result<Value> {
    if root_manifest_sha256.len() != 64 {
        return Err("invalid root manifest identity".into());
    }
    let root_requirements = requirements(root_requirements)?;
    let Some(releases) = releases.as_array() else {
        return Err("release registry must be array".into());
    };
    let mut registry = BTreeMap::<String, Vec<Value>>::new();
    let mut identities = BTreeSet::new();
    for release in releases {
        validate_structured_package_release_0_4(release)?;
        let identity = (
            release["name"].as_str().unwrap().to_owned(),
            release["version"].as_str().unwrap().to_owned(),
        );
        if !identities.insert(identity) {
            return Err("duplicate package release".into());
        }
        registry
            .entry(release["name"].as_str().unwrap().to_owned())
            .or_default()
            .push(release.clone());
    }
    for values in registry.values_mut() {
        values.sort_by(|a, b| {
            version(b["version"].as_str().unwrap())
                .unwrap()
                .cmp(&version(a["version"].as_str().unwrap()).unwrap())
        })
    }
    let queue = root_requirements
        .iter()
        .map(|v| {
            (
                v["name"].as_str().unwrap().to_owned(),
                v["constraint"].as_str().unwrap().to_owned(),
                vec![],
            )
        })
        .collect();
    let mut cycles = Vec::new();
    let Some((selected, constraints)) = search(
        queue,
        BTreeMap::new(),
        BTreeMap::new(),
        &registry,
        &mut cycles,
    )?
    else {
        if let Some(cycle) = cycles.into_iter().min() {
            return Err(format!("dependency cycle: {cycle}"));
        }
        return Err("dependency conflict or unavailable release".into());
    };
    let packages=selected.iter().map(|(name,release)|json!({"name":name,"version":release["version"],"release_sha256":release["release_sha256"],"artifact_sha256":release["artifact_sha256"],"dependencies":release["dependencies"].as_array().unwrap().iter().map(|v|v["name"].clone()).collect::<Vec<_>>(),"constraints":constraints[name]})).collect::<Vec<_>>();
    let mut value = json!({"schema":"ailig.structured-package-lock/0.4","root_manifest_sha256":root_manifest_sha256,"requirements":root_requirements,"packages":packages,"offline":true,"read_only":true});
    value["lock_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}
pub fn validate_structured_package_lock_0_4(value: &Value, releases: &Value) -> Result<()> {
    if value
        != &solve_structured_package_lock_0_4(
            value["root_manifest_sha256"].as_str().unwrap_or(""),
            &value["requirements"],
            releases,
        )?
    {
        return Err("transitive package lock mismatch".into());
    }
    Ok(())
}
pub fn flatten_structured_package_lock_0_4(value: &Value, releases: &Value) -> Result<Value> {
    validate_structured_package_lock_0_4(value, releases)?;
    let dependencies = value["packages"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| json!({"name":v["name"],"artifact_sha256":v["artifact_sha256"]}))
        .collect::<Vec<_>>();
    let mut flat = json!({"schema":"ailig.structured-package-lock/0.3","root_manifest_sha256":value["root_manifest_sha256"],"dependencies":dependencies,"offline":true,"read_only":true});
    flat["lock_sha256"] = json!(canonical_hash(&flat)?);
    Ok(flat)
}
