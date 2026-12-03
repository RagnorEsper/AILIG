use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value, json};

use crate::{Result, canonical_hash, validate_structured_function_body_0_3};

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

fn exact(object: &Map<String, Value>, expected: &[&str], path: &str) -> Result<()> {
    let actual = object.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let expected = expected.iter().copied().collect::<BTreeSet<_>>();
    if actual != expected {
        return Err(format!("{path}: members differ from contract"));
    }
    Ok(())
}

pub(crate) fn add_cost(a: u64, b: u64) -> Result<u64> {
    a.checked_add(b)
        .ok_or_else(|| "requirements exceed u64".into())
}
pub(crate) fn width_at(widths: &BTreeMap<String, u64>, identity: &str) -> Result<u64> {
    widths
        .get(identity)
        .copied()
        .ok_or_else(|| "semantic width unsupported or exceeds u64".into())
}
pub(crate) fn parameter_width(parameters: &[Value], widths: &BTreeMap<String, u64>) -> Result<u64> {
    parameters.iter().try_fold(0u64, |sum, p| {
        add_cost(sum, width_at(widths, p["type_sha256"].as_str().unwrap())?)
    })
}

pub fn semantic_runtime_width_0_3(node: &Value) -> Option<u64> {
    if matches!(node["kind"].as_str(), Some("graph" | "graph-ref")) {
        return crate::recursive_graph_0_4::width(node);
    }
    match node["name"].as_str().unwrap_or("") {
        "bool" => Some(1),
        "f32" => Some(4),
        "f64" => Some(8),
        "char" => Some(4),
        name if node["kind"] == "primitive" => {
            crate::typed_function_body_0_3::integer_width_bytes(name)
        }
        _ if node["kind"] == "bytes" => node["max_bytes"].as_u64(),
        _ if node["kind"] == "string" => node["max_utf8_bytes"].as_u64(),
        _ if node["kind"] == "array" => {
            semantic_runtime_width_0_3(&node["element"])?.checked_mul(node["length"].as_u64()?)
        }
        _ if node["kind"] == "record" => node["fields"]
            .as_array()?
            .iter()
            .try_fold(0_u64, |total, field| {
                total.checked_add(semantic_runtime_width_0_3(&field["type"])?)
            }),
        _ if node["kind"] == "tuple" => node["elements"]
            .as_array()?
            .iter()
            .try_fold(0_u64, |total, element| {
                total.checked_add(semantic_runtime_width_0_3(element)?)
            }),
        _ if node["kind"] == "variant" => node["cases"]
            .as_array()?
            .iter()
            .map(|case| semantic_runtime_width_0_3(&case["type"]))
            .collect::<Option<Vec<_>>>()?
            .into_iter()
            .max()?
            .checked_add(1),
        _ if node["kind"] == "option" => semantic_runtime_width_0_3(&node["value"])?.checked_add(1),
        _ if node["kind"] == "result" => semantic_runtime_width_0_3(&node["ok"])?
            .max(semantic_runtime_width_0_3(&node["error"])?)
            .checked_add(1),
        _ => None,
    }
}

