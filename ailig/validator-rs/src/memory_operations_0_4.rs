//! Structured memory signatures. These do not extend legacy 0.3 admission.
use crate::Result;
use serde_json::{Map, Value, json};
use std::collections::BTreeMap;

pub const OPERATIONS: &[&str] = &[
    "const.value",
    "const.unit",
    "atomic.fence",
    "atomic.fetch-add",
    "atomic.fetch-sub",
    "atomic.fetch-and",
    "atomic.fetch-or",
    "atomic.fetch-xor",
    "atomic.load",
    "atomic.store",
    "atomic.exchange",
    "atomic.compare-exchange",
    "const.address",
    "addr.from-u64",
    "addr.to-u64",
    "mem.alloc",
    "mem.alloc-uninit",
    "mem.free",
    "mem.static",
    "ref.load",
    "ref.store",
    "ref.end",
    "ref.field",
    "ref.index",
    "ref.case",
    "ref.reborrow",
    "ref.to-raw",
    "ptr.to-reference",
    "ptr.null",
    "ptr.borrow",
    "ptr.load",
    "ptr.store",
    "ptr.cast",
    "ptr.with-address",
    "ptr.from-address",
    "ptr.address",
    "slice.from-array",
    "slice.index",
    "slice.length",
    "unsafe.begin",
    "unsafe.end",
    "call.memory",
];
pub fn extra(op: &str) -> &'static [&'static str] {
    match op {
        "atomic.compare-exchange" => &["order", "failure_order"],
        "atomic.fence" | "atomic.fetch-add" | "atomic.fetch-sub" => &["order"],
        "atomic.fetch-and" | "atomic.fetch-or" | "atomic.fetch-xor" => &["order"],
        "atomic.load" | "atomic.store" | "atomic.exchange" => &["order"],
        "mem.alloc" | "mem.alloc-uninit" => &["region", "capability", "storage", "representation"],
        "mem.static" => &["static"],
        "ref.field" | "ref.case" => &["selector"],
        "unsafe.begin" => &["operations", "obligations"],
        "call.memory" => &["callee", "ownership"],
        _ => &[],
    }
}
pub fn identifier(value: &Value) -> bool {
    value.as_str().is_some_and(|s| {
        !s.is_empty()
            && s.len() <= 96
            && s.as_bytes()[0].is_ascii_lowercase()
            && s.bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b"._-".contains(&b))
    })
}
fn reference(node: &Value) -> bool {
    node["kind"] == "reference"
}
fn pointer(node: &Value) -> bool {
    node["kind"] == "pointer"
}
fn same_reference(parent: &Value, child: &Value, target: &Value) -> bool {
    reference(parent)
        && reference(child)
        && child["region"] == parent["region"]
        && child["access"] == parent["access"]
        && child["target"] == *target
}

/// Shared order policy for structured memory and specialized atomic source.
pub(crate) fn atomic_order(op: &str, order: &str, failure: Option<&str>) -> bool {
    if op == "atomic.compare-exchange" {
        return matches!(
            (order, failure),
            ("relaxed" | "release", Some("relaxed"))
                | ("acquire" | "acq_rel", Some("relaxed" | "acquire"))
                | ("seq_cst", Some("relaxed" | "acquire" | "seq_cst"))
        );
    }
    failure.is_none()
        && match op {
            "atomic.load" => matches!(order, "relaxed" | "acquire" | "seq_cst"),
            "atomic.store" => matches!(order, "relaxed" | "release" | "seq_cst"),
            "atomic.fence" => matches!(order, "acquire" | "release" | "acq_rel" | "seq_cst"),
            "atomic.exchange" | "atomic.fetch-add" | "atomic.fetch-sub" | "atomic.fetch-and"
            | "atomic.fetch-or" | "atomic.fetch-xor" => matches!(
                order,
                "relaxed" | "acquire" | "release" | "acq_rel" | "seq_cst"
            ),
            _ => false,
        }
}

