//! Explicit, bounded CIR execution bound to a private modeled memory context.
use crate::{
    Result, canonical_hash, memory_cir_0_4 as cir, memory_values_0_4 as values,
    provenance_memory_0_4::Memory,
};
use serde_json::{Value, json};
use std::collections::BTreeMap;

fn text(v: &Value) -> Result<&str> {
    v.as_str().ok_or_else(|| "string required".into())
}
fn uint(v: &Value) -> Result<u64> {
    v.as_u64().ok_or_else(|| "unsigned integer required".into())
}
fn array(v: &Value) -> Result<&Vec<Value>> {
    v.as_array().ok_or_else(|| "array required".into())
}
pub fn runtime_width(node: &Value, word: u64) -> Result<u64> {
    let width = match text(&node["kind"])? {
        "reference" | "pointer" => word,
        "slice" => 2 * word,
        "primitive" if node["name"] == "unit" => 0,
        "primitive" if node["name"] == "address" => word,
        "array" => uint(&node["length"])?
            .checked_mul(runtime_width(&node["element"], word)?)
            .ok_or("width overflow")?,
        "record" => array(&node["fields"])?.iter().try_fold(0u64, |a, f| {
            a.checked_add(runtime_width(&f["type"], word)?)
                .ok_or_else(|| "width overflow".to_owned())
        })?,
        "tuple" => array(&node["elements"])?.iter().try_fold(0u64, |a, f| {
            a.checked_add(runtime_width(f, word)?)
                .ok_or_else(|| "width overflow".to_owned())
        })?,
        "option" => 1 + runtime_width(&node["value"], word)?,
        "result" => 1 + runtime_width(&node["ok"], word)?.max(runtime_width(&node["error"], word)?),
        "variant" => {
            1 + array(&node["cases"])?
                .iter()
                .map(|c| runtime_width(&c["type"], word))
                .collect::<Result<Vec<_>>>()?
                .into_iter()
                .max()
                .unwrap_or(0)
        }
        _ => crate::structured_linked_0_3::semantic_runtime_width_0_3(node)
            .ok_or("unsupported runtime type")?,
    };
    if width > 1048576 {
        return Err("memory runtime type width exceeds 1 MiB".into());
    }
    Ok(width)
}