pub fn validate_structured_linked_module_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "interface",
            "bodies",
            "entrypoints",
            "read_only",
            "linked_sha256",
        ],
        "$",
    )?;
    if root["schema"] != "ailig.structured-linked-module/0.3" || root["read_only"] != true {
        return Err("$.schema: unsupported structured linked module".into());
    }
    if root["interface"]["schema"] == "ailig.typed-module-interface/0.3" {
        crate::typed_module_0_2::validate_typed_module_interface_0_3(&root["interface"])?;
    } else {
        crate::typed_module_0_2::validate_typed_module_interface(&root["interface"])?;
    }
    let raw_bodies = array(&root["bodies"], "$.bodies")?;
    if raw_bodies.is_empty() {
        return Err("$.bodies: must be a nonempty array".into());
    }
    let mut bodies = BTreeMap::new();
    let mut order = Vec::new();
    for (index, body) in raw_bodies.iter().enumerate() {
        validate_structured_function_body_0_3(body)?;
        let name = body["function"]
            .as_str()
            .ok_or_else(|| format!("$.bodies[{index}].function: must be a string"))?
            .to_owned();
        if body["interface"] != root["interface"] || bodies.insert(name.clone(), body).is_some() {
            return Err(format!(
                "$.bodies[{index}]: duplicate body or interface mismatch"
            ));
        }
        order.push(name);
    }
    let functions = array(&root["interface"]["functions"], "$.interface.functions")?;
    let declarations = functions
        .iter()
        .map(|function| function["name"].as_str().unwrap().to_owned())
        .collect::<Vec<_>>();
    if order != declarations {
        return Err("$.bodies: bodies must cover declarations in canonical order".into());
    }
    let exports = functions
        .iter()
        .filter(|function| function["export"] == true)
        .map(|function| function["name"].as_str().unwrap().to_owned())
        .collect::<BTreeSet<_>>();
    let entrypoints = array(&root["entrypoints"], "$.entrypoints")?;
    let names = entrypoints
        .iter()
        .map(|entrypoint| {
            entrypoint
                .as_str()
                .map(str::to_owned)
                .ok_or("$.entrypoints: names must be strings".into())
        })
        .collect::<Result<Vec<String>>>()?;
    let canonical = names.iter().cloned().collect::<BTreeSet<_>>();
    if names.is_empty()
        || names != canonical.iter().cloned().collect::<Vec<_>>()
        || names.iter().any(|name| !exports.contains(name))
    {
        return Err("$.entrypoints: invalid structured entrypoints".into());
    }
    let mut edges = declarations
        .iter()
        .map(|name| (name.clone(), BTreeSet::<String>::new()))
        .collect::<BTreeMap<_, _>>();
    for (name, body) in &bodies {
        for block in array(&body["blocks"], "$.blocks")? {
            for operation in array(&block["operations"], "$.operations")? {
                if operation["op"] == "call.table" {
                    for target in crate::indirect_call_0_4::targets(operation)? {
                        if !bodies.contains_key(target) {
                            return Err("call target body is missing".into());
                        }
                        edges.get_mut(name).unwrap().insert(target.to_owned());
                    }
                }
                if operation["op"] == "call.pure" {
                    let callee = operation["callee"]
                        .as_str()
                        .ok_or("$.callee: must be a string")?;
                    if !bodies.contains_key(callee) {
                        return Err(format!("$.bodies.{name}: call target body is missing"));
                    }
                    edges.get_mut(name).unwrap().insert(callee.to_owned());
                }
            }
        }
    }
    // Bottom-up admission avoids recursive validation of attacker-supplied DAGs.
    let mut parents = edges
        .keys()
        .map(|n| (n.clone(), Vec::<String>::new()))
        .collect::<BTreeMap<_, _>>();
    let mut remaining = edges
        .iter()
        .map(|(n, c)| (n.clone(), c.len()))
        .collect::<BTreeMap<_, _>>();
    let mut depths = edges
        .keys()
        .map(|n| (n.clone(), 1u64))
        .collect::<BTreeMap<_, _>>();
    for (parent, children) in &edges {
        for child in children {
            parents.get_mut(child).unwrap().push(parent.clone());
        }
    }
    let mut ready = edges
        .keys()
        .filter(|n| remaining[*n] == 0)
        .cloned()
        .collect::<BTreeSet<_>>();
    let mut visited = 0;
    while let Some(child) = ready.pop_first() {
        visited += 1;
        let depth = depths[&child];
        if depth > 64 {
            return Err("$.bodies: reference interpreter call depth exceeds 64".into());
        }
        for parent in &parents[&child] {
            let parent_depth = depths.get_mut(parent).unwrap();
            *parent_depth = (*parent_depth).max(depth + 1);
            let pending = remaining.get_mut(parent).unwrap();
            *pending -= 1;
            if *pending == 0 {
                ready.insert(parent.clone());
            }
        }
    }
    if visited != edges.len() {
        return Err("$.bodies: structured call graph must be acyclic".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("linked_sha256");
    if root["linked_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.linked_sha256: structured linked identity mismatch".into());
    }
    Ok(())
}

