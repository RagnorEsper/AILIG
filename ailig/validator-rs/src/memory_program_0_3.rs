use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash, validate_memory_model_0_3};

pub const MEMORY_TEMPORAL_OPERATIONS_0_3: &[&str] = &[
    "memory.borrow",
    "memory.create",
    "memory.read",
    "memory.release-loan",
    "memory.release-region",
    "memory.write",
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

struct Simulation {
    trace: Vec<String>,
    reads: u64,
    writes: u64,
    regions: Vec<Value>,
    loans: Vec<Value>,
}

fn simulate(memory: &Value, operations: &Value) -> Result<Simulation> {
    let memory = object(memory, "$.memory")?;
    let regions = array(&memory["regions"], "$.memory.regions")?
        .iter()
        .map(|raw| {
            let region = object(raw, "$.memory.regions[]")?;
            Ok((identifier(&region["name"], "$.memory.regions[].name")?, raw))
        })
        .collect::<Result<BTreeMap<_, _>>>()?;
    let loans = array(&memory["loans"], "$.memory.loans")?
        .iter()
        .map(|raw| {
            let loan = object(raw, "$.memory.loans[]")?;
            Ok((identifier(&loan["name"], "$.memory.loans[].name")?, raw))
        })
        .collect::<Result<BTreeMap<_, _>>>()?;
    let mut region_state = regions
        .keys()
        .map(|name| (name.clone(), "absent".to_owned()))
        .collect::<BTreeMap<_, _>>();
    let mut initialized = regions
        .keys()
        .map(|name| (name.clone(), false))
        .collect::<BTreeMap<_, _>>();
    let mut loan_state = loans
        .keys()
        .map(|name| (name.clone(), "inactive".to_owned()))
        .collect::<BTreeMap<_, _>>();
    let mut trace = Vec::new();
    let mut reads = 0_u64;
    let mut writes = 0_u64;
    let mut operation_ids = BTreeSet::new();

    for (index, raw) in array(operations, "$.operations")?.iter().enumerate() {
        let path = format!("$.operations[{index}]");
        let operation = object(raw, &path)?;
        let opcode = operation["op"].as_str().unwrap_or("");
        let reference = if matches!(opcode, "memory.create" | "memory.release-region") {
            "region"
        } else {
            "loan"
        };
        exact(operation, &["id", "op", reference], &path)?;
        let identity = identifier(&operation["id"], &format!("{path}.id"))?;
        if !operation_ids.insert(identity.clone()) {
            return Err(format!("{path}.id: duplicate operation"));
        }
        if !MEMORY_TEMPORAL_OPERATIONS_0_3.contains(&opcode) {
            return Err(format!("{path}.op: unsupported temporal memory operation"));
        }

        if reference == "region" {
            let region_name = operation["region"].as_str().unwrap_or("");
            let Some(region) = regions.get(region_name) else {
                return Err(format!("{path}.region: unknown region"));
            };
            if opcode == "memory.create" {
                if region_state[region_name] != "absent" {
                    return Err(format!("{path}.region: region is already created"));
                }
                region_state.insert(region_name.to_owned(), "alive".to_owned());
                initialized.insert(
                    region_name.to_owned(),
                    region["initialization"] != "uninitialized",
                );
            } else {
                if region_state[region_name] != "alive" {
                    return Err(format!("{path}.region: region is not alive"));
                }
                if !matches!(region["lifetime"].as_str(), Some("lexical" | "dynamic")) {
                    return Err(format!("{path}.region: region lifetime cannot be released"));
                }
                if loans.iter().any(|(name, loan)| {
                    loan_state[name] == "active" && loan["region"] == region_name
                }) {
                    return Err(format!("{path}.region: region has active loans"));
                }
                region_state.insert(region_name.to_owned(), "released".to_owned());
            }
        } else {
            let loan_name = operation["loan"].as_str().unwrap_or("");
            let Some(loan) = loans.get(loan_name) else {
                return Err(format!("{path}.loan: unknown loan"));
            };
            let region_name = loan["region"].as_str().unwrap();
            if opcode == "memory.borrow" {
                if region_state[region_name] != "alive" {
                    return Err(format!("{path}.loan: region is not alive"));
                }
                if loan_state[loan_name] == "active" {
                    return Err(format!("{path}.loan: loan is already active"));
                }
                if loan_state[loan_name] == "released" {
                    return Err(format!("{path}.loan: loan is already released"));
                }
                let active_accesses = loans
                    .iter()
                    .filter(|(name, candidate)| {
                        candidate["region"] == region_name
                            && loan_state[*name] == "active"
                            && candidate["access"] != "raw"
                    })
                    .map(|(_, candidate)| candidate["access"].as_str().unwrap())
                    .collect::<Vec<_>>();
                if loan["access"] == "unique" && !active_accesses.is_empty()
                    || loan["access"] == "shared" && active_accesses.contains(&"unique")
                {
                    return Err(format!("{path}.loan: active safe loans alias region"));
                }
                loan_state.insert(loan_name.to_owned(), "active".to_owned());
            } else if matches!(opcode, "memory.read" | "memory.write") {
                if loan_state[loan_name] != "active" {
                    return Err(format!("{path}.loan: loan is not active"));
                }
                if region_state[region_name] != "alive" {
                    return Err(format!("{path}.loan: region is not alive"));
                }
                if loan["access"] == "raw" {
                    let required = if regions[region_name]["storage"] == "device" {
                        if opcode == "memory.read" {
                            "memory.volatile-read"
                        } else {
                            "memory.volatile-write"
                        }
                    } else {
                        "memory.pointer-dereference"
                    };
                    if !memory["unsafe_operations"]
                        .as_array()
                        .unwrap()
                        .iter()
                        .any(|operation| operation == required)
                    {
                        return Err(format!("{path}.loan: raw access requires {required}"));
                    }
                }
                if opcode == "memory.read" {
                    if !initialized[region_name] {
                        return Err(format!("{path}.loan: read from uninitialized region"));
                    }
                    reads += 1;
                } else {
                    if !matches!(loan["access"].as_str(), Some("unique" | "raw")) {
                        return Err(format!("{path}.loan: write requires unique or raw loan"));
                    }
                    initialized.insert(region_name.to_owned(), true);
                    writes += 1;
                }
            } else {
                if loan_state[loan_name] != "active" {
                    return Err(format!("{path}.loan: loan is not active"));
                }
                loan_state.insert(loan_name.to_owned(), "released".to_owned());
            }
        }
        trace.push(identity);
    }

    for (name, state) in &loan_state {
        if state == "active" {
            return Err(format!("$.operations: loan {name} escapes program"));
        }
    }
    for (name, state) in &region_state {
        if state == "alive"
            && matches!(
                regions[name]["lifetime"].as_str(),
                Some("lexical" | "dynamic")
            )
        {
            return Err(format!("$.operations: region {name} escapes program"));
        }
    }

    Ok(Simulation {
        trace,
        reads,
        writes,
        regions: regions
            .keys()
            .map(|name| {
                json!({
                    "name": name,
                    "state": region_state[name],
                    "initialized": initialized[name],
                })
            })
            .collect(),
        loans: loans
            .keys()
            .map(|name| json!({"name": name, "state": loan_state[name]}))
            .collect(),
    })
}

pub fn validate_memory_program_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "memory",
            "operations",
            "read_only",
            "program_sha256",
        ],
        "$",
    )?;
    let operations = array(&root["operations"], "$.operations")?;
    if root["schema"] != "ailig.memory-program/0.3"
        || root["read_only"] != true
        || operations.is_empty()
        || operations.len() > 100_000
    {
        return Err("$.schema: unsupported memory program".into());
    }
    validate_memory_model_0_3(&root["memory"])?;
    if root["memory"]["profile"] == "pure" {
        return Err("$.memory.profile: memory program unavailable in pure profile".into());
    }
    simulate(&root["memory"], &root["operations"])?;
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("program_sha256");
    if root["program_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.program_sha256: memory program identity mismatch".into());
    }
    Ok(())
}