pub fn validate(program: &Value) -> Result<()> {
    crate::memory_json_0_4::bounded(program, 16 * 1048576)?;
    let keys = [
        "schema",
        "module",
        "memory",
        "capabilities",
        "entrypoint",
        "arguments",
        "limits",
        "read_only",
        "program_sha256",
    ];
    let object = program
        .as_object()
        .ok_or("memory program requires object")?;
    if object.len() != keys.len()
        || keys.iter().any(|k| !object.contains_key(*k))
        || program["schema"] != "ailig.structured-memory-program/0.4"
        || program["read_only"] != true
    {
        return Err("memory program members/schema differ".into());
    }
    let module = &program["module"];
    cir::validate(module)?;
    let memory = Memory::new(&program["memory"], &program["capabilities"])?;
    if module["interface"]["profile"] != program["memory"]["profile"] {
        return Err("module and memory profiles differ".into());
    }
    let entry = text(&program["entrypoint"])?;
    if !array(&module["entrypoints"])?.iter().any(|v| v == entry) {
        return Err("entrypoint is not exported".into());
    }
    let limits = &program["limits"];
    crate::structured_linked_0_3::validate_structured_linked_execution_limits_0_3(limits)?;
    for (key, max) in [
        ("max_call_depth", 64),
        ("max_operations", 10000),
        ("max_trace_entries", 10000),
        ("max_argument_bytes", 65536),
        ("max_live_value_bytes", 1048576),
    ] {
        if uint(&limits[key])? > max {
            return Err("memory execution limits exceed bootstrap policy".into());
        }
    }
    if uint(&limits["max_trace_entries"])? * uint(&limits["max_live_value_bytes"])? > 8 * 1048576 {
        return Err("memory trace/live product exceeds policy".into());
    }
    let args = array(&program["arguments"])?;
    if args.len() > 64 {
        return Err("too many arguments".into());
    }
    crate::memory_json_0_4::bounded(&program["arguments"], 65536)?;
    let descriptors = array(&module["interface"]["types"])?
        .iter()
        .map(|t| (text(&t["type_sha256"]).unwrap(), &t["type"]))
        .collect::<BTreeMap<_, _>>();
    let bits = uint(&program["memory"]["target"]["pointer_bits"])?;
    for node in descriptors.values() {
        if node["kind"] != "function" {
            runtime_width(node, bits / 8)?;
        }
    }
    let mut pending = descriptors.values().copied().collect::<Vec<_>>();
    while let Some(node) = pending.pop() {
        match node {
            Value::Object(o) => {
                if node["kind"] == "reference"
                    && !array(&program["memory"]["regions"])?
                        .iter()
                        .any(|r| r["name"] == node["region"])
                {
                    return Err("reference region unavailable".into());
                }
                if node["kind"] == "pointer"
                    && !matches!(node["address_space"].as_str(), Some("ram" | "device"))
                {
                    return Err("pointer space unavailable".into());
                }
                pending.extend(o.values());
            }
            Value::Array(a) => pending.extend(a),
            _ => {}
        }
    }

    let body = array(&module["bodies"])?
        .iter()
        .find(|b| b["function"] == entry)
        .ok_or("entry body absent")?;
    let block = array(&body["blocks"])?
        .iter()
        .find(|b| b["name"] == body["entry_block"])
        .ok_or("entry block absent")?;
    let params = array(&block["parameters"])?;
    if params.len() != args.len() {
        return Err("argument count differs".into());
    }
    for (p, a) in params.iter().zip(args) {
        if a.as_object().is_none_or(|o| {
            o.len() != 2 || !o.contains_key("value") || !o.contains_key("type_sha256")
        }) || a["type_sha256"] != p["type_sha256"]
        {
            return Err("argument type differs".into());
        }
        values::validate(
            descriptors[text(&a["type_sha256"])?],
            &a["value"],
            None,
            true,
            true,
            bits,
        )?;
    }
    let regions = array(&program["memory"]["regions"])?;
    for s in array(&module["statics"])? {
        if !regions
            .iter()
            .any(|r| r["name"] == s["region"] && r["storage"] == "static")
        {
            return Err("static requires static region".into());
        }
        let node = descriptors[text(&s["type_sha256"])?];
        memory.layout(node, "native")?;
        values::validate(node, &s["value"], None, true, true, bits)?;
    }
    for body in array(&module["bodies"])? {
        for block in array(&body["blocks"])? {
            for op in array(&block["operations"])? {
                for port in array(&op["inputs"])? {
                    if let Some(literal) = port.get("literal") {
                        values::validate(
                            descriptors[text(&port["type_sha256"])?],
                            literal,
                            None,
                            true,
                            op["op"] == "const.value",
                            bits,
                        )?;
                    }
                }
                if op["op"] == "unsafe.begin" {
                    for required in array(&op["operations"])? {
                        if !array(&program["memory"]["unsafe_operations"])?.contains(required) {
                            return Err("unsafe requirement unavailable".into());
                        }
                    }
                }
                if op["op"] == "mem.alloc" || op["op"] == "mem.alloc-uninit" {
                    if !regions
                        .iter()
                        .any(|r| r["name"] == op["region"] && r["storage"] == op["storage"])
                    {
                        return Err("allocation storage differs from region".into());
                    }
                    if op["storage"] == "heap"
                        && !array(&program["capabilities"])?
                            .iter()
                            .any(|c| c["id"] == op["capability"])
                    {
                        return Err("allocator capability unavailable".into());
                    }
                    let out = descriptors[text(&op["outputs"][0]["type_sha256"])?];
                    memory.layout(&out["target"], text(&op["representation"])?)?;
                    if out["kind"] == "pointer" && out["address_space"] != "ram" {
                        return Err("stack/heap allocation requires RAM".into());
                    }
                }
            }
        }
    }
    let mut unsigned = program.clone();
    unsigned.as_object_mut().unwrap().remove("program_sha256");
    if program["program_sha256"] != canonical_hash(&unsigned)? {
        return Err("memory program identity differs".into());
    }
    Ok(())
}