pub fn build_structured_linked_execution_requirements_0_3(linked: &Value) -> Result<Value> {
    validate_structured_linked_module_0_3(linked)?;
    let bodies = array(&linked["bodies"], "$.bodies")?
        .iter()
        .map(|body| (body["function"].as_str().unwrap().to_owned(), body))
        .collect::<BTreeMap<_, _>>();
    let widths = array(&linked["interface"]["types"], "$.interface.types")?
        .iter()
        .filter_map(|descriptor| {
            let width = semantic_runtime_width_0_3(&descriptor["type"])?;
            Some((
                descriptor["type_sha256"].as_str().unwrap().to_owned(),
                width,
            ))
        })
        .collect::<BTreeMap<String, u64>>();

    // depth, operations, trace, argument bytes, peak live bytes
    fn function_cost(
        name: &str,
        bodies: &BTreeMap<String, &Value>,
        widths: &BTreeMap<String, u64>,
        memo: &mut BTreeMap<String, (u64, u64, u64, u64, u64)>,
    ) -> Result<(u64, u64, u64, u64, u64)> {
        if let Some(cost) = memo.get(name) {
            return Ok(*cost);
        }
        let body = bodies[name];
        let blocks = array(&body["blocks"], "$.blocks")?
            .iter()
            .map(|block| (block["name"].as_str().unwrap().to_owned(), block))
            .collect::<BTreeMap<_, _>>();
        fn block_cost(
            name: &str,
            blocks: &BTreeMap<String, &Value>,
            bodies: &BTreeMap<String, &Value>,
            widths: &BTreeMap<String, u64>,
            function_memo: &mut BTreeMap<String, (u64, u64, u64, u64, u64)>,
            block_memo: &mut BTreeMap<String, (u64, u64, u64, u64)>,
        ) -> Result<(u64, u64, u64, u64)> {
            if let Some(cost) = block_memo.get(name) {
                return Ok(*cost);
            }
            let block = blocks[name];
            let mut depth = 1;
            let mut operations = 0;
            let mut trace = 0;
            let mut live = parameter_width(array(&block["parameters"], "$.parameters")?, widths)?;
            let mut peak = live;
            for operation in array(&block["operations"], "$.operations")? {
                operations = add_cost(operations, 1)?;
                trace = add_cost(trace, 1)?;
                if operation["op"] == "call.table" {
                    let mut child = (0, 0, 0, 0, 0);
                    for target in crate::indirect_call_0_4::targets(operation)? {
                        let c = function_cost(target, bodies, widths, function_memo)?;
                        child = (
                            child.0.max(c.0),
                            child.1.max(c.1),
                            child.2.max(c.2),
                            child.3.max(c.3),
                            child.4.max(c.4),
                        );
                    }
                    depth = depth.max(add_cost(1, child.0)?);
                    operations = add_cost(operations, child.1)?;
                    trace = add_cost(trace, child.2)?;
                    peak = peak.max(add_cost(live, child.4)?);
                }
                if operation["op"] == "call.pure" {
                    let child = function_cost(
                        operation["callee"].as_str().unwrap(),
                        bodies,
                        widths,
                        function_memo,
                    )?;
                    depth = depth.max(add_cost(1, child.0)?);
                    operations = add_cost(operations, child.1)?;
                    trace = add_cost(trace, child.2)?;
                    peak = peak.max(add_cost(live, child.4)?);
                }
                for output in array(&operation["outputs"], "$.outputs")? {
                    live = add_cost(
                        live,
                        width_at(widths, output["type_sha256"].as_str().unwrap())?,
                    )?;
                    peak = peak.max(live);
                }
            }
            let terminator = &block["terminator"];
            let downstream = match terminator["kind"].as_str().unwrap() {
                "return" => (1, 0, 0, 0),
                "jump" => block_cost(
                    terminator["target"].as_str().unwrap(),
                    blocks,
                    bodies,
                    widths,
                    function_memo,
                    block_memo,
                )?,
                _ => {
                    let yes = block_cost(
                        terminator["true_target"].as_str().unwrap(),
                        blocks,
                        bodies,
                        widths,
                        function_memo,
                        block_memo,
                    )?;
                    let no = block_cost(
                        terminator["false_target"].as_str().unwrap(),
                        blocks,
                        bodies,
                        widths,
                        function_memo,
                        block_memo,
                    )?;
                    (
                        yes.0.max(no.0),
                        yes.1.max(no.1),
                        yes.2.max(no.2),
                        yes.3.max(no.3),
                    )
                }
            };
            let cost = (
                depth.max(downstream.0),
                add_cost(operations, downstream.1)?,
                add_cost(add_cost(trace, 1)?, downstream.2)?,
                peak.max(downstream.3),
            );
            block_memo.insert(name.to_owned(), cost);
            Ok(cost)
        }
        let mut block_memo = BTreeMap::new();
        for block in crate::graph_order_0_4::blocks(body)? {
            block_cost(&block, &blocks, bodies, widths, memo, &mut block_memo)?;
        }
        let (depth, operations, trace, peak) = block_memo[body["entry_block"].as_str().unwrap()];
        let arguments = parameter_width(
            array(
                &blocks[body["entry_block"].as_str().unwrap()]["parameters"],
                "$.parameters",
            )?,
            widths,
        )?;
        let cost = (depth, operations, trace, arguments, peak);
        memo.insert(name.to_owned(), cost);
        Ok(cost)
    }

    let mut memo = BTreeMap::new();
    for name in
        crate::graph_order_0_4::functions(&bodies, array(&linked["entrypoints"], "$.entrypoints")?)?
    {
        function_cost(&name, &bodies, &widths, &mut memo)?;
    }
    let mut entrypoints = Vec::new();
    for entrypoint in array(&linked["entrypoints"], "$.entrypoints")? {
        let name = entrypoint.as_str().unwrap();
        let cost = function_cost(name, &bodies, &widths, &mut memo)?;
        entrypoints.push(json!({
            "name": name,
            "call_depth": cost.0,
            "max_operations": cost.1,
            "max_trace_entries": cost.2,
            "argument_bytes": cost.3,
            "peak_live_value_bytes": cost.4
        }));
    }
    let mut requirements = json!({
        "schema": "ailig.structured-linked-execution-requirements/0.3",
        "linked_sha256": linked["linked_sha256"],
        "entrypoints": entrypoints,
        "read_only": true
    });
    requirements["requirements_sha256"] = Value::String(canonical_hash(&requirements)?);
    Ok(requirements)
}

