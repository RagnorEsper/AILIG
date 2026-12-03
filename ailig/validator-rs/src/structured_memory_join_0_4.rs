//! Static temporal-state proof across structured control-flow joins 0.4.
use crate::{Result, canonical_hash, validate_structured_memory_schedule_0_4};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet, VecDeque};

#[derive(Clone, Debug, PartialEq, Eq)]
struct RegionState {
    state: String,
    initialized: bool,
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct State {
    regions: BTreeMap<String, RegionState>,
    loans: BTreeMap<String, String>,
    occurrences: BTreeMap<String, u64>,
}
impl State {
    fn authority_eq(&self, other: &Self) -> bool {
        self.regions == other.regions && self.loans == other.loans
    }
    fn receipt(&self) -> Value {
        json!({
            "regions": self.regions.iter().map(|(name,member)|json!({"name":name,"state":member.state,"initialized":member.initialized})).collect::<Vec<_>>(),
            "loans": self.loans.iter().map(|(name,state)|json!({"name":name,"state":state})).collect::<Vec<_>>()
        })
    }
}

struct Analyzer<'a> {
    schedule: &'a Value,
    bodies: BTreeMap<String, Value>,
    regions: BTreeMap<String, Value>,
    loans: BTreeMap<String, Value>,
    placements: BTreeMap<String, Vec<(usize, Value)>>,
    joins: Vec<Value>,
    calls: Vec<Value>,
}
impl<'a> Analyzer<'a> {
    fn initial_state(&self) -> State {
        State {
            regions: self
                .regions
                .keys()
                .map(|name| {
                    (
                        name.clone(),
                        RegionState {
                            state: "absent".into(),
                            initialized: false,
                        },
                    )
                })
                .collect(),
            loans: self
                .loans
                .keys()
                .map(|name| (name.clone(), "inactive".into()))
                .collect(),
            occurrences: BTreeMap::new(),
        }
    }
    fn declared_state(&self, value: &Value) -> Result<State> {
        let root = value
            .as_object()
            .ok_or("$.initial_state: temporal initial state members differ")?;
        if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
            != BTreeSet::from(["loans", "regions"])
        {
            return Err("$.initial_state: temporal initial state members differ".into());
        }
        let regions = value["regions"]
            .as_array()
            .ok_or("$.initial_state: temporal initial state members differ")?;
        let loans = value["loans"]
            .as_array()
            .ok_or("$.initial_state: temporal initial state members differ")?;
        if regions
            .iter()
            .filter_map(|item| item["name"].as_str())
            .collect::<Vec<_>>()
            != self.regions.keys().map(String::as_str).collect::<Vec<_>>()
            || loans
                .iter()
                .filter_map(|item| item["name"].as_str())
                .collect::<Vec<_>>()
                != self.loans.keys().map(String::as_str).collect::<Vec<_>>()
        {
            return Err(
                "$.initial_state: temporal initial state must cover memory model in order".into(),
            );
        }
        let mut state = State {
            regions: BTreeMap::new(),
            loans: BTreeMap::new(),
            occurrences: BTreeMap::new(),
        };
        for (index, item) in regions.iter().enumerate() {
            let object = item
                .as_object()
                .ok_or_else(|| format!("$.initial_state.regions[{index}]: invalid region state"))?;
            if object.keys().map(String::as_str).collect::<BTreeSet<_>>()
                != BTreeSet::from(["initialized", "name", "state"])
            {
                return Err(format!(
                    "$.initial_state.regions[{index}]: invalid region state"
                ));
            }
            let current = item["state"].as_str().unwrap_or("");
            let initialized = item["initialized"]
                .as_bool()
                .ok_or_else(|| format!("$.initial_state.regions[{index}]: invalid region state"))?;
            if !matches!(current, "absent" | "alive" | "released")
                || (current == "absent" && initialized)
            {
                return Err(format!(
                    "$.initial_state.regions[{index}]: invalid region state"
                ));
            }
            state.regions.insert(
                item["name"].as_str().unwrap().into(),
                RegionState {
                    state: current.into(),
                    initialized,
                },
            );
        }
        for (index, item) in loans.iter().enumerate() {
            let object = item
                .as_object()
                .ok_or_else(|| format!("$.initial_state.loans[{index}]: invalid loan state"))?;
            if object.keys().map(String::as_str).collect::<BTreeSet<_>>()
                != BTreeSet::from(["name", "state"])
            {
                return Err(format!(
                    "$.initial_state.loans[{index}]: invalid loan state"
                ));
            }
            let name = item["name"].as_str().unwrap();
            let current = item["state"].as_str().unwrap_or("");
            if !matches!(current, "inactive" | "active" | "released") {
                return Err(format!(
                    "$.initial_state.loans[{index}]: invalid loan state"
                ));
            }
            if current == "active"
                && state.regions[self.loans[name]["region"].as_str().unwrap()].state != "alive"
            {
                return Err(format!(
                    "$.initial_state.loans[{index}]: active loan requires alive region"
                ));
            }
            state.loans.insert(name.into(), current.into());
        }
        for region in self.regions.keys() {
            let active = self
                .loans
                .iter()
                .filter(|(name, loan)| {
                    loan["region"] == region.as_str()
                        && state.loans[*name] == "active"
                        && loan["access"] != "raw"
                })
                .map(|(_, loan)| loan["access"].as_str().unwrap())
                .collect::<Vec<_>>();
            if active.iter().filter(|item| **item == "unique").count() > 1
                || (active.contains(&"unique") && active.len() > 1)
            {
                return Err("$.initial_state.loans: active safe loans alias region".into());
            }
        }
        Ok(state)
    }
    fn apply(&self, state: &mut State, operation: &Value, path: &str) -> Result<()> {
        let opcode = operation["op"].as_str().unwrap();
        if matches!(opcode, "memory.create" | "memory.release-region") {
            let name = operation["region"]
                .as_str()
                .ok_or_else(|| format!("{path}.region: unknown region"))?;
            let descriptor = self
                .regions
                .get(name)
                .ok_or_else(|| format!("{path}.region: unknown region"))?;
            let current = state.regions.get_mut(name).unwrap();
            if opcode == "memory.create" {
                if current.state != "absent" {
                    return Err(format!("{path}.region: region is already created"));
                }
                current.state = "alive".into();
                current.initialized = descriptor["initialization"] != "uninitialized";
            } else {
                if current.state != "alive" {
                    return Err(format!("{path}.region: region is not alive"));
                }
                if !matches!(descriptor["lifetime"].as_str(), Some("lexical" | "dynamic")) {
                    return Err(format!("{path}.region: region lifetime cannot be released"));
                }
                if self.loans.iter().any(|(identity, loan)| {
                    loan["region"] == name && state.loans[identity] == "active"
                }) {
                    return Err(format!("{path}.region: region has active loans"));
                }
                current.state = "released".into();
            }
            return Ok(());
        }
        let name = operation["loan"]
            .as_str()
            .ok_or_else(|| format!("{path}.loan: unknown loan"))?;
        let loan = self
            .loans
            .get(name)
            .ok_or_else(|| format!("{path}.loan: unknown loan"))?;
        let region = loan["region"].as_str().unwrap();
        if opcode == "memory.borrow" {
            if state.regions[region].state != "alive" {
                return Err(format!("{path}.loan: region is not alive"));
            }
            if state.loans[name] == "active" {
                return Err(format!("{path}.loan: loan is already active"));
            }
            if state.loans[name] == "released" {
                return Err(format!("{path}.loan: loan is already released"));
            }
            let active = self
                .loans
                .iter()
                .filter(|(identity, candidate)| {
                    candidate["region"] == region
                        && state.loans[*identity] == "active"
                        && candidate["access"] != "raw"
                })
                .map(|(_, candidate)| candidate["access"].as_str().unwrap())
                .collect::<Vec<_>>();
            if (loan["access"] == "unique" && !active.is_empty())
                || (loan["access"] == "shared" && active.contains(&"unique"))
            {
                return Err(format!("{path}.loan: active safe loans alias region"));
            }
            state.loans.insert(name.into(), "active".into());
            return Ok(());
        }
        if matches!(opcode, "memory.read" | "memory.write") {
            if state.loans[name] != "active" {
                return Err(format!("{path}.loan: loan is not active"));
            }
            if state.regions[region].state != "alive" {
                return Err(format!("{path}.loan: region is not alive"));
            }
            if loan["access"] == "raw" {
                let descriptor = &self.regions[region];
                let required = if descriptor["storage"] == "device" && opcode == "memory.read" {
                    "memory.volatile-read"
                } else if descriptor["storage"] == "device" {
                    "memory.volatile-write"
                } else {
                    "memory.pointer-dereference"
                };
                if !self.schedule["memory"]["unsafe_operations"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .any(|item| item == required)
                {
                    return Err(format!("{path}.loan: raw access requires {required}"));
                }
            }
            if opcode == "memory.read" {
                if !state.regions[region].initialized {
                    return Err(format!("{path}.loan: read from uninitialized region"));
                }
            } else {
                if !matches!(loan["access"].as_str(), Some("unique" | "raw")) {
                    return Err(format!("{path}.loan: write requires unique or raw loan"));
                }
                state.regions.get_mut(region).unwrap().initialized = true
            }
            return Ok(());
        }
        if opcode == "memory.release-loan" {
            if state.loans[name] != "active" {
                return Err(format!("{path}.loan: loan is not active"));
            }
            state.loans.insert(name.into(), "released".into());
            return Ok(());
        }
        Err(format!("{path}.op: unsupported temporal memory operation"))
    }
    fn event(
        &self,
        function: &str,
        block: &str,
        phase: &str,
        anchor: &str,
        state: &mut State,
    ) -> Result<()> {
        let counter = format!("{function}\0{block}\0{anchor}");
        let occurrence = *state.occurrences.get(&counter).unwrap_or(&0);
        let key = format!("{function}\0{block}\0{phase}\0{anchor}\0{occurrence}");
        if let Some(placements) = self.placements.get(&key) {
            let mut selected = placements.clone();
            selected.sort_by_key(|(_, placement)| placement["order"].as_u64().unwrap());
            for (index, placement) in selected {
                self.apply(
                    state,
                    &placement["operation"],
                    &format!("$.placements[{index}].operation"),
                )?
            }
        }
        Ok(())
    }
    fn trace_item(&self, function: &str, block: &str, anchor: &str, state: &mut State) {
        let key = format!("{function}\0{block}\0{anchor}");
        *state.occurrences.entry(key).or_default() += 1
    }
    fn run_function(
        &mut self,
        function: &str,
        initial: State,
        stack: &[String],
    ) -> Result<Vec<State>> {
        if stack.iter().any(|item| item == function) {
            return Err("$.module: recursive temporal call graph is unsupported".into());
        }
        let body = self.bodies[function].clone();
        let blocks = body["blocks"]
            .as_array()
            .unwrap()
            .iter()
            .map(|block| (block["name"].as_str().unwrap().to_string(), block.clone()))
            .collect::<BTreeMap<_, _>>();
        let mut predecessors = blocks
            .keys()
            .map(|name| (name.clone(), BTreeSet::new()))
            .collect::<BTreeMap<_, _>>();
        for (source, block) in &blocks {
            let term = &block["terminator"];
            if term["kind"] == "jump" {
                predecessors
                    .get_mut(term["target"].as_str().unwrap())
                    .unwrap()
                    .insert(source.clone());
            } else if term["kind"] == "branch" {
                predecessors
                    .get_mut(term["true_target"].as_str().unwrap())
                    .unwrap()
                    .insert(source.clone());
                predecessors
                    .get_mut(term["false_target"].as_str().unwrap())
                    .unwrap()
                    .insert(source.clone());
            }
        }
        let mut incoming = BTreeMap::<String, Vec<(String, State)>>::new();
        let mut queue = VecDeque::from([(
            body["entry_block"].as_str().unwrap().to_string(),
            initial,
            "<entry>".into(),
        )]);
        let mut processed = BTreeSet::new();
        let mut exits = Vec::new();
        while let Some((block_name, state, predecessor)) = queue.pop_front() {
            let prior = incoming.entry(block_name.clone()).or_default();
            prior.push((predecessor, state));
            let arrived = prior
                .iter()
                .map(|item| item.0.clone())
                .collect::<BTreeSet<_>>();
            let expected = if predecessors[&block_name].is_empty() {
                BTreeSet::from(["<entry>".into()])
            } else {
                predecessors[&block_name].clone()
            };
            if processed.contains(&block_name) || arrived != expected {
                continue;
            }
            let authority = &prior[0].1;
            if prior
                .iter()
                .skip(1)
                .any(|(_, candidate)| !authority.authority_eq(candidate))
            {
                return Err(format!(
                    "$.module.bodies[{function}].blocks[{block_name}]: temporal states differ at control-flow join"
                ));
            }
            if arrived.len() > 1 {
                self.joins.push(json!({"function":function,"block":block_name,"predecessors":arrived,"state":authority.receipt()}))
            }
            processed.insert(block_name.clone());
            let block = &blocks[&block_name];
            let mut states = Vec::new();
            for (_, candidate) in prior.iter() {
                if !states.contains(candidate) {
                    states.push(candidate.clone())
                }
            }
            for operation in block["operations"].as_array().unwrap() {
                let mut next = Vec::new();
                for mut current in states {
                    self.event(
                        function,
                        &block_name,
                        "before-operation",
                        operation["id"].as_str().unwrap(),
                        &mut current,
                    )?;
                    let variants = if operation["op"] == "call.pure" {
                        let callee = operation["callee"].as_str().unwrap();
                        let mut next_stack = stack.to_vec();
                        next_stack.push(function.into());
                        let result = self.run_function(callee, current, &next_stack)?;
                        self.calls.push(json!({"caller":function,"block":block_name,"operation":operation["id"],"callee":callee}));
                        result
                    } else {
                        vec![current]
                    };
                    for mut variant in variants {
                        self.event(
                            function,
                            &block_name,
                            "after-operation",
                            operation["id"].as_str().unwrap(),
                            &mut variant,
                        )?;
                        self.trace_item(
                            function,
                            &block_name,
                            operation["id"].as_str().unwrap(),
                            &mut variant,
                        );
                        next.push(variant)
                    }
                }
                states = next
            }
            let term = &block["terminator"];
            let kind = term["kind"].as_str().unwrap();
            for mut current in states {
                self.event(
                    function,
                    &block_name,
                    "before-terminator",
                    kind,
                    &mut current,
                )?;
                self.event(
                    function,
                    &block_name,
                    "after-terminator",
                    kind,
                    &mut current,
                )?;
                self.trace_item(function, &block_name, kind, &mut current);
                if kind == "return" {
                    exits.push(current)
                } else if kind == "jump" {
                    queue.push_back((
                        term["target"].as_str().unwrap().into(),
                        current,
                        block_name.clone(),
                    ))
                } else {
                    queue.push_back((
                        term["true_target"].as_str().unwrap().into(),
                        current.clone(),
                        block_name.clone(),
                    ));
                    queue.push_back((
                        term["false_target"].as_str().unwrap().into(),
                        current,
                        block_name.clone(),
                    ))
                }
            }
        }
        Ok(exits)
    }
}

pub(crate) fn execute_temporal_operations_from_state_0_4(
    memory: &Value,
    initial: &Value,
    operations: &[Value],
) -> Result<(Value, u64, u64)> {
    let schedule = json!({"memory":memory});
    let regions = memory["regions"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["name"].as_str().unwrap().into(), item.clone()))
        .collect();
    let loans = memory["loans"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["name"].as_str().unwrap().into(), item.clone()))
        .collect();
    let analyzer = Analyzer {
        schedule: &schedule,
        bodies: BTreeMap::new(),
        regions,
        loans,
        placements: BTreeMap::new(),
        joins: Vec::new(),
        calls: Vec::new(),
    };
    let mut state = analyzer.declared_state(initial)?;
    let mut reads = 0;
    let mut writes = 0;
    for (index, operation) in operations.iter().enumerate() {
        analyzer.apply(&mut state, operation, &format!("$.operations[{index}]"))?;
        reads += u64::from(operation["op"] == "memory.read");
        writes += u64::from(operation["op"] == "memory.write")
    }
    Ok((state.receipt(), reads, writes))
}