pub struct Execution {
    pub program: Value,
    pub memory: Memory,
    pub descriptors: BTreeMap<String, Value>,
    pub bits: u64,
    counter: u64,
    statics: BTreeMap<String, String>,
    trace_bytes: usize,
}
impl Execution {
    pub fn new(program: &Value) -> Result<Self> {
        validate(program)?;
        let mut this = Self {
            program: program.clone(),
            memory: Memory::new(&program["memory"], &program["capabilities"])?,
            descriptors: array(&program["module"]["interface"]["types"])?
                .iter()
                .map(|t| {
                    (
                        t["type_sha256"].as_str().unwrap().to_owned(),
                        t["type"].clone(),
                    )
                })
                .collect(),
            bits: uint(&program["memory"]["target"]["pointer_bits"])?,
            counter: 0,
            statics: BTreeMap::new(),
            trace_bytes: 0,
        };
        for (index, s) in array(&program["module"]["statics"])?.iter().enumerate() {
            let name = format!("s{index:04}");
            let node = this.descriptors[text(&s["type_sha256"])?].clone();
            let value = this.literal(&node, &s["value"])?;
            this.memory.allocate(&json!({"name":name,"region":s["region"],"type":node,"initialized":true,"capability":null,"representation":"native"}),&value)?;
            this.statics.insert(text(&s["name"])?.to_owned(), name);
        }
        Ok(this)
    }
    pub fn literal(&mut self, node: &Value, value: &Value) -> Result<Value> {
        // Literal validation has already excluded every authority-bearing handle.
        match text(&node["kind"])? {
            "pointer" => self.memory.null_pointer(
                &node["target"],
                text(&node["address_space"])?,
                node["mutable"].as_bool().ok_or("mutability required")?,
            ),
            "array" => Ok(Value::Array(
                array(value)?
                    .iter()
                    .map(|v| self.literal(&node["element"], v))
                    .collect::<Result<_>>()?,
            )),
            "record" => {
                let mut out = serde_json::Map::new();
                for f in array(&node["fields"])? {
                    let name = text(&f["name"])?;
                    out.insert(name.to_owned(), self.literal(&f["type"], &value[name])?);
                }
                Ok(Value::Object(out))
            }
            "tuple" => Ok(Value::Array(
                array(&node["elements"])?
                    .iter()
                    .zip(array(value)?)
                    .map(|(t, v)| self.literal(t, v))
                    .collect::<Result<_>>()?,
            )),
            "variant" | "option" | "result" => {
                let case = text(&value["case"])?;
                if node["kind"] == "option" && case == "none" {
                    return Ok(json!({"case":"none"}));
                }
                let child = if node["kind"] == "option" {
                    &node["value"]
                } else if node["kind"] == "result" {
                    &node[case]
                } else {
                    &array(&node["cases"])?
                        .iter()
                        .find(|c| c["name"] == case)
                        .ok_or("case absent")?["type"]
                };
                Ok(json!({"case":case,"value":self.literal(child,&value["value"])?}))
            }
            _ => Ok(value.clone()),
        }
    }
    pub fn scalar(&mut self, node: &Value, value: &Value) -> Result<Value> {
        values::validate(node, value, Some(&self.memory), false, false, self.bits)?;
        values::map_handles(node, value, &mut |t, h| {
            if t["kind"] == "pointer" && t["mutable"] == false {
                self.memory.readonly_pointer(h)
            } else {
                Ok(h.clone())
            }
        })
    }
    pub fn begin_call(&mut self, args: &[Value], ownership: &str) -> Result<Vec<Value>> {
        let mut handles = Vec::new();
        for a in args {
            handles.extend(values::handles(
                &self.descriptors[text(&a["type_sha256"])?],
                &a["value"],
            )?);
        }
        self.memory
            .enter_frame_owned(&handles, ownership == "move")?;
        args.iter()
            .map(|a| {
                let node = &self.descriptors[text(&a["type_sha256"])?];
                let value = values::map_handles(node, &a["value"], &mut |_, h| {
                    if ownership == "borrow" {
                        self.memory.borrowed_view(h)
                    } else {
                        Ok(h.clone())
                    }
                })?;
                Ok(json!({"type_sha256":a["type_sha256"],"value":value}))
            })
            .collect()
    }
    pub fn end_call(&mut self, result: &Value) -> Result<()> {
        let node = self.descriptors[text(&result["type_sha256"])?].clone();
        self.scalar(&node, &result["value"])?;
        self.memory
            .leave_frame(&values::handles(&node, &result["value"])?)
    }
    pub fn trace_event(&mut self, event: &Value) -> Result<()> {
        self.trace_bytes += serde_json::to_vec(event).map_err(|e| e.to_string())?.len();
        if self.trace_bytes > 8 * 1048576 {
            return Err("memory trace wire budget exhausted".into());
        }
        Ok(())
    }
    pub fn operation(&mut self, operation: &Value, named: &BTreeMap<&str, Value>) -> Result<Value> {
        let op = text(&operation["op"])?;
        let out = &self.descriptors[text(&operation["outputs"][0]["type_sha256"])?];
        match op {
            "const.value" | "const.address" => Ok(named["literal"].clone()),
            "const.unit" | "atomic.fence" => Ok(Value::Null),
            "atomic.compare-exchange" => {
                let reference = &named["reference"];
                let previous = self.memory.read(out, reference)?;
                if previous == named["expected"] {
                    self.memory.write(out, reference, &named["value"])?;
                }
                Ok(previous)
            }
            "atomic.load" | "atomic.store" | "atomic.exchange" | "atomic.fetch-add"
            | "atomic.fetch-sub" | "atomic.fetch-and" | "atomic.fetch-or" | "atomic.fetch-xor" => {
                let reference = &named["reference"];
                if op == "atomic.store" {
                    let u64_type = json!({"kind":"primitive","name":"u64"});
                    self.memory.write(&u64_type, reference, &named["value"])?;
                    return Ok(Value::Null);
                }
                let previous = self.memory.read(out, reference)?;
                let scalar = match op {
                    "atomic.fetch-add" => Some("u64.add.wrapping"),
                    "atomic.fetch-sub" => Some("u64.sub.wrapping"),
                    "atomic.fetch-and" => Some("u64.and"),
                    "atomic.fetch-or" => Some("u64.or"),
                    "atomic.fetch-xor" => Some("u64.xor"),
                    _ => None,
                };
                if let Some(scalar) = scalar {
                    let value =
                        crate::systems_integer_0_4::evaluate(scalar, &previous, &named["value"])?;
                    self.memory.write(out, reference, &value)?;
                } else if op == "atomic.exchange" {
                    self.memory.write(out, reference, &named["value"])?;
                }
                Ok(previous)
            }
            "addr.from-u64" | "addr.to-u64" => Ok(named["value"].clone()),
            "mem.alloc" | "mem.alloc-uninit" => {
                let name = format!("a{:04}", self.counter);
                self.counter += 1;
                self.memory.allocate(&json!({"name":name,"region":operation["region"],"type":out["target"],"initialized":op=="mem.alloc","capability":operation["capability"],"representation":operation["representation"]}),named.get("value").unwrap_or(&Value::Null))?;
                let h = if out["kind"] == "reference" {
                    self.memory.borrow(&name, "unique")?
                } else {
                    self.memory.raw(&name, true)?
                };
                self.memory.mark_owned(&h)
            }
            "mem.free" => {
                self.memory.free_owned(&named["value"])?;
                Ok(Value::Null)
            }
            "mem.static" => self.memory.borrow(
                &self.statics[text(&operation["static"])?],
                text(&out["access"])?,
            ),
            "ref.load" | "ptr.load" => self.memory.read(
                out,
                &named[if op == "ref.load" {
                    "reference"
                } else {
                    "pointer"
                }],
            ),
            "ref.store" | "ptr.store" => {
                let node = &self.descriptors[text(&operation["inputs"][1]["type_sha256"])?];
                self.memory.write(
                    node,
                    &named[if op == "ref.store" {
                        "reference"
                    } else {
                        "pointer"
                    }],
                    &named["value"],
                )?;
                Ok(Value::Null)
            }
            "ref.end" => {
                self.memory.end_borrow(&named["reference"])?;
                Ok(Value::Null)
            }
            "ref.field" | "ref.case" => {
                let selector = if let Some(s) = operation["selector"].as_str() {
                    s.to_owned()
                } else {
                    uint(&operation["selector"])?.to_string()
                };
                if op == "ref.field" {
                    self.memory.field(&named["reference"], &selector)
                } else {
                    self.memory.case(&named["reference"], &selector)
                }
            }
            "ref.index" => self
                .memory
                .index(&named["reference"], uint(&named["index"])?, None),
            "ref.reborrow" => self
                .memory
                .reborrow(&named["reference"], text(&out["access"])?),
            "ref.to-raw" => self
                .memory
                .to_raw_with_mutability(&named["reference"], out["mutable"].as_bool()),
            "ptr.to-reference" => self.memory.checked_reference(
                &named["pointer"],
                text(&out["region"])?,
                text(&out["access"])?,
            ),
            "ptr.null" => self.memory.null_pointer(
                &out["target"],
                text(&out["address_space"])?,
                out["mutable"].as_bool().ok_or("mutability required")?,
            ),
            "ptr.borrow" => self.memory.pointer_view(&named["pointer"]),
            "ptr.cast" => self.memory.cast_with_mutability(
                &named["pointer"],
                &out["target"],
                out["mutable"].as_bool(),
            ),
            "ptr.with-address" => self
                .memory
                .with_address(&named["pointer"], uint(&named["address"])?),
            "ptr.from-address" => self.memory.from_address(
                &out["target"],
                uint(&named["address"])?,
                text(&out["address_space"])?,
                out["mutable"].as_bool().ok_or("mutability required")?,
            ),
            "ptr.address" => Ok(named["pointer"]["address"].clone()),
            "slice.from-array" => self.memory.make_slice(
                &named["reference"],
                uint(&named["start"])?,
                uint(&named["length"])?,
            ),
            "slice.index" => self
                .memory
                .slice_index(&named["slice"], uint(&named["index"])?),
            "slice.length" => Ok(named["slice"]["length"].clone()),
            "unsafe.begin" => {
                self.memory
                    .enter_unsafe(&operation["operations"], &operation["obligations"])?;
                Ok(Value::Null)
            }
            "unsafe.end" => {
                self.memory.leave_unsafe()?;
                Ok(Value::Null)
            }
            _ => Err("unknown memory execution operation".into()),
        }
    }
    pub fn finish(&self, args: &[Value], result: &Value, trace: &[Value]) -> Result<Value> {
        let module = &self.program["module"];
        let function = array(&module["interface"]["functions"])?
            .iter()
            .find(|f| f["name"] == self.program["entrypoint"])
            .ok_or("entrypoint absent")?;
        let effects = &self.descriptors[text(&function["type_sha256"])?]["effects"];
        let mut receipt = json!({"schema":"ailig.structured-memory-execution-receipt/0.4","program_sha256":self.program["program_sha256"],"memory_module_sha256":module["memory_module_sha256"],"entrypoint":self.program["entrypoint"],"arguments":args,"result":result,"trace":trace,"effects":effects,"memory_state":self.memory.snapshot()?,"read_only":true});
        receipt["execution_sha256"] = json!(canonical_hash(&receipt)?);
        Ok(receipt)
    }
}
pub fn execute(program: &Value) -> Result<Value> {
    let mut context = Execution::new(program)?;
    let args = array(&program["arguments"])?
        .iter()
        .map(|a| {
            let node = context.descriptors[text(&a["type_sha256"])?].clone();
            Ok(json!({"type_sha256":a["type_sha256"],"value":context.literal(&node,&a["value"])?}))
        })
        .collect::<Result<Vec<_>>>()?;
    crate::structured_linked_0_3::execute_memory(program, &args, context)
}