pub fn validate_memory_execution_receipt_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "program_sha256",
            "trace",
            "reads",
            "writes",
            "regions",
            "loans",
            "read_only",
            "execution_sha256",
        ],
        "$",
    )?;
    if root["schema"] != "ailig.memory-execution-receipt/0.3"
        || root["read_only"] != true
        || !root["reads"].is_u64()
        || !root["writes"].is_u64()
    {
        return Err("$.schema: invalid memory receipt".into());
    }
    let trace = array(&root["trace"], "$.trace")?;
    let mut trace_ids = BTreeSet::new();
    for (index, item) in trace.iter().enumerate() {
        let identity = identifier(item, &format!("$.trace[{index}]"))?;
        if !trace_ids.insert(identity) {
            return Err("$.trace: trace identities must be unique".into());
        }
    }
    let mut region_names = Vec::new();
    for (index, raw) in array(&root["regions"], "$.regions")?.iter().enumerate() {
        let path = format!("$.regions[{index}]");
        let region = object(raw, &path)?;
        exact(region, &["name", "state", "initialized"], &path)?;
        region_names.push(identifier(&region["name"], &format!("{path}.name"))?);
        if !matches!(
            region["state"].as_str(),
            Some("absent" | "alive" | "released")
        ) || !region["initialized"].is_boolean()
        {
            return Err(format!("{path}: invalid region state"));
        }
    }
    let mut loan_names = Vec::new();
    for (index, raw) in array(&root["loans"], "$.loans")?.iter().enumerate() {
        let path = format!("$.loans[{index}]");
        let loan = object(raw, &path)?;
        exact(loan, &["name", "state"], &path)?;
        loan_names.push(identifier(&loan["name"], &format!("{path}.name"))?);
        if !matches!(
            loan["state"].as_str(),
            Some("inactive" | "active" | "released")
        ) {
            return Err(format!("{path}: invalid loan state"));
        }
    }
    if region_names
        != region_names
            .iter()
            .cloned()
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect::<Vec<_>>()
    {
        return Err("$.regions: region states must be unique and sorted".into());
    }
    if loan_names
        != loan_names
            .iter()
            .cloned()
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect::<Vec<_>>()
    {
        return Err("$.loans: loan states must be unique and sorted".into());
    }
    for member in ["program_sha256", "execution_sha256"] {
        let identity = root[member].as_str().unwrap_or("");
        if identity.len() != 64
            || !identity
                .bytes()
                .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        {
            return Err(format!("$.{member}: invalid identity"));
        }
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("execution_sha256");
    if root["execution_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.execution_sha256: memory receipt identity mismatch".into());
    }
    Ok(())
}