pub(crate) fn analyze_structured_memory_joins_0_4(
    schedule: &Value,
    declared: Option<&Value>,
    require_closed: bool,
) -> Result<Value> {
    validate_structured_memory_schedule_0_4(schedule)?;
    let bodies = schedule["module"]["bodies"]
        .as_array()
        .unwrap()
        .iter()
        .map(|body| (body["function"].as_str().unwrap().into(), body.clone()))
        .collect();
    let regions = schedule["memory"]["regions"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["name"].as_str().unwrap().into(), item.clone()))
        .collect();
    let loans = schedule["memory"]["loans"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| (item["name"].as_str().unwrap().into(), item.clone()))
        .collect();
    let mut placements = BTreeMap::<String, Vec<(usize, Value)>>::new();
    for (index, item) in schedule["placements"]
        .as_array()
        .unwrap()
        .iter()
        .enumerate()
    {
        let key = format!(
            "{}\0{}\0{}\0{}\0{}",
            item["function"].as_str().unwrap(),
            item["block"].as_str().unwrap(),
            item["event"].as_str().unwrap(),
            item["anchor"].as_str().unwrap(),
            item["occurrence"].as_u64().unwrap()
        );
        placements
            .entry(key)
            .or_default()
            .push((index, item.clone()))
    }
    let mut analyzer = Analyzer {
        schedule,
        bodies,
        regions,
        loans,
        placements,
        joins: Vec::new(),
        calls: Vec::new(),
    };
    let mut exits = Vec::new();
    for entrypoint in schedule["module"]["entrypoints"].as_array().unwrap() {
        let initial = if let Some(value) = declared {
            analyzer.declared_state(value)?
        } else {
            analyzer.initial_state()
        };
        exits.extend(analyzer.run_function(entrypoint.as_str().unwrap(), initial, &[])?)
    }
    for state in if require_closed { &exits[..] } else { &[][..] } {
        for (name, loan) in &state.loans {
            if loan == "active" {
                return Err(format!("$.placements: loan {name} escapes entrypoint"));
            }
        }
        for (name, region) in &state.regions {
            if region.state == "alive"
                && matches!(
                    analyzer.regions[name]["lifetime"].as_str(),
                    Some("lexical" | "dynamic")
                )
            {
                return Err(format!("$.placements: region {name} escapes entrypoint"));
            }
        }
    }
    let mut proof = json!({"schema":"ailig.structured-memory-join-proof/0.4","schedule_sha256":schedule["schedule_sha256"],"entrypoints":schedule["module"]["entrypoints"],"joins":analyzer.joins,"calls":analyzer.calls,"exit_states":exits.iter().map(State::receipt).collect::<Vec<_>>(),"read_only":true});
    proof["proof_sha256"] = json!(canonical_hash(&proof)?);
    Ok(proof)
}

pub fn prove_structured_memory_joins_0_4(schedule: &Value) -> Result<Value> {
    analyze_structured_memory_joins_0_4(schedule, None, true)
}