#[derive(Clone, Copy)]
struct LinkedLimits {
    depth: u64,
    operations: u64,
    trace: u64,
    live: u64,
}

pub fn validate_structured_linked_execution_limits_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "max_call_depth",
            "max_operations",
            "max_trace_entries",
            "max_argument_bytes",
            "max_live_value_bytes",
            "read_only",
            "limits_sha256",
        ],
        "$",
    )?;
    if root["schema"] != "ailig.structured-linked-execution-limits/0.3" || root["read_only"] != true
    {
        return Err("$.schema: unsupported structured linked limits".into());
    }
    for member in [
        "max_call_depth",
        "max_operations",
        "max_trace_entries",
        "max_argument_bytes",
        "max_live_value_bytes",
    ] {
        if root[member]
            .as_u64()
            .is_none_or(|limit| limit > 1_000_000_000)
        {
            return Err(format!("$.{member}: limit outside supported range"));
        }
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("limits_sha256");
    if root["limits_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.limits_sha256: structured linked limits identity mismatch".into());
    }
    Ok(())
}

struct LinkedExecutor<'a> {
    memory_context: Option<crate::memory_execution_0_4::Execution>,
    bodies: BTreeMap<String, &'a Value>,
    descriptors: BTreeMap<String, &'a Value>,
    widths: BTreeMap<String, u64>,
    trace: Vec<Value>,
    operations: u64,
    trace_count: u64,
    live: u64,
    limits: LinkedLimits,
    input_overrides: &'a BTreeMap<String, Value>,
    operation_occurrences: BTreeMap<String, u64>,
}