pub fn execute_memory_program_0_3(value: &Value) -> Result<Value> {
    validate_memory_program_0_3(value)?;
    let root = object(value, "$")?;
    let result = simulate(&root["memory"], &root["operations"])?;
    let mut unsigned = json!({
        "schema": "ailig.memory-execution-receipt/0.3",
        "program_sha256": root["program_sha256"],
        "trace": result.trace,
        "reads": result.reads,
        "writes": result.writes,
        "regions": result.regions,
        "loans": result.loans,
        "read_only": true,
    });
    let identity = canonical_hash(&unsigned)?;
    unsigned["execution_sha256"] = Value::String(identity);
    validate_memory_execution_receipt_0_3(&unsigned)?;
    Ok(unsigned)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sign(mut value: Value, member: &str) -> Value {
        let identity = canonical_hash(&value).unwrap();
        value[member] = Value::String(identity);
        value
    }

    fn fixture() -> Value {
        let memory = sign(
            json!({
                "schema": "ailig.memory-model/0.3",
                "profile": "hosted",
                "target": {
                    "pointer_bits": 64,
                    "endianness": "little",
                    "maximum_alignment": 64
                },
                "regions": [{
                    "name": "request",
                    "storage": "stack",
                    "lifetime": "lexical",
                    "access": "unique",
                    "initialization": "initialized",
                    "allocation": "implicit-stack",
                    "unsafe": false
                }],
                "loans": [{
                    "name": "request-view",
                    "region": "request",
                    "access": "unique",
                    "lifetime": "lexical",
                    "unsafe": false
                }],
                "layouts": [],
                "unsafe_operations": [],
                "read_only": true
            }),
            "memory_sha256",
        );
        sign(
            json!({
                "schema": "ailig.memory-program/0.3",
                "memory": memory,
                "operations": [
                    {"id": "create", "op": "memory.create", "region": "request"},
                    {"id": "borrow", "op": "memory.borrow", "loan": "request-view"},
                    {"id": "write", "op": "memory.write", "loan": "request-view"},
                    {"id": "read", "op": "memory.read", "loan": "request-view"},
                    {"id": "release-loan", "op": "memory.release-loan", "loan": "request-view"},
                    {"id": "release-region", "op": "memory.release-region", "region": "request"}
                ],
                "read_only": true
            }),
            "program_sha256",
        )
    }

    #[test]
    fn lifecycle_executes_and_double_borrow_fails_closed() {
        let program = fixture();
        let receipt = execute_memory_program_0_3(&program).unwrap();
        assert_eq!(receipt["reads"], 1);
        assert_eq!(receipt["writes"], 1);
        assert_eq!(receipt["regions"][0]["state"], "released");
        assert_eq!(receipt["loans"][0]["state"], "released");

        let mut invalid = program;
        invalid["operations"].as_array_mut().unwrap().insert(
            2,
            json!({
                "id": "borrow-again",
                "op": "memory.borrow",
                "loan": "request-view"
            }),
        );
        invalid.as_object_mut().unwrap().remove("program_sha256");
        invalid = sign(invalid, "program_sha256");
        assert!(
            execute_memory_program_0_3(&invalid)
                .unwrap_err()
                .contains("loan is already active")
        );
    }
}