pub fn signature(
    operation: &Value,
    interface: &Map<String, Value>,
    descriptors: &BTreeMap<String, Value>,
    function: &str,
) -> Result<bool> {
    let op = operation["op"].as_str().ok_or("invalid memory opcode")?;
    let ports = operation["inputs"]
        .as_array()
        .ok_or("invalid memory inputs")?;
    let outputs = operation["outputs"]
        .as_array()
        .ok_or("invalid memory outputs")?;
    if outputs.len() != 1 || outputs[0]["name"] != "value" {
        return Ok(false);
    }
    let out = &descriptors[outputs[0]["type_sha256"]
        .as_str()
        .ok_or("invalid output identity")?];
    let names = ports
        .iter()
        .map(|p| p["name"].as_str().ok_or("invalid port name"))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let ins = ports
        .iter()
        .map(|p| {
            descriptors
                .get(p["type_sha256"].as_str().ok_or("invalid input identity")?)
                .ok_or("undeclared input type")
        })
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let unit = json!({"kind":"primitive","name":"unit"});
    let u64_node = json!({"kind":"primitive","name":"u64"});
    let address = json!({"kind":"primitive","name":"address"});
    let mut required = Vec::<String>::new();
    let memory = vec!["memory".to_owned()];
    let unsafe_memory = vec!["memory".to_owned(), "memory.unsafe".to_owned()];
    let valid = match op {
        "const.value" => {
            names == ["literal"]
                && ins.len() == 1
                && *ins[0] == *out
                && ports[0].get("literal").is_some()
        }
        "const.unit" => names.is_empty() && *out == unit,
        "atomic.fence" => {
            required = vec!["synchronization".to_owned()];
            names.is_empty()
                && *out == unit
                && matches!(
                    interface["profile"].as_str(),
                    Some("systems" | "freestanding")
                )
                && atomic_order(op, operation["order"].as_str().unwrap_or_default(), None)
        }

        "atomic.compare-exchange" => {
            required = vec!["memory".to_owned(), "synchronization".to_owned()];
            let valid_orders = atomic_order(
                op,
                operation["order"].as_str().unwrap_or_default(),
                operation["failure_order"].as_str(),
            );
            matches!(
                interface["profile"].as_str(),
                Some("systems" | "freestanding")
            ) && names == ["expected", "reference", "value"]
                && *ins[0] == u64_node
                && reference(ins[1])
                && ins[1]["access"] == "unique"
                && ins[1]["target"] == u64_node
                && *ins[2] == u64_node
                && *out == u64_node
                && ports[1].get("source").is_some()
                && valid_orders
        }
        "atomic.load" | "atomic.store" | "atomic.exchange" | "atomic.fetch-add"
        | "atomic.fetch-sub" | "atomic.fetch-and" | "atomic.fetch-or" | "atomic.fetch-xor" => {
            required = vec!["memory".to_owned(), "synchronization".to_owned()];
            let load = op == "atomic.load";
            let valid_order =
                atomic_order(op, operation["order"].as_str().unwrap_or_default(), None);
            let valid_names = if load {
                names == ["reference"]
            } else {
                names == ["reference", "value"]
            };
            let expected_result = if op == "atomic.store" {
                &unit
            } else {
                &u64_node
            };
            matches!(
                interface["profile"].as_str(),
                Some("systems" | "freestanding")
            ) && valid_names
                && reference(ins[0])
                && ins[0]["access"] == "unique"
                && ins[0]["target"] == u64_node
                && (load || *ins[1] == u64_node)
                && out == expected_result
                && ports[0].get("source").is_some()
                && valid_order
        }
        "const.address" => {
            names == ["literal"]
                && ins == [&address]
                && *out == address
                && ports[0]
                    .get("literal")
                    .is_some_and(|v| v.as_u64().is_some())
        }
        "addr.from-u64" => names == ["value"] && ins == [&u64_node] && *out == address,
        "addr.to-u64" => names == ["value"] && ins == [&address] && *out == u64_node,
        "mem.alloc" | "mem.alloc-uninit" => {
            let storage = operation["storage"].as_str().unwrap_or("");
            let repr = operation["representation"].as_str().unwrap_or("");
            let mut valid = identifier(&operation["region"])
                && matches!(storage, "stack" | "heap")
                && matches!(repr, "native" | "packed")
                && if storage == "stack" {
                    operation["capability"].is_null()
                } else {
                    identifier(&operation["capability"])
                };
            valid = valid
                && if op == "mem.alloc" {
                    names == ["value"]
                        && (reference(out) || pointer(out))
                        && ins == [&out["target"]]
                } else {
                    names.is_empty() && pointer(out)
                };
            valid = valid
                && if reference(out) {
                    out["region"] == operation["region"]
                        && out["access"] == "unique"
                        && repr == "native"
                } else {
                    pointer(out) && out["mutable"] == true
                };
            required = if pointer(out) || op == "mem.alloc-uninit" {
                unsafe_memory.clone()
            } else {
                memory.clone()
            };
            valid
        }
        "mem.free" => {
            required = if ins.first().is_some_and(|n| pointer(n)) {
                unsafe_memory.clone()
            } else {
                memory.clone()
            };
            names == ["value"]
                && ins.len() == 1
                && *out == unit
                && (reference(ins[0]) && ins[0]["access"] == "unique" || pointer(ins[0]))
        }
        "mem.static" => {
            if reference(out) && out["access"] == "unique" {
                required = memory.clone();
            }
            names.is_empty() && reference(out) && identifier(&operation["static"])
        }
        "ref.load" => {
            let valid = names == ["reference"]
                && ins.len() == 1
                && reference(ins[0])
                && *out == ins[0]["target"];
            if !valid || ins[0]["access"] != "shared" {
                required = memory.clone();
            }
            valid
        }
        "ref.store" => {
            required = memory.clone();
            names == ["reference", "value"]
                && ins.len() == 2
                && reference(ins[0])
                && ins[0]["access"] == "unique"
                && ins[0]["target"] == *ins[1]
                && *out == unit
        }
        "ref.end" => {
            required = memory.clone();
            names == ["reference"] && ins.len() == 1 && reference(ins[0]) && *out == unit
        }
        "ref.field" | "ref.case" => {
            if names != ["reference"] || ins.len() != 1 || !reference(ins[0]) || !reference(out) {
                false
            } else {
                let parent = ins[0];
                let node = &parent["target"];
                let selector = &operation["selector"];
                let target = match (op, node["kind"].as_str().unwrap_or("")) {
                    ("ref.field", "record") => node["fields"]
                        .as_array()
                        .unwrap()
                        .iter()
                        .find(|f| f["name"] == *selector)
                        .map(|f| &f["type"]),
                    ("ref.field", "tuple") => selector
                        .as_u64()
                        .and_then(|i| node["elements"].as_array().unwrap().get(i as usize)),
                    ("ref.case", "variant") => node["cases"]
                        .as_array()
                        .unwrap()
                        .iter()
                        .find(|c| c["name"] == *selector)
                        .map(|c| &c["type"]),
                    ("ref.case", "option") if selector == "none" => Some(&unit),
                    ("ref.case", "option") if selector == "some" => Some(&node["value"]),
                    ("ref.case", "result") if selector == "ok" || selector == "error" => {
                        Some(&node[selector.as_str().unwrap()])
                    }
                    _ => None,
                };
                if op == "ref.case" && parent["access"] == "unique" {
                    required = memory.clone();
                }
                target.is_some_and(|t| same_reference(parent, out, t))
            }
        }
        "ref.index" => {
            let mut valid = names == ["index", "reference"]
                && ins.len() == 2
                && *ins[0] == u64_node
                && reference(ins[1])
                && ins[1]["target"]["kind"] == "array";
            if valid {
                let array = &ins[1]["target"];
                valid = same_reference(ins[1], out, &array["element"]);
                if let Some(index) = ports[0].get("literal").and_then(Value::as_u64)
                    && index >= array["length"].as_u64().unwrap()
                {
                    valid = false;
                }
            }
            valid
        }
        "ref.reborrow" => {
            required = memory.clone();
            names == ["reference"]
                && ins.len() == 1
                && reference(ins[0])
                && reference(out)
                && ins[0]["region"] == out["region"]
                && ins[0]["target"] == out["target"]
                && (ins[0]["access"] == "unique" || out["access"] == "shared")
        }
        "ref.to-raw" => {
            required = unsafe_memory.clone();
            names == ["reference"]
                && ins.len() == 1
                && reference(ins[0])
                && pointer(out)
                && out["target"] == ins[0]["target"]
                && (out["mutable"] != true || ins[0]["access"] == "unique")
        }
        "ptr.to-reference" => {
            required = unsafe_memory.clone();
            names == ["pointer"]
                && ins.len() == 1
                && pointer(ins[0])
                && reference(out)
                && out["target"] == ins[0]["target"]
                && (out["access"] == "shared" || ins[0]["mutable"] == true)
        }
        "ptr.null" => names.is_empty() && pointer(out),
        "ptr.borrow" => {
            names == ["pointer"] && ins.len() == 1 && pointer(ins[0]) && *out == *ins[0]
        }
        "ptr.load" | "ptr.store" => {
            required = unsafe_memory.clone();
            let load = op == "ptr.load";
            names
                == if load {
                    vec!["pointer"]
                } else {
                    vec!["pointer", "value"]
                }
                && ins.len() == if load { 1 } else { 2 }
                && pointer(ins[0])
                && if load {
                    *out == ins[0]["target"]
                } else {
                    ins[0]["mutable"] == true && *out == unit && *ins[1] == ins[0]["target"]
                }
        }
        "ptr.cast" => {
            required = unsafe_memory.clone();
            names == ["pointer"]
                && ins.len() == 1
                && pointer(ins[0])
                && pointer(out)
                && ins[0]["address_space"] == out["address_space"]
                && (out["mutable"] != true || ins[0]["mutable"] == true)
        }
        "ptr.with-address" => {
            required = unsafe_memory.clone();
            names == ["address", "pointer"]
                && ins.len() == 2
                && *ins[0] == address
                && pointer(ins[1])
                && *out == *ins[1]
        }
        "ptr.from-address" => {
            required = unsafe_memory.clone();
            names == ["address"] && ins == [&address] && pointer(out)
        }
        "ptr.address" => {
            names == ["pointer"] && ins.len() == 1 && pointer(ins[0]) && *out == address
        }
        "slice.from-array" => {
            names == ["length", "reference", "start"]
                && ins.len() == 3
                && *ins[0] == u64_node
                && *ins[2] == u64_node
                && reference(ins[1])
                && ins[1]["target"]["kind"] == "array"
                && *out == json!({"kind":"slice","element":ins[1]["target"]["element"]})
        }
        "slice.index" => {
            required = memory.clone();
            names == ["index", "slice"]
                && ins.len() == 2
                && *ins[0] == u64_node
                && ins[1]["kind"] == "slice"
                && reference(out)
                && out["target"] == ins[1]["element"]
        }
        "slice.length" => {
            names == ["slice"] && ins.len() == 1 && ins[0]["kind"] == "slice" && *out == u64_node
        }
        "unsafe.begin" | "unsafe.end" => {
            required = unsafe_memory.clone();
            let mut valid = names.is_empty() && *out == unit;
            if op == "unsafe.begin" {
                let ops = operation["operations"].as_array();
                let obligations = operation["obligations"].as_array();
                valid = valid
                    && ops.is_some_and(|ops| {
                        !ops.is_empty()
                            && ops.len() <= 5
                            && ops.iter().all(|o| {
                                o.as_str().is_some_and(|o| {
                                    crate::MEMORY_UNSAFE_OPERATIONS_0_3.contains(&o)
                                })
                            })
                            && ops.windows(2).all(|w| w[0].as_str() < w[1].as_str())
                    });
                valid = valid
                    && obligations.is_some_and(|o| {
                        !o.is_empty()
                            && o.len() <= 16
                            && o.iter().all(|v| {
                                v.as_str()
                                    .is_some_and(|s| !s.is_empty() && s.chars().count() <= 256)
                            })
                    });
            }
            valid
        }
        "call.memory" => {
            let callee = operation["callee"].as_str().unwrap_or("");
            let declaration = interface["functions"]
                .as_array()
                .unwrap()
                .iter()
                .find(|f| f["name"] == callee);
            if let Some(declaration) = declaration {
                let signature = &descriptors[declaration["type_sha256"].as_str().unwrap()];
                required = signature["effects"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|v| v.as_str().unwrap().to_owned())
                    .collect();
                let params = signature["parameters"].as_array().unwrap();
                let expected_names = (0..params.len())
                    .map(|i| format!("arg{i:04}"))
                    .collect::<Vec<_>>();
                matches!(operation["ownership"].as_str(), Some("borrow" | "move"))
                    && callee != function
                    && signature["abi"] == "ailig"
                    && !required.is_empty()
                    && names == expected_names
                    && ins.iter().copied().eq(params.iter())
                    && *out == signature["result"]
            } else {
                false
            }
        }
        _ => false,
    };
    let profile = interface["profile"].as_str().unwrap();
    if required.iter().any(|s| s == "memory.unsafe")
        && !matches!(profile, "systems" | "freestanding")
        || profile == "pure" && !required.is_empty()
    {
        return Ok(false);
    }
    let caller = interface["functions"]
        .as_array()
        .unwrap()
        .iter()
        .find(|f| f["name"] == function)
        .ok_or("unknown memory function")?;
    let effects = &descriptors[caller["type_sha256"].as_str().unwrap()]["effects"];
    Ok(valid
        && operation["effects"] == json!(required)
        && required
            .iter()
            .all(|e| effects.as_array().unwrap().contains(&json!(e))))
}