impl LinkedExecutor<'_> {
    fn check(current: u64, maximum: u64, code: &str) -> Result<()> {
        if current > maximum {
            return Err(format!("resource:{code}"));
        }
        Ok(())
    }

    fn scalar(&self, identity: &str, value: &Value, path: &str) -> Result<()> {
        let node = self.descriptors[identity];
        if matches!(node["kind"].as_str(), Some("graph" | "graph-ref")) {
            return crate::recursive_graph_0_4::validate_value(value, node);
        }
        let name = node["name"].as_str().unwrap_or("");
        let valid = match name {
            "bool" => value.is_boolean(),
            "f32" | "f64" => crate::float_bounded_0_4::validate_value(value, node).is_ok(),
            "char" => crate::typed_function_body_0_3::bounded_literal(value, node, path).is_ok(),
            _ if crate::typed_function_body_0_3::integer_width_bytes(name).is_some() => {
                crate::typed_function_body_0_3::bounded_literal(value, node, path).is_ok()
            }
            _ if matches!(node["kind"].as_str(), Some("bytes" | "string")) => {
                crate::typed_function_body_0_3::bounded_literal(value, node, path).is_ok()
            }
            _ if matches!(
                node["kind"].as_str(),
                Some("array" | "record" | "tuple" | "variant" | "option" | "result")
            ) =>
            {
                crate::validate_typed_runtime_value_0_3(value, node).is_ok()
            }
            _ => false,
        };
        if !valid {
            return Err(format!("{path}: value differs from {name}"));
        }
        Ok(())
    }

    fn checked_value(&mut self, identity: &str, value: &Value, path: &str) -> Result<Value> {
        if let Some(context) = self.memory_context.as_mut() {
            context.scalar(self.descriptors[identity], value)
        } else {
            self.scalar(identity, value, path)?;
            Ok(value.clone())
        }
    }
    fn push_trace(&mut self, value: Value) -> Result<()> {
        if let Some(context) = self.memory_context.as_mut() {
            context.trace_event(&value)?;
        }
        self.trace.push(value);
        self.trace_count += 1;
        Self::check(self.trace_count, self.limits.trace, "trace_budget_exceeded")
    }

    fn run(
        &mut self,
        function: &str,
        arguments: &[Value],
        depth: u64,
        ownership: &str,
    ) -> Result<Value> {
        Self::check(depth, self.limits.depth, "call_depth_exceeded")?;
        let body = self.bodies[function];
        let blocks = array(&body["blocks"], "$.blocks")?
            .iter()
            .map(|block| (block["name"].as_str().unwrap().to_owned(), block))
            .collect::<BTreeMap<_, _>>();
        let mut current = blocks[body["entry_block"].as_str().unwrap()];
        let entry_parameters = array(&current["parameters"], "$.parameters")?;
        if arguments.len() != entry_parameters.len() {
            return Err("$.arguments: argument count mismatch".into());
        }
        let mut values = Vec::new();
        for (index, (argument, parameter)) in arguments.iter().zip(entry_parameters).enumerate() {
            let expected = ["type_sha256", "value"]
                .into_iter()
                .collect::<BTreeSet<_>>();
            if argument.as_object().is_none_or(|object| {
                object.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected
            }) || argument["type_sha256"] != parameter["type_sha256"]
            {
                return Err(format!("$.arguments[{index}]: argument type mismatch"));
            }
            let identity = argument["type_sha256"].as_str().unwrap();
            let value = self.checked_value(
                identity,
                &argument["value"],
                &format!("$.arguments[{index}].value"),
            )?;
            values.push(value);
        }
        if let Some(context) = self.memory_context.as_mut() {
            let checked = arguments
                .iter()
                .zip(&values)
                .map(|(a, v)| json!({"type_sha256":a["type_sha256"],"value":v}))
                .collect::<Vec<_>>();
            values = context
                .begin_call(&checked, ownership)?
                .iter()
                .map(|a| a["value"].clone())
                .collect();
        }
        let mut frame_live = parameter_width(entry_parameters, &self.widths)?;
        self.live = add_cost(self.live, frame_live)?;
        Self::check(self.live, self.limits.live, "live_value_bytes_exceeded")?;
        loop {
            let parameters = array(&current["parameters"], "$.parameters")?;
            let mut available = parameters
                .iter()
                .zip(&values)
                .map(|(parameter, value)| {
                    (
                        format!("param:{}", parameter["name"].as_str().unwrap()),
                        value.clone(),
                    )
                })
                .collect::<BTreeMap<_, _>>();
            for operation in array(&current["operations"], "$.operations")? {
                let operation_key = format!(
                    "{}\u{0}{}\u{0}{}",
                    function,
                    current["name"].as_str().unwrap(),
                    operation["id"].as_str().unwrap(),
                );
                let occurrence = *self.operation_occurrences.get(&operation_key).unwrap_or(&0);
                self.operation_occurrences
                    .insert(operation_key, occurrence + 1);
                self.operations += 1;
                Self::check(
                    self.operations,
                    self.limits.operations,
                    "operation_budget_exceeded",
                )?;
                let mut resolved = array(&operation["inputs"], "$.inputs")?
                    .iter()
                    .map(|port| {
                        let key = format!(
                            "{}\u{0}{}\u{0}{}\u{0}{}",
                            function,
                            current["name"].as_str().unwrap(),
                            operation["id"].as_str().unwrap(),
                            port["name"].as_str().unwrap()
                        );
                        let occurrence_key = format!("{key}\u{0}{occurrence}");
                        if let Some(value) = self.input_overrides.get(&occurrence_key) {
                            return value.clone();
                        }
                        if let Some(value) = self.input_overrides.get(&key) {
                            return value.clone();
                        }
                        port.get("source")
                            .map(|source| available[source.as_str().unwrap()].clone())
                            .unwrap_or_else(|| port["literal"].clone())
                    })
                    .collect::<Vec<_>>();
                if self.memory_context.is_some() {
                    for (port, value) in array(&operation["inputs"], "$.inputs")?
                        .iter()
                        .zip(&mut resolved)
                    {
                        let id = port["type_sha256"].as_str().unwrap();
                        if port.get("literal").is_some() {
                            *value = self
                                .memory_context
                                .as_mut()
                                .unwrap()
                                .literal(self.descriptors[id], value)?;
                        }
                        *value = self.checked_value(id, value, "$.operation.input")?;
                    }
                }
                let opcode = operation["op"].as_str().unwrap();
                let named = operation["inputs"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .enumerate()
                    .map(|(index, port)| (port["name"].as_str().unwrap(), resolved[index].clone()))
                    .collect::<BTreeMap<_, _>>();
                let produced = match opcode {
                    op if self.memory_context.is_some()
                        && crate::memory_operations_0_4::OPERATIONS.contains(&op)
                        && op != "call.memory" =>
                    {
                        self.memory_context
                            .as_mut()
                            .unwrap()
                            .operation(operation, &named)?
                    }
                    op if crate::recursive_graph_0_4::OPS.contains(&op) => {
                        let port = if op == "graph.empty" {
                            &operation["outputs"][0]
                        } else {
                            &operation["inputs"][0]
                        };
                        crate::recursive_graph_0_4::execute(
                            op,
                            &named,
                            self.descriptors[port["type_sha256"].as_str().unwrap()],
                        )?
                    }
                    op if crate::systems_integer_0_4::types(op).is_some() => {
                        crate::systems_integer_0_4::execute(op, &named)?
                    }
                    op if crate::float_bounded_0_4::parts(op).is_some() => {
                        crate::float_bounded_0_4::execute(op, &named)?
                    }
                    op if crate::float_bounded_0_4::constant(op) => resolved[0].clone(),
                    "call.pure" | "call.table" | "call.memory" => {
                        let callee = if opcode != "call.table" {
                            operation["callee"].as_str().unwrap()
                        } else {
                            crate::indirect_call_0_4::choose(operation, &named["selector"])?
                        };
                        let callee_body = self.bodies[callee];
                        let callee_blocks = array(&callee_body["blocks"], "$.blocks")?
                            .iter()
                            .map(|block| (block["name"].as_str().unwrap(), block))
                            .collect::<BTreeMap<_, _>>();
                        let callee_parameters = array(
                            &callee_blocks[callee_body["entry_block"].as_str().unwrap()]["parameters"],
                            "$.parameters",
                        )?;
                        let nested = callee_parameters
                            .iter()
                            .zip(&resolved)
                            .map(|(parameter, value)| {
                                json!({"type_sha256": parameter["type_sha256"], "value": value})
                            })
                            .collect::<Vec<_>>();
                        self.run(
                            callee,
                            &nested,
                            depth + 1,
                            operation
                                .get("ownership")
                                .and_then(Value::as_str)
                                .unwrap_or("borrow"),
                        )?["value"]
                            .clone()
                    }
                    "const.int" | "const.bool" | "const.bytes" | "const.string" | "const.char" => {
                        resolved[0].clone()
                    }
                    _ if crate::typed_function_body_0_3::integer_constant_opcode(opcode) => {
                        resolved[0].clone()
                    }
                    "arith.add" => Value::from(
                        resolved[0]
                            .as_i64()
                            .unwrap()
                            .checked_add(resolved[1].as_i64().unwrap())
                            .ok_or("checked integer overflow")?,
                    ),
                    "arith.sub" => Value::from(
                        resolved[0]
                            .as_i64()
                            .unwrap()
                            .checked_sub(resolved[1].as_i64().unwrap())
                            .ok_or("checked integer overflow")?,
                    ),
                    "arith.mul" => Value::from(
                        resolved[0]
                            .as_i64()
                            .unwrap()
                            .checked_mul(resolved[1].as_i64().unwrap())
                            .ok_or("checked integer overflow")?,
                    ),
                    "cmp.eq" => Value::Bool(resolved[0] == resolved[1]),
                    "cmp.lt" => {
                        Value::Bool(resolved[0].as_i64().unwrap() < resolved[1].as_i64().unwrap())
                    }
                    "value.select" => {
                        if resolved[0].as_bool().unwrap() {
                            resolved[2].clone()
                        } else {
                            resolved[1].clone()
                        }
                    }
                    "bytes.length" => Value::from(
                        crate::bounded_executor_0_3::decode(&named["value"])?.len() as u64,
                    ),
                    "string.byte-length" => {
                        Value::from(named["value"].as_str().ok_or("string required")?.len() as u64)
                    }
                    "bytes.eq" | "string.eq" => Value::Bool(named["left"] == named["right"]),
                    "bytes.concat" => {
                        let mut joined = crate::bounded_executor_0_3::decode(&named["left"])?;
                        joined.extend(crate::bounded_executor_0_3::decode(&named["right"])?);
                        json!({"bytes":crate::bounded_executor_0_3::encode_base64url(&joined)})
                    }
                    "string.concat" => Value::String(format!(
                        "{}{}",
                        named["left"].as_str().ok_or("string required")?,
                        named["right"].as_str().ok_or("string required")?
                    )),
                    _ if crate::typed_function_body_0_3::char_comparison_opcode(opcode) => {
                        Value::Bool(crate::compare_char_0_3(
                            opcode,
                            &named["left"],
                            &named["right"],
                            "$.execution",
                        )?)
                    }
                    "char.to-u32" => {
                        Value::from(crate::char_to_u32_0_3(&named["value"], "$.execution")?)
                    }
                    "char.from-u32" => crate::char_from_u32_0_3(&named["value"], "$.execution")?,
                    _ if crate::typed_function_body_0_3::integer_arithmetic_opcode(opcode)
                        || crate::typed_function_body_0_3::integer_comparison_opcode(opcode) =>
                    {
                        crate::typed_function_body_0_3::execute_integer_binary(
                            opcode,
                            &named["left"],
                            &named["right"],
                        )?
                    }
                    "bool.not" => Value::Bool(!named["value"].as_bool().unwrap()),
                    "bool.and" => Value::Bool(
                        named["left"].as_bool().unwrap() && named["right"].as_bool().unwrap(),
                    ),
                    "bool.or" => Value::Bool(
                        named["left"].as_bool().unwrap() || named["right"].as_bool().unwrap(),
                    ),
                    "array.make" => Value::Array(resolved.clone()),
                    "array.get" => {
                        let index = operation["selector"]
                            .as_u64()
                            .and_then(|value| usize::try_from(value).ok())
                            .ok_or("array selector required")?;
                        named["value"]
                            .as_array()
                            .and_then(|value| value.get(index))
                            .cloned()
                            .ok_or("array selector out of range")?
                    }
                    "record.make" => {
                        let mut value = Map::new();
                        for (port, item) in operation["inputs"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .zip(&resolved)
                        {
                            value.insert(port["name"].as_str().unwrap().to_owned(), item.clone());
                        }
                        Value::Object(value)
                    }
                    "record.get" => {
                        let field = operation["selector"]
                            .as_str()
                            .ok_or("record selector required")?;
                        named["value"]
                            .as_object()
                            .and_then(|value| value.get(field))
                            .cloned()
                            .ok_or("record field is absent")?
                    }
                    "tuple.make" => Value::Array(resolved.clone()),
                    "tuple.get" => {
                        let index = operation["selector"]
                            .as_u64()
                            .and_then(|value| usize::try_from(value).ok())
                            .ok_or("tuple selector required")?;
                        named["value"]
                            .as_array()
                            .and_then(|value| value.get(index))
                            .cloned()
                            .ok_or("tuple selector out of range")?
                    }
                    "variant.make" => json!({
                        "case": operation["selector"],
                        "value": named["payload"]
                    }),
                    "variant.is-case" => {
                        Value::Bool(named["value"]["case"] == operation["selector"])
                    }
                    "variant.case-value" => {
                        if named["value"]["case"] != operation["selector"] {
                            return Err(format!(
                                "Variant case is not {}",
                                operation["selector"].as_str().unwrap_or("<invalid>")
                            ));
                        }
                        named["value"]["value"].clone()
                    }
                    "option.none" => json!({"case":"none"}),
                    "option.some" => json!({
                        "case":"some",
                        "value":named["payload"]
                    }),
                    "option.is-some" => Value::Bool(named["value"]["case"] == "some"),
                    "option.some-value" => {
                        if named["value"]["case"] != "some" {
                            return Err("Option case is not some".into());
                        }
                        named["value"]["value"].clone()
                    }
                    "result.ok" => json!({"case":"ok","value":named["payload"]}),
                    "result.error" => json!({"case":"error","value":named["payload"]}),
                    "result.is-ok" => Value::Bool(named["value"]["case"] == "ok"),
                    "result.ok-value" | "result.error-value" => {
                        let expected = if opcode == "result.ok-value" {
                            "ok"
                        } else {
                            "error"
                        };
                        if named["value"]["case"] != expected {
                            return Err(format!("Result case is not {expected}"));
                        }
                        named["value"]["value"].clone()
                    }
                    _ => return Err(format!("unsupported structured opcode {opcode}")),
                };
                let output = &operation["outputs"][0];
                let identity = output["type_sha256"].as_str().unwrap();
                let produced = self.checked_value(identity, &produced, "$.operation.result")?;
                available.insert(
                    format!(
                        "{}:{}",
                        operation["id"].as_str().unwrap(),
                        output["name"].as_str().unwrap()
                    ),
                    produced.clone(),
                );
                let output_bytes = width_at(&self.widths, identity)?;
                frame_live = add_cost(frame_live, output_bytes)?;
                self.live = add_cost(self.live, output_bytes)?;
                Self::check(self.live, self.limits.live, "live_value_bytes_exceeded")?;
                self.push_trace(json!({
                    "function": function, "block": current["name"],
                    "operation": operation["id"], "occurrence": occurrence,
                    "op": operation["op"],
                    "output": output["name"], "type_sha256": output["type_sha256"],
                    "value": produced
                }))?;
            }
            let terminator = &current["terminator"];
            let kind = terminator["kind"].as_str().unwrap();
            if kind == "return" {
                let returned = &terminator["value"];
                let result = json!({
                    "type_sha256": returned["type_sha256"],
                    "value": available[returned["source"].as_str().unwrap()]
                });
                self.push_trace(json!({
                    "function": function, "block": current["name"],
                    "terminator": "return", "target": Value::Null
                }))?;
                if let Some(context) = self.memory_context.as_mut() {
                    context.end_call(&result)?;
                }
                self.live -= frame_live;
                return Ok(result);
            }
            let (target, edge) = if kind == "jump" {
                (
                    terminator["target"].as_str().unwrap(),
                    &terminator["arguments"],
                )
            } else if available[terminator["condition"]["source"].as_str().unwrap()] == true {
                (
                    terminator["true_target"].as_str().unwrap(),
                    &terminator["true_arguments"],
                )
            } else {
                (
                    terminator["false_target"].as_str().unwrap(),
                    &terminator["false_arguments"],
                )
            };
            self.push_trace(json!({
                "function": function, "block": current["name"],
                "terminator": kind, "target": target
            }))?;
            values = array(edge, "$.edge")?
                .iter()
                .map(|argument| available[argument["source"].as_str().unwrap()].clone())
                .collect();
            self.live -= frame_live;
            current = blocks[target];
            frame_live =
                parameter_width(array(&current["parameters"], "$.parameters")?, &self.widths)?;
            self.live = add_cost(self.live, frame_live)?;
            Self::check(self.live, self.limits.live, "live_value_bytes_exceeded")?;
        }
    }
}

pub fn execute_structured_linked_module_bounded_0_3(
    linked: &Value,
    entrypoint: &str,
    arguments: &[Value],
    limits: &Value,
) -> Result<Value> {
    execute_structured_linked_module_with_input_overrides_0_3(
        linked,
        entrypoint,
        arguments,
        limits,
        &BTreeMap::new(),
    )
}

pub fn execute_structured_linked_module_with_input_overrides_0_3(
    linked: &Value,
    entrypoint: &str,
    arguments: &[Value],
    limits: &Value,
    input_overrides: &BTreeMap<String, Value>,
) -> Result<Value> {
    execute_internal(linked, entrypoint, arguments, limits, input_overrides, None)
}

pub(crate) fn execute_memory(
    program: &Value,
    arguments: &[Value],
    context: crate::memory_execution_0_4::Execution,
) -> Result<Value> {
    execute_internal(
        &program["module"],
        program["entrypoint"].as_str().unwrap(),
        arguments,
        &program["limits"],
        &BTreeMap::new(),
        Some(context),
    )
}
fn execute_internal(
    linked: &Value,
    entrypoint: &str,
    arguments: &[Value],
    limits: &Value,
    input_overrides: &BTreeMap<String, Value>,
    memory_context: Option<crate::memory_execution_0_4::Execution>,
) -> Result<Value> {
    if memory_context.is_some() {
        crate::memory_cir_0_4::validate(linked)?;
    } else {
        validate_structured_linked_module_0_3(linked)?;
    }
    validate_structured_linked_execution_limits_0_3(limits)?;
    if !array(&linked["entrypoints"], "$.entrypoints")?
        .iter()
        .any(|candidate| candidate.as_str() == Some(entrypoint))
    {
        return Err("$.entrypoint: entrypoint is not exported".into());
    }
    let bodies = array(&linked["bodies"], "$.bodies")?
        .iter()
        .map(|body| (body["function"].as_str().unwrap().to_owned(), body))
        .collect::<BTreeMap<_, _>>();
    let descriptors = array(&linked["interface"]["types"], "$.types")?
        .iter()
        .map(|descriptor| {
            (
                descriptor["type_sha256"].as_str().unwrap().to_owned(),
                &descriptor["type"],
            )
        })
        .collect::<BTreeMap<_, _>>();
    let mut widths = BTreeMap::new();
    for (id, node) in &descriptors {
        if node["kind"] == "function" {
            continue;
        }
        if let Some(context) = memory_context.as_ref() {
            widths.insert(
                id.clone(),
                crate::memory_execution_0_4::runtime_width(node, context.bits / 8)?,
            );
        } else if let Some(width) = semantic_runtime_width_0_3(node) {
            widths.insert(id.clone(), width);
        }
    }
    let body = bodies[entrypoint];
    let blocks = array(&body["blocks"], "$.blocks")?
        .iter()
        .map(|block| (block["name"].as_str().unwrap(), block))
        .collect::<BTreeMap<_, _>>();
    let argument_bytes = parameter_width(
        array(
            &blocks[body["entry_block"].as_str().unwrap()]["parameters"],
            "$.parameters",
        )?,
        &widths,
    )?;
    if argument_bytes > limits["max_argument_bytes"].as_u64().unwrap() {
        return Err("resource:argument_bytes_exceeded".into());
    }
    let mut executor = LinkedExecutor {
        memory_context,
        bodies,
        descriptors,
        widths,
        trace: Vec::new(),
        operations: 0,
        trace_count: 0,
        live: 0,
        limits: LinkedLimits {
            depth: limits["max_call_depth"].as_u64().unwrap(),
            operations: limits["max_operations"].as_u64().unwrap(),
            trace: limits["max_trace_entries"].as_u64().unwrap(),
            live: limits["max_live_value_bytes"].as_u64().unwrap(),
        },
        input_overrides,
        operation_occurrences: BTreeMap::new(),
    };
    let result = executor.run(entrypoint, arguments, 1, "borrow")?;
    if let Some(context) = executor.memory_context.as_ref() {
        return context.finish(arguments, &result, &executor.trace);
    }
    let mut receipt = json!({
        "schema": "ailig.structured-linked-execution-receipt/0.3",
        "linked_sha256": linked["linked_sha256"], "entrypoint": entrypoint,
        "arguments": arguments, "result": result, "trace": executor.trace,
        "effects": [], "read_only": true
    });
    receipt["execution_sha256"] = Value::String(canonical_hash(&receipt)?);
    Ok(receipt)
}
