//! Independent modeled allocation/loan context. Never dereferences a host address.
use crate::{Result, canonical_hash, physical_codec_0_4 as codec, physical_layout_0_4 as physical};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

fn text(value: &Value) -> Result<&str> {
    value.as_str().ok_or_else(|| "string required".into())
}
fn uint(value: &Value) -> Result<u64> {
    value
        .as_u64()
        .ok_or_else(|| "unsigned integer required".into())
}
fn boolean(value: &Value) -> Result<bool> {
    value.as_bool().ok_or_else(|| "boolean required".into())
}
fn exact(value: &Value, keys: &[&str]) -> Result<()> {
    let object = value.as_object().ok_or("object required")?;
    if object.len() != keys.len() || keys.iter().any(|k| !object.contains_key(*k)) {
        return Err("members differ".into());
    }
    Ok(())
}
fn bytes(value: &Value) -> Result<Vec<u8>> {
    let s = text(value)?;
    if !s.len().is_multiple_of(2)
        || !s
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("canonical hex required".into());
    }
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).map_err(|_| "invalid hex".into()))
        .collect()
}
fn hex(value: &[u8]) -> String {
    value.iter().map(|b| format!("{b:02x}")).collect()
}
fn overlap(a: (u64, u64), b: (u64, u64)) -> bool {
    a.0 < b.1 && b.0 < a.1
}
fn wire(value: &Value) -> Result<usize> {
    serde_json::to_vec(value)
        .map(|b| b.len())
        .map_err(|e| e.to_string())
}

pub struct Memory {
    model: Value,
    profile: String,
    target: Value,
    regions: BTreeMap<String, Value>,
    allocations: BTreeMap<String, Value>,
    loans: BTreeMap<String, Value>,
    handles: BTreeMap<String, Value>,
    types: BTreeMap<String, Value>,
    capabilities: BTreeMap<String, Value>,
    scopes: Vec<String>,
    parents: BTreeMap<String, Option<String>>,
    protected: BTreeMap<String, Vec<String>>,
    unsafe_scopes: Vec<Value>,
    next_address: BTreeMap<String, u64>,
    total_bytes: u64,
    layout_bytes: u64,
    type_bytes: u64,
    operations: u64,
}

impl Memory {
    pub fn new(model: &Value, capabilities: &Value) -> Result<Self> {
        crate::memory_json_0_4::bounded(model, 1048576)?;
        physical::target_contract(&model["target"])?;
        crate::validate_memory_model_0_3(model)?;
        if !model["loans"].as_array().ok_or("invalid loans")?.is_empty()
            || !model["layouts"]
                .as_array()
                .ok_or("invalid layouts")?
                .is_empty()
        {
            return Err("dynamic context derives loans and layouts".into());
        }
        let regions = model["regions"].as_array().ok_or("invalid regions")?;
        if regions.len() > 64 {
            return Err("too many dynamic regions".into());
        }
        let mut result = Self {
            model: model.clone(),
            profile: text(&model["profile"])?.to_owned(),
            target: model["target"].clone(),
            regions: regions
                .iter()
                .map(|r| Ok((text(&r["name"])?.to_owned(), r.clone())))
                .collect::<Result<_>>()?,
            allocations: BTreeMap::new(),
            loans: BTreeMap::new(),
            handles: BTreeMap::new(),
            types: BTreeMap::new(),
            capabilities: BTreeMap::new(),
            scopes: vec!["root".into()],
            parents: BTreeMap::from([("root".into(), None)]),
            protected: BTreeMap::from([("root".into(), Vec::new())]),
            unsafe_scopes: Vec::new(),
            next_address: BTreeMap::new(),
            total_bytes: 0,
            layout_bytes: 0,
            type_bytes: 0,
            operations: 0,
        };
        let caps = capabilities
            .as_array()
            .ok_or("capabilities must be an array")?;
        if caps.len() > 128 {
            return Err("too many allocation capabilities".into());
        }
        for cap in caps {
            exact(
                cap,
                &["id", "region", "max_allocations", "max_bytes", "alignment"],
            )?;
            let id = text(&cap["id"])?;
            let region = text(&cap["region"])?;
            if id.is_empty()
                || id.chars().count() > 96
                || result.capabilities.contains_key(id)
                || !result.regions.contains_key(region)
            {
                return Err("invalid allocation capability identity".into());
            }
            for key in ["max_allocations", "max_bytes", "alignment"] {
                if !(1..=1048576).contains(&uint(&cap[key])?) {
                    return Err("capability exceeds policy".into());
                }
            }
            if !matches!(uint(&cap["alignment"])?, 1 | 2 | 4 | 8 | 16) {
                return Err("invalid capability alignment".into());
            }
            let mut value = cap.clone();
            value["allocations"] = json!(0);
            value["bytes"] = json!(0);
            result.capabilities.insert(id.to_owned(), value);
        }
        Ok(result)
    }
    fn charge(&mut self) -> Result<()> {
        if self.operations >= 10000 {
            return Err("memory operation budget exhausted".into());
        }
        self.operations += 1;
        Ok(())
    }
    fn scope(&self) -> &str {
        self.scopes.last().unwrap()
    }
    pub(crate) fn layout(&self, node: &Value, repr: &str) -> Result<Value> {
        physical::build(
            &json!({"profile":self.profile,"target":self.target,"type":node,"representation":repr}),
        )
    }
    fn unsafe_operation(&self, operation: &str) -> Result<()> {
        if self.unsafe_scopes.last().is_none_or(|s| {
            s["scope"] != self.scope()
                || !s["operations"]
                    .as_array()
                    .unwrap()
                    .contains(&json!(operation))
        }) {
            return Err("operation requires a lexical unsafe obligation".into());
        }
        Ok(())
    }
    pub fn enter_unsafe(&mut self, operations: &Value, obligations: &Value) -> Result<()> {
        if !matches!(self.profile.as_str(), "systems" | "freestanding") {
            return Err("unsafe requires a systems profile".into());
        }
        let ops = operations.as_array().ok_or("operations must be an array")?;
        if ops.is_empty() || ops.len() > 5 {
            return Err("invalid unsafe operation list".into());
        }
        let strings = ops.iter().map(text).collect::<Result<Vec<_>>>()?;
        if strings.windows(2).any(|w| w[0] >= w[1])
            || ops.iter().any(|o| {
                !self.model["unsafe_operations"]
                    .as_array()
                    .unwrap()
                    .contains(o)
            })
        {
            return Err("unsafe operation not admitted by model".into());
        }
        let obligations = obligations
            .as_array()
            .ok_or("obligations must be an array")?;
        if obligations.is_empty()
            || obligations.len() > 16
            || obligations.iter().any(|o| {
                o.as_str()
                    .is_none_or(|s| s.is_empty() || s.chars().count() > 256)
            })
        {
            return Err("explicit unsafe obligations required".into());
        }
        if self.unsafe_scopes.len() >= 16 {
            return Err("unsafe nesting exceeds policy".into());
        }
        self.charge()?;
        self.unsafe_scopes
            .push(json!({"scope":self.scope(),"operations":operations,"obligations":obligations}));
        Ok(())
    }
    pub fn leave_unsafe(&mut self) -> Result<()> {
        if self
            .unsafe_scopes
            .last()
            .is_none_or(|s| s["scope"] != self.scope())
        {
            return Err("no local unsafe region".into());
        }
        self.charge()?;
        self.unsafe_scopes.pop();
        Ok(())
    }
    pub fn allocate(&mut self, event: &Value, value: &Value) -> Result<Value> {
        let name = text(&event["name"])?;
        let region = text(&event["region"])?;
        if name.is_empty() || name.chars().count() > 96 {
            return Err("invalid allocation identity".into());
        }
        let policy = self
            .regions
            .get(region)
            .ok_or("unknown allocation region")?
            .clone();
        let initialized = if event["op"] == "allocate-register" {
            true
        } else {
            boolean(&event["initialized"])?
        };
        let cap = if event["capability"].is_null() {
            None
        } else {
            Some(text(&event["capability"])?.to_owned())
        };
        let old = self.allocations.get(name);
        if old.is_some_and(|a| a["alive"] == true) {
            return Err("allocation already live".into());
        }
        if old.is_none() && self.allocations.len() >= 128 {
            return Err("allocation table exhausted".into());
        }
        let generation = old
            .map(|a| a["generation"].as_u64().unwrap() + 1)
            .unwrap_or(1);
        let repr = text(&event["representation"])?;
        let layout = self.layout(&event["type"], repr)?;
        let size = uint(&layout["layout"]["size_bytes"])?;
        let alignment = uint(&layout["layout"]["alignment"])?;
        let cost = wire(&layout)? as u64;
        if self.total_bytes + size > 1048576 || self.layout_bytes + cost > 1048576 {
            return Err("live backing/layout metadata budget exhausted".into());
        }
        let storage = text(&policy["storage"])?;
        if matches!(storage, "heap" | "device") {
            let capability = self
                .capabilities
                .get(cap.as_deref().ok_or("allocation capability required")?)
                .ok_or("unknown allocation capability")?;
            if capability["region"] != region
                || uint(&capability["allocations"])? >= uint(&capability["max_allocations"])?
                || uint(&capability["bytes"])? + size > uint(&capability["max_bytes"])?
                || uint(&capability["alignment"])? < alignment
            {
                return Err("allocation capability does not cover request".into());
            }
        } else if cap.is_some() {
            return Err("implicit allocation does not consume a heap capability".into());
        }
        if storage == "device" {
            self.unsafe_operation("memory.pointer-dereference")?;
        }
        if repr == "packed" {
            self.unsafe_operation("memory.raw-cast")?;
        }
        let space = if storage == "device" { "device" } else { "ram" };
        let base = self
            .next_address
            .get(space)
            .copied()
            .unwrap_or(4096)
            .div_ceil(alignment)
            * alignment;
        let end = base.checked_add(size.max(1)).ok_or("address overflow")?;
        if self.target["pointer_bits"] == 32 && end >= 1u64 << 32 {
            return Err("target address space exhausted".into());
        }
        let payload = if initialized {
            codec::encode(&layout, value, Some(&|n, h, e| self.check_handle(n, h, e)))?
        } else {
            json!({"bytes_hex":"00".repeat(size as usize),"relocations":[]})
        };
        let scope = if storage == "stack" {
            self.scope()
        } else {
            "root"
        }
        .to_owned();
        self.escape(&payload, storage, &scope)?;
        if policy["initialization"] == "initialized" && !initialized {
            return Err("initialized region requires a typed initial value".into());
        }
        let ready = initialized || policy["initialization"] == "zeroed";
        self.charge()?;
        self.allocations.insert(name.to_owned(),json!({"generation":generation,"region":region,"storage":storage,"scope":scope,"created_scope":self.scope(),"address_space":space,"base":base,
            "layout":layout,"layout_sha256":layout["layout_sha256"],"layout_cost":cost,"bytes_hex":payload["bytes_hex"],
            "initialized_hex":if ready {"01"} else {"00"}.repeat(size as usize),"relocations":payload["relocations"],"alive":true}));
        self.next_address.insert(space.to_owned(), end);
        self.total_bytes += size;
        self.layout_bytes += cost;
        if let Some(cap) = cap {
            let value = self.capabilities.get_mut(&cap).unwrap();
            value["allocations"] = json!(uint(&value["allocations"])? + 1);
            value["bytes"] = json!(uint(&value["bytes"])? + size);
        }
        Ok(json!({"allocation":name,"generation":generation}))
    }
    fn allocation(&self, name: &str, generation: Option<u64>) -> Result<&Value> {
        let value = self.allocations.get(name).ok_or("unknown allocation")?;
        if value["alive"] != true || generation.is_some_and(|g| value["generation"] != g) {
            return Err("allocation dead or generation differs".into());
        }
        Ok(value)
    }
    fn admit_mint(&self, node: &Value) -> Result<(String, u64)> {
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        let identity =
            crate::build_language_type_descriptor_0_3(&self.profile, node.clone())?["type_sha256"]
                .as_str()
                .unwrap()
                .to_owned();
        let size = if self.types.contains_key(&identity) {
            0
        } else {
            wire(node)? as u64
        };
        if self.type_bytes + size > 1048576 {
            return Err("handle type table budget exhausted".into());
        }
        Ok((identity, size))
    }
    fn mint(&mut self, mut claim: Value) -> Result<Value> {
        let (identity, size) = self.admit_mint(&claim["node"])?;
        if !self.types.contains_key(&identity) {
            self.types.insert(identity.clone(), claim["node"].clone());
            self.type_bytes += size;
        }
        claim.as_object_mut().unwrap().remove("node");
        claim["type_sha256"] = json!(identity);
        let id = format!("h{:04}", self.handles.len());
        let address = claim["address"].clone();
        self.handles.insert(id.clone(), claim);
        Ok(json!({"id":id,"address":address}))
    }
    fn claim(&self, handle: &Value) -> Result<Value> {
        exact(handle, &["id", "address"])?;
        let id = text(&handle["id"])?;
        let claim = self.handles.get(id).ok_or("unminted handle")?;
        if uint(&handle["address"])? != uint(&claim["address"])? {
            return Err("modified handle address".into());
        }
        let mut value = claim.clone();
        value["node"] = self.types[text(&claim["type_sha256"])?].clone();
        Ok(value)
    }
    fn ancestors<'a>(&'a self, mut name: Option<&'a str>) -> Result<BTreeSet<String>> {
        let mut result = BTreeSet::new();
        while let Some(id) = name {
            if !result.insert(id.to_owned()) {
                return Err("loan parent cycle".into());
            }
            name = self.loans.get(id).ok_or("unknown ancestor loan")?["parent"].as_str();
        }
        Ok(result)
    }
    fn usable(&self, claim: &Value, write: bool) -> Result<&Value> {
        let allocation = self.allocation(
            text(&claim["allocation"])?,
            Some(uint(&claim["generation"])?),
        )?;
        if let Some(guards) = claim.get("guards") {
            let raw = bytes(&allocation["bytes_hex"])?;
            let initialized = bytes(&allocation["initialized_hex"])?;
            for guard in guards.as_array().ok_or("invalid variant guards")? {
                let offset = uint(&guard["offset_bytes"])? as usize;
                let tag = raw
                    .get(offset..offset + 4)
                    .ok_or("variant guard outside allocation")?;
                let ready = initialized
                    .get(offset..offset + 4)
                    .ok_or("variant guard outside initialization")?;
                let found = if self.target["endianness"] == "little" {
                    u32::from_le_bytes(tag.try_into().unwrap())
                } else {
                    u32::from_be_bytes(tag.try_into().unwrap())
                };
                if ready.iter().any(|b| *b != 1) || u64::from(found) != uint(&guard["tag"])? {
                    return Err("variant subobject guard no longer holds".into());
                }
            }
        }
        if let Some(id) = claim["loan"].as_str() {
            let loan = self.loans.get(id).ok_or("unknown loan")?;
            if loan["active"] != true {
                return Err("borrow ended".into());
            }
            if write && loan["access"] != "unique" {
                return Err("write requires a unique loan".into());
            }
        }
        let ancestors = self.ancestors(claim["loan"].as_str())?;
        if ancestors.iter().any(|id| self.loans[id]["active"] != true) {
            return Err("ancestor borrow ended".into());
        }
        for (name, loan) in &self.loans {
            if loan["active"] != true
                || loan["allocation"] != claim["allocation"]
                || loan["generation"] != claim["generation"]
                || ancestors.contains(name)
            {
                continue;
            }
            if overlap(
                (uint(&claim["lower"])?, uint(&claim["upper"])?),
                (uint(&loan["lower"])?, uint(&loan["upper"])?),
            ) && (write || loan["access"] == "unique")
            {
                return Err("access conflicts with active borrow".into());
            }
        }
        Ok(allocation)
    }
    pub fn borrow(&mut self, name: &str, access: &str) -> Result<Value> {
        let allocation = self.allocation(name, None)?.clone();
        if !matches!(access, "shared" | "unique")
            || access == "unique"
                && self.regions[text(&allocation["region"])?]["access"] != "unique"
        {
            return Err("invalid borrow access".into());
        }
        let layout = &allocation["layout"];
        let size = uint(&layout["layout"]["size_bytes"])?;
        if layout["representation"] != "native" {
            return Err("packed root cannot form a safe reference".into());
        }
        if bytes(&allocation["initialized_hex"])?
            .iter()
            .any(|b| *b != 1)
        {
            return Err("borrow of uninitialized memory".into());
        }
        codec::decode(
            layout,
            &json!({"bytes_hex":allocation["bytes_hex"],"relocations":allocation["relocations"]}),
            Some(&|n, h, e| self.check_handle(n, h, e)),
        )?;
        for loan in self.loans.values() {
            if loan["active"] == true
                && loan["allocation"] == name
                && overlap((0, size), (uint(&loan["lower"])?, uint(&loan["upper"])?))
                && (access == "unique" || loan["access"] == "unique")
            {
                return Err("overlapping safe loans".into());
            }
        }
        if self.loans.len() >= 1024 || self.handles.len() >= 4096 {
            return Err("borrow/handle budget exhausted".into());
        }
        self.admit_mint(&layout["type"])?;
        self.charge()?;
        let loan = format!("l{:04}", self.loans.len());
        self.loans.insert(loan.clone(),json!({"allocation":name,"generation":allocation["generation"],"lower":0,"upper":size,"access":access,"parent":null,"scope":self.scope(),"active":true,"protected":0}));
        self.mint(json!({"allocation":name,"generation":allocation["generation"],"address":allocation["base"],"offset":0,"lower":0,"upper":size,"loan":loan,
            "address_space":allocation["address_space"],"node":layout["type"],"reference":true,"mutable":access=="unique","representation":"native"}))
    }
    pub fn check_handle(&self, node: &Value, handle: &Value, extent: Option<u64>) -> Result<()> {
        let claim = self.claim(handle)?;
        let kind = text(&node["kind"])?;
        let target = if kind == "slice" {
            &node["element"]
        } else {
            &node["target"]
        };
        if *target != claim["node"] {
            return Err("handle pointee type differs".into());
        }
        if kind == "pointer" {
            if claim["reference"] == true
                || claim["address_space"] != node["address_space"]
                || node["mutable"] == true && claim["mutable"] != true
            {
                return Err("raw pointer type differs".into());
            }
            return Ok(());
        }
        if claim["reference"] != true || claim["loan"].is_null() {
            return Err("safe reference authority required".into());
        }
        let allocation = self.usable(&claim, false)?;
        let loan = &self.loans[text(&claim["loan"])?];
        if kind == "reference"
            && (node["region"] != allocation["region"] || node["access"] != loan["access"])
        {
            return Err("reference region/access differs".into());
        }
        let shape = self.layout(target, "native")?;
        let mut size = uint(&shape["layout"]["size_bytes"])?;
        if kind == "slice" {
            let length = extent.ok_or("slice extent required")?;
            if length > 1048576 {
                return Err("slice extent exceeds policy".into());
            }
            if length > claim.get("extent").map(uint).transpose()?.unwrap_or(1) {
                return Err("slice length exceeds minted logical extent".into());
            }
            size *= length;
        }
        if !uint(&claim["address"])?.is_multiple_of(uint(&shape["layout"]["alignment"])?)
            || uint(&claim["offset"])? < uint(&claim["lower"])?
            || uint(&claim["offset"])? + size > uint(&claim["upper"])?
        {
            return Err("reference misaligned or out of bounds".into());
        }
        Ok(())
    }
    pub fn end_borrow(&mut self, handle: &Value) -> Result<()> {
        let claim = self.claim(handle)?;
        let name = text(&claim["loan"])?;
        let loan = self.loans.get(name).ok_or("unknown loan")?;
        if loan["active"] != true {
            return Err("borrow already ended".into());
        }
        if claim["reference"] != true || loan["scope"] != self.scope() {
            return Err("borrow requires owning safe handle".into());
        }
        self.endable(name)?;
        self.charge()?;
        self.loans.get_mut(name).unwrap()["active"] = json!(false);
        Ok(())
    }
    fn endable(&self, name: &str) -> Result<()> {
        let loan = self.loans.get(name).ok_or("unknown loan")?;
        if loan["active"] != true || loan["scope"] != self.scope() {
            return Err("borrow not locally owned".into());
        }
        if uint(&loan["protected"])? != 0
            || self
                .loans
                .values()
                .any(|l| l["active"] == true && l["parent"] == name)
        {
            return Err("borrow protected by call or child".into());
        }
        for allocation in self.allocations.values().filter(|a| a["alive"] == true) {
            for relocation in allocation["relocations"].as_array().unwrap() {
                let stored = self.claim(&relocation["handle"])?;
                if stored["reference"] == true && stored["loan"] == name {
                    return Err("borrow still stored in live memory".into());
                }
            }
        }
        Ok(())
    }
    fn release_backing(&mut self, name: &str) -> Result<()> {
        let a = self.allocations.get_mut(name).unwrap();
        self.total_bytes -= text(&a["bytes_hex"])?.len() as u64 / 2;
        self.layout_bytes -= uint(&a["layout_cost"])?;
        a["alive"] = json!(false);
        a["layout"] = Value::Null;
        a["bytes_hex"] = json!("");
        a["initialized_hex"] = json!("");
        a["relocations"] = json!([]);
        Ok(())
    }
    pub fn free(&mut self, name: &str) -> Result<()> {
        let allocation = self.allocation(name, None)?;
        if matches!(text(&allocation["storage"])?, "static" | "device") {
            return Err("static/external lifetime cannot be freed".into());
        }
        if allocation["storage"] == "stack" && allocation["scope"] != self.scope() {
            return Err("cannot free another frame allocation".into());
        }
        if self.loans.values().any(|l| {
            l["active"] == true
                && l["allocation"] == name
                && l["generation"] == allocation["generation"]
        }) {
            return Err("free with live borrows".into());
        }
        self.charge()?;
        self.release_backing(name)
    }
    pub fn raw(&mut self, name: &str, mutable: bool) -> Result<Value> {
        self.unsafe_operation("memory.raw-cast")?;
        let a = self.allocation(name, None)?.clone();
        if mutable && self.regions[text(&a["region"])?]["access"] != "unique" {
            return Err("raw mutable access requires unique region".into());
        }
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        self.admit_mint(&a["layout"]["type"])?;
        self.charge()?;
        self.mint(json!({"allocation":name,"generation":a["generation"],"address":a["base"],"offset":0,"lower":0,"upper":text(&a["bytes_hex"])?.len()/2,
            "loan":null,"address_space":a["address_space"],"node":a["layout"]["type"],"reference":false,"mutable":mutable,"representation":a["layout"]["representation"]}))
    }
    fn read_value(&self, node: &Value, handle: &Value) -> Result<Value> {
        let claim = self.claim(handle)?;
        if *node != claim["node"] {
            return Err("access type differs from handle".into());
        }
        if claim["reference"] != true {
            self.unsafe_operation("memory.pointer-dereference")?;
        }
        let a = self.usable(&claim, false)?;
        let layout = self.layout(node, text(&claim["representation"])?)?;
        let size = uint(&layout["layout"]["size_bytes"])?;
        let offset = uint(&claim["offset"])?;
        if !uint(&claim["address"])?.is_multiple_of(uint(&layout["layout"]["alignment"])?)
            || offset < uint(&claim["lower"])?
            || offset + size > uint(&claim["upper"])?
        {
            return Err("read misaligned or out of bounds".into());
        }
        let initialized = bytes(&a["initialized_hex"])?;
        if initialized[offset as usize..(offset + size) as usize]
            .iter()
            .any(|b| *b != 1)
        {
            return Err("read of uninitialized memory".into());
        }
        let raw = text(&a["bytes_hex"])?;
        let relocations=a["relocations"].as_array().unwrap().iter().filter(|r|r["offset_bytes"].as_u64().is_some_and(|n|offset<=n && n<offset+size))
            .map(|r|json!({"offset_bytes":r["offset_bytes"].as_u64().unwrap()-offset,"handle":r["handle"]})).collect::<Vec<_>>();
        let value = codec::decode(
            &layout,
            &json!({"bytes_hex":&raw[2*offset as usize..2*(offset+size) as usize],"relocations":relocations}),
            Some(&|n, h, e| self.check_handle(n, h, e)),
        )?;
        Ok(value)
    }
    pub fn read(&mut self, node: &Value, handle: &Value) -> Result<Value> {
        let value = self.read_value(node, handle)?;
        self.charge()?;
        Ok(value)
    }
    fn outlives<'a>(&'a self, source: &str, mut destination: Option<&'a str>) -> bool {
        while let Some(name) = destination {
            if source == name {
                return true;
            }
            destination = self.parents.get(name).and_then(|p| p.as_deref());
        }
        false
    }
    fn escape(&self, payload: &Value, storage: &str, scope: &str) -> Result<()> {
        for relocation in payload["relocations"].as_array().unwrap() {
            let stored = self.claim(&relocation["handle"])?;
            if stored["owner"] == true {
                let source = self.allocation(
                    text(&stored["allocation"])?,
                    Some(uint(&stored["generation"])?),
                )?;
                if storage != "stack" || source["owner_scope"] != scope {
                    return Err("owned handle storage requires owning frame".into());
                }
            }
            if stored["reference"] != true {
                continue;
            }
            let source = self.allocation(
                text(&stored["allocation"])?,
                Some(uint(&stored["generation"])?),
            )?;
            if source["storage"] == "stack"
                && (storage != "stack" || !self.outlives(text(&source["scope"])?, Some(scope)))
            {
                return Err("stack reference escapes into longer-lived storage".into());
            }
            if storage == "static" && source["storage"] != "static" {
                return Err("nonstatic reference escapes into static storage".into());
            }
            if !self.outlives(
                text(&self.loans[text(&stored["loan"])?]["scope"])?,
                Some(scope),
            ) {
                return Err("borrow escapes lexical scope through storage".into());
            }
        }
        Ok(())
    }
    pub fn write(&mut self, node: &Value, handle: &Value, value: &Value) -> Result<()> {
        let claim = self.claim(handle)?;
        if *node != claim["node"] {
            return Err("access type differs from handle".into());
        }
        if claim["reference"] != true {
            self.unsafe_operation("memory.pointer-dereference")?;
        }
        if claim["mutable"] != true {
            return Err("write through immutable handle".into());
        }
        let a = self.usable(&claim, true)?;
        let layout = self.layout(node, text(&claim["representation"])?)?;
        let size = uint(&layout["layout"]["size_bytes"])?;
        let offset = uint(&claim["offset"])?;
        if !uint(&claim["address"])?.is_multiple_of(uint(&layout["layout"]["alignment"])?)
            || offset < uint(&claim["lower"])?
            || offset + size > uint(&claim["upper"])?
        {
            return Err("write misaligned or out of bounds".into());
        }
        let payload = codec::encode(&layout, value, Some(&|n, h, e| self.check_handle(n, h, e)))?;
        self.escape(&payload, text(&a["storage"])?, text(&a["scope"])?)?;
        let word = uint(&self.target["pointer_bits"])? / 8;
        let mut retained = a["relocations"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|r| {
                let n = r["offset_bytes"].as_u64().unwrap();
                !overlap((n, n + word), (offset, offset + size))
            })
            .cloned()
            .collect::<Vec<_>>();
        retained.extend(payload["relocations"].as_array().unwrap().iter().map(|r|json!({"offset_bytes":r["offset_bytes"].as_u64().unwrap()+offset,"handle":r["handle"]})));
        if retained.len() > 8192 {
            return Err("stored sidecar budget exhausted".into());
        }
        retained.sort_by_key(|r| r["offset_bytes"].as_u64().unwrap());
        let mut data = bytes(&a["bytes_hex"])?;
        let mut initialized = bytes(&a["initialized_hex"])?;
        data[offset as usize..(offset + size) as usize]
            .copy_from_slice(&bytes(&payload["bytes_hex"])?);
        initialized[offset as usize..(offset + size) as usize].fill(1);
        self.charge()?;
        let a = self
            .allocations
            .get_mut(text(&claim["allocation"])?)
            .unwrap();
        a["bytes_hex"] = json!(hex(&data));
        a["initialized_hex"] = json!(hex(&initialized));
        a["relocations"] = json!(retained);
        Ok(())
    }
    pub fn field(&mut self, handle: &Value, name: &str) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        claim.as_object_mut().unwrap().remove("owner");
        let node = claim["node"].clone();
        let kind = text(&node["kind"])?;
        if !matches!(kind, "record" | "tuple") {
            return Err("field projection requires product".into());
        }
        let a = self.usable(&claim, false)?;
        let base = uint(&a["base"])?;
        let layout = self.layout(&node, text(&claim["representation"])?)?;
        let entries = layout["layout"]["fields"].as_array().unwrap();
        let (index, entry) = entries
            .iter()
            .enumerate()
            .find(|(_, f)| f["name"] == name)
            .ok_or("unknown subobject")?;
        let child = if kind == "record" {
            &node["fields"][index]["type"]
        } else {
            &node["elements"][index]
        };
        let offset = uint(&claim["offset"])? + uint(&entry["offset_bytes"])?;
        if claim["reference"] == true
            && !(base + offset)
                .is_multiple_of(uint(&self.layout(child, "native")?["layout"]["alignment"])?)
        {
            return Err("cannot form unaligned safe subobject reference".into());
        }
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        self.admit_mint(child)?;
        self.charge()?;
        claim["node"] = child.clone();
        if claim.get("extent").is_some() {
            claim["extent"] = json!(1);
        }
        claim["offset"] = json!(offset);
        claim["address"] = json!(base + offset);
        claim["lower"] = json!(offset);
        claim["upper"] = json!(offset + uint(&entry["layout"]["size_bytes"])?);
        claim["representation"] = json!("native");
        self.mint(claim)
    }
    pub fn index(&mut self, handle: &Value, index: u64, length: Option<u64>) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        claim.as_object_mut().unwrap().remove("owner");
        let node = claim["node"].clone();
        let (count, child) = if let Some(length) = length {
            if length > 1048576 {
                return Err("invalid borrowed extent".into());
            }
            if length > claim.get("extent").map(uint).transpose()?.unwrap_or(1) {
                return Err("borrowed extent exceeds minted bound".into());
            }
            (length, node)
        } else if node["kind"] == "array" {
            (uint(&node["length"])?, node["element"].clone())
        } else {
            return Err("element projection requires array or borrowed extent".into());
        };
        if index >= count {
            return Err("element index out of bounds".into());
        }
        let base = uint(&self.usable(&claim, false)?["base"])?;
        let size = uint(&self.layout(&child, "native")?["layout"]["size_bytes"])?;
        let offset = uint(&claim["offset"])? + index * size;
        if offset + size > uint(&claim["upper"])? {
            return Err("element exceeds borrowed bounds".into());
        }
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        self.admit_mint(&child)?;
        self.charge()?;
        claim["node"] = child;
        if claim.get("extent").is_some() {
            claim["extent"] = json!(1);
        }
        claim["offset"] = json!(offset);
        claim["address"] = json!(base + offset);
        claim["lower"] = json!(offset);
        claim["upper"] = json!(offset + size);
        claim["representation"] = json!("native");
        self.mint(claim)
    }
    pub fn reborrow(&mut self, handle: &Value, access: &str) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        claim.as_object_mut().unwrap().remove("owner");
        if claim["reference"] != true {
            return Err("safe reborrow requires reference authority".into());
        }
        self.usable(&claim, access == "unique")?;
        let mut parent = self.loans[text(&claim["loan"])?].clone();
        if !matches!(access, "shared" | "unique")
            || access == "unique" && parent["access"] != "unique"
        {
            return Err("reborrow escalates access".into());
        }
        if self.loans.len() >= 1024 || self.handles.len() >= 4096 {
            return Err("borrow/handle budget exhausted".into());
        }
        self.charge()?;
        let name = format!("l{:04}", self.loans.len());
        parent["lower"] = claim["lower"].clone();
        parent["upper"] = claim["upper"].clone();
        parent["access"] = json!(access);
        parent["parent"] = claim["loan"].clone();
        parent["scope"] = json!(self.scope());
        parent["protected"] = json!(0);
        self.loans.insert(name.clone(), parent);
        claim["loan"] = json!(name);
        claim["mutable"] = json!(access == "unique");
        self.mint(claim)
    }
    pub fn make_slice(&mut self, handle: &Value, start: u64, length: u64) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        claim.as_object_mut().unwrap().remove("owner");
        let node = claim["node"].clone();
        if node["kind"] != "array" || claim["reference"] != true {
            return Err("slice requires borrowed array".into());
        }
        let child = node["element"].clone();
        self.layout(&json!({"kind":"slice","element":child}), "native")?;
        let count = uint(&node["length"])?;
        if start > count || length > count - start {
            return Err("slice range outside array".into());
        }
        let base = uint(&self.usable(&claim, false)?["base"])?;
        let size = uint(&self.layout(&child, "native")?["layout"]["size_bytes"])?;
        let offset = uint(&claim["offset"])? + start * size;
        if offset + length * size > uint(&claim["upper"])? {
            return Err("slice exceeds borrowed bounds".into());
        }
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        self.admit_mint(&child)?;
        self.charge()?;
        claim["node"] = child;
        claim["offset"] = json!(offset);
        claim["address"] = json!(base + offset);
        claim["lower"] = json!(offset);
        claim["upper"] = json!(offset + length * size);
        claim["representation"] = json!("native");
        claim["extent"] = json!(length);
        Ok(json!({"pointer":self.mint(claim)?,"length":length}))
    }
    pub fn slice_index(&mut self, value: &Value, index: u64) -> Result<Value> {
        exact(value, &["pointer", "length"])?;
        let claim = self.claim(&value["pointer"])?;
        let node = json!({"kind":"slice","element":claim["node"]});
        self.layout(&node, "native")?;
        let length = uint(&value["length"])?;
        self.check_handle(&node, &value["pointer"], Some(length))?;
        self.index(&value["pointer"], index, Some(length))
    }
    pub fn case(&mut self, handle: &Value, name: &str) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        claim.as_object_mut().unwrap().remove("owner");
        let node = claim["node"].clone();
        let kind = text(&node["kind"])?;
        if !matches!(kind, "variant" | "option" | "result") {
            return Err("case projection requires tagged value".into());
        }
        let shape = self.layout(&node, text(&claim["representation"])?)?;
        let cases = shape["layout"]["cases"].as_array().unwrap();
        let index = cases
            .iter()
            .position(|c| c["name"] == name)
            .ok_or("unknown variant case")?;
        let value = self.read_value(&node, handle)?;
        if value["case"] != name {
            return Err("inactive variant case".into());
        }
        let child = match kind {
            "variant" => node["cases"]
                .as_array()
                .unwrap()
                .iter()
                .find(|c| c["name"] == name)
                .unwrap()["type"]
                .clone(),
            "option" if name == "none" => json!({"kind":"primitive","name":"unit"}),
            "option" => node["value"].clone(),
            _ => node[name].clone(),
        };
        let offset = uint(&claim["offset"])? + uint(&shape["layout"]["payload_offset_bytes"])?;
        let base = uint(
            &self.allocation(
                text(&claim["allocation"])?,
                Some(uint(&claim["generation"])?),
            )?["base"],
        )?;
        if claim["reference"] == true
            && !(base + offset).is_multiple_of(uint(
                &self.layout(&child, "native")?["layout"]["alignment"],
            )?)
        {
            return Err("unaligned safe case reference".into());
        }
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        if claim
            .get("guards")
            .and_then(Value::as_array)
            .is_some_and(|g| g.len() >= 32)
        {
            return Err("variant guard depth exceeds policy".into());
        }
        self.admit_mint(&child)?;
        self.charge()?;
        let tag_offset = claim["offset"].clone();
        let mut guards = claim
            .get("guards")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        guards.push(json!({"offset_bytes":tag_offset,"tag":index}));
        claim["guards"] = json!(guards);
        if claim.get("extent").is_some() {
            claim["extent"] = json!(1);
        }
        claim["node"] = child;
        claim["offset"] = json!(offset);
        claim["address"] = json!(base + offset);
        claim["lower"] = json!(offset);
        claim["upper"] = json!(offset + uint(&cases[index]["layout"]["size_bytes"])?);
        claim["representation"] = json!("native");
        self.mint(claim)
    }
    pub fn checked_reference(
        &mut self,
        handle: &Value,
        region: &str,
        access: &str,
    ) -> Result<Value> {
        self.unsafe_operation("memory.pointer-dereference")?;
        let mut claim = self.claim(handle)?;
        claim.as_object_mut().unwrap().remove("owner");
        if claim["reference"] == true
            || !matches!(access, "shared" | "unique")
            || access == "unique" && claim["mutable"] != true
        {
            return Err("raw-to-reference conversion escalates access".into());
        }
        let allocation = self.allocation(
            text(&claim["allocation"])?,
            Some(uint(&claim["generation"])?),
        )?;
        if allocation["region"] != region
            || access == "unique" && self.regions[region]["access"] != "unique"
        {
            return Err("raw-to-reference region/access differs".into());
        }
        if claim["representation"] != "native" {
            return Err("packed storage cannot form safe reference".into());
        }
        let size = uint(&self.layout(&claim["node"], "native")?["layout"]["size_bytes"])?;
        let upper = uint(&claim["offset"])?
            .checked_add(size)
            .ok_or("bounds overflow")?;
        if upper > uint(&claim["upper"])? {
            return Err("raw-to-reference bounds exceed provenance".into());
        }
        claim["lower"] = claim["offset"].clone();
        claim["upper"] = json!(upper);
        self.usable(&claim, access == "unique")?;
        self.read_value(&claim["node"], handle)?;
        if self.loans.len() >= 1024 {
            return Err("loan budget exhausted".into());
        }
        self.admit_mint(&claim["node"])?;
        self.charge()?;
        let name = format!("l{:04}", self.loans.len());
        self.loans.insert(name.clone(),json!({"allocation":claim["allocation"],"generation":claim["generation"],"lower":claim["lower"],"upper":claim["upper"],"access":access,"parent":claim["loan"],"scope":self.scope(),"active":true,"protected":0}));
        claim["loan"] = json!(name);
        claim["reference"] = json!(true);
        claim["mutable"] = json!(access == "unique");
        self.mint(claim)
    }
    pub fn to_raw(&mut self, handle: &Value) -> Result<Value> {
        self.to_raw_with_mutability(handle, None)
    }
    pub fn to_raw_with_mutability(
        &mut self,
        handle: &Value,
        mutable: Option<bool>,
    ) -> Result<Value> {
        self.unsafe_operation("memory.raw-cast")?;
        let mut claim = self.claim(handle)?;
        self.usable(&claim, false)?;
        if let Some(mutable) = mutable {
            if mutable && claim["mutable"] != true {
                return Err("raw conversion escalates mutability".into());
            }
            claim["mutable"] = json!(mutable);
        }
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        self.charge()?;
        claim["reference"] = json!(false);
        self.mint(claim)
    }
    pub fn cast(&mut self, handle: &Value, target: &Value) -> Result<Value> {
        self.cast_with_mutability(handle, target, None)
    }
    pub fn cast_with_mutability(
        &mut self,
        handle: &Value,
        target: &Value,
        mutable: Option<bool>,
    ) -> Result<Value> {
        self.unsafe_operation("memory.raw-cast")?;
        let mut claim = self.claim(handle)?;
        if claim["reference"] == true {
            return Err("cast requires raw pointer".into());
        }
        if let Some(mutable) = mutable {
            if mutable && claim["mutable"] != true {
                return Err("pointer cast escalates mutability".into());
            }
            claim["mutable"] = json!(mutable);
        }
        self.layout(&json!({"kind":"pointer","address_space":claim["address_space"],"mutable":claim["mutable"],"target":target}), "native")?;
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        self.admit_mint(target)?;
        self.charge()?;
        claim["node"] = target.clone();
        claim["representation"] = json!("native");
        self.mint(claim)
    }
    pub fn with_address(&mut self, handle: &Value, address: u64) -> Result<Value> {
        self.unsafe_operation("memory.raw-cast")?;
        let mut claim = self.claim(handle)?;
        if claim["reference"] == true {
            return Err("address arithmetic requires raw pointer".into());
        }
        let base = uint(
            &self.allocation(
                text(&claim["allocation"])?,
                Some(uint(&claim["generation"])?),
            )?["base"],
        )?;
        if self.target["pointer_bits"] == 32 && address > u64::from(u32::MAX) {
            return Err("address exceeds target width".into());
        }
        let offset = address
            .checked_sub(base)
            .ok_or("address escapes pointer provenance")?;
        if offset < uint(&claim["lower"])? || offset > uint(&claim["upper"])? {
            return Err("address escapes pointer provenance bounds".into());
        }
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        self.charge()?;
        claim["address"] = json!(address);
        claim["offset"] = json!(offset);
        self.mint(claim)
    }
    pub fn from_address(
        &mut self,
        target: &Value,
        address: u64,
        space: &str,
        mutable: bool,
    ) -> Result<Value> {
        self.unsafe_operation("memory.raw-cast")?;
        self.layout(
            &json!({"kind":"pointer","address_space":space,"mutable":mutable,"target":target}),
            "native",
        )?;
        if !matches!(space, "ram" | "device")
            || self.target["pointer_bits"] == 32 && address > u64::from(u32::MAX)
        {
            return Err("invalid unprovenanced address".into());
        }
        if self.handles.len() >= 4096 {
            return Err("handle budget exhausted".into());
        }
        self.admit_mint(target)?;
        self.charge()?;
        self.mint(json!({"allocation":null,"generation":0,"address":address,"offset":0,"lower":0,"upper":0,"loan":null,
            "address_space":space,"node":target,"reference":false,"mutable":mutable,"representation":"native"}))
    }
    pub fn null_pointer(&mut self, target: &Value, space: &str, mutable: bool) -> Result<Value> {
        self.layout(
            &json!({"kind":"pointer","address_space":space,"mutable":mutable,"target":target}),
            "native",
        )?;
        if !matches!(space, "ram" | "device") {
            return Err("invalid null pointer type".into());
        }
        self.admit_mint(target)?;
        self.charge()?;
        self.mint(json!({"allocation":null,"generation":0,"address":0,"offset":0,"lower":0,"upper":0,"loan":null,
            "address_space":space,"node":target,"reference":false,"mutable":mutable,"representation":"native"}))
    }
    pub fn mark_owned(&mut self, handle: &Value) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        let name = text(&claim["allocation"])?.to_owned();
        let a = self.allocation(&name, Some(uint(&claim["generation"])?))?;
        if !matches!(text(&a["storage"])?, "stack" | "heap")
            || a["created_scope"] != self.scope()
            || a.get("owner_scope").is_some()
        {
            return Err("allocation ownership not available in frame".into());
        }
        if claim["mutable"] != true
            || uint(&claim["offset"])? != 0
            || uint(&claim["lower"])? != 0
            || uint(&claim["upper"])? != text(&a["bytes_hex"])?.len() as u64 / 2
            || claim["node"] != a["layout"]["type"]
        {
            return Err("ownership requires original complete mutable allocation".into());
        }
        if let Some(id) = claim["loan"].as_str() {
            let loan = &self.loans[id];
            if !loan["parent"].is_null() || uint(&loan["protected"])? != 0 {
                return Err("borrowed call parameter cannot acquire ownership".into());
            }
        }
        self.admit_mint(&claim["node"])?;
        self.charge()?;
        let scope = self.scope().to_owned();
        self.allocations.get_mut(&name).unwrap()["owner_scope"] = json!(scope);
        claim["owner"] = json!(true);
        self.mint(claim)
    }
    pub fn pointer_view(&mut self, handle: &Value) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        if claim["reference"] == true {
            return Err("raw view requires raw pointer".into());
        }
        self.admit_mint(&claim["node"])?;
        self.charge()?;
        claim.as_object_mut().unwrap().remove("owner");
        self.mint(claim)
    }
    pub fn borrowed_view(&mut self, handle: &Value) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        if claim["owner"] != true {
            return Ok(handle.clone());
        }
        self.admit_mint(&claim["node"])?;
        self.charge()?;
        claim.as_object_mut().unwrap().remove("owner");
        self.mint(claim)
    }
    pub fn readonly_pointer(&mut self, handle: &Value) -> Result<Value> {
        let mut claim = self.claim(handle)?;
        if claim["reference"] == true {
            return Err("raw pointer value required".into());
        }
        if claim["mutable"] != true {
            return Ok(handle.clone());
        }
        self.admit_mint(&claim["node"])?;
        self.charge()?;
        claim["mutable"] = json!(false);
        self.mint(claim)
    }
    pub fn free_owned(&mut self, handle: &Value) -> Result<()> {
        let claim = self.claim(handle)?;
        let name = text(&claim["allocation"])?;
        let a = self.allocation(name, Some(uint(&claim["generation"])?))?;
        if claim["owner"] != true || a["owner_scope"] != self.scope() {
            return Err("free requires allocation ownership in this frame".into());
        }
        if !matches!(text(&a["storage"])?, "stack" | "heap")
            || uint(&claim["offset"])? != 0
            || uint(&claim["lower"])? != 0
            || uint(&claim["upper"])? != text(&a["bytes_hex"])?.len() as u64 / 2
        {
            return Err("free requires complete allocation base".into());
        }
        if claim["reference"] != true {
            self.unsafe_operation("memory.raw-cast")?;
        }
        let ending = claim["loan"]
            .as_str()
            .filter(|id| self.loans[*id]["active"] == true);
        if let Some(id) = ending {
            self.endable(id)?;
        }
        if self.loans.iter().any(|(id, l)| {
            l["active"] == true
                && Some(id.as_str()) != ending
                && l["allocation"] == claim["allocation"]
                && l["generation"] == claim["generation"]
        }) {
            return Err("free with outstanding borrows".into());
        }
        if self.operations + if ending.is_some() { 2 } else { 1 } > 10000 {
            return Err("memory operation budget exhausted".into());
        }
        if let Some(id) = ending {
            self.charge()?;
            self.loans.get_mut(id).unwrap()["active"] = json!(false);
        }
        self.free(name)
    }
    pub fn enter_frame(&mut self, handles: &[Value]) -> Result<Value> {
        self.enter_frame_owned(handles, false)
    }
    pub fn enter_frame_owned(&mut self, handles: &[Value], move_owners: bool) -> Result<Value> {
        if self.scopes.len() >= 64 || self.parents.len() >= 1024 {
            return Err("frame budget exhausted".into());
        }
        let mut protected = Vec::new();
        let mut moving = BTreeSet::new();
        let mut allowed_loans = BTreeSet::new();
        for handle in handles {
            let claim = self.claim(handle)?;
            allowed_loans.extend(self.ancestors(claim["loan"].as_str())?);
            if move_owners && claim["owner"] == true {
                let a = self.allocation(
                    text(&claim["allocation"])?,
                    Some(uint(&claim["generation"])?),
                )?;
                if a["storage"] != "heap" || a["owner_scope"] != self.scope() {
                    return Err("move requires locally owned heap allocation".into());
                }
                moving.insert(text(&claim["allocation"])?.to_owned());
            }
        }
        for (id, loan) in &self.loans {
            if loan["active"] == true
                && moving.contains(text(&loan["allocation"])?)
                && (!allowed_loans.contains(id)
                    || loan["scope"] != self.scope()
                    || uint(&loan["protected"])? != 0)
            {
                return Err("owner move leaves outstanding external borrow".into());
            }
        }
        for handle in handles {
            let claim = self.claim(handle)?;
            if claim["reference"] == true {
                self.usable(&claim, false)?;
                let loan = text(&claim["loan"])?.to_owned();
                if !moving.contains(text(&claim["allocation"])?) && !protected.contains(&loan) {
                    protected.push(loan);
                }
            }
        }
        self.charge()?;
        let name = format!("f{:04}", self.parents.len());
        self.parents
            .insert(name.clone(), Some(self.scope().to_owned()));
        self.scopes.push(name.clone());
        self.protected.insert(name.clone(), protected.clone());
        for allocation in &moving {
            self.allocations.get_mut(allocation).unwrap()["owner_scope"] = json!(name);
        }
        for loan in self.loans.values_mut() {
            if loan["active"] == true && moving.contains(text(&loan["allocation"])?) {
                loan["scope"] = json!(name);
            }
        }
        for id in protected {
            let loan = self.loans.get_mut(&id).unwrap();
            loan["protected"] = json!(uint(&loan["protected"])? + 1);
        }
        Ok(json!(name))
    }
    pub fn leave_frame(&mut self, returned: &[Value]) -> Result<()> {
        if self.scopes.len() == 1 {
            return Err("cannot leave root frame".into());
        }
        let scope = self.scope().to_owned();
        let caller = self.scopes[self.scopes.len() - 2].clone();
        if self.unsafe_scopes.iter().any(|s| s["scope"] == scope) {
            return Err("unsafe region not closed at return".into());
        }
        let mut transfer = BTreeSet::new();
        let mut owner_transfer = BTreeSet::new();
        for handle in returned {
            let claim = self.claim(handle)?;
            if claim["owner"] == true
                && let Some(a) = claim["allocation"]
                    .as_str()
                    .and_then(|n| self.allocations.get(n))
                && a["alive"] == true
                && a["generation"] == claim["generation"]
                && a["storage"] == "heap"
                && a["owner_scope"] == scope
            {
                owner_transfer.insert(text(&claim["allocation"])?.to_owned());
                for id in self.ancestors(claim["loan"].as_str())? {
                    if self.loans[&id]["scope"] == scope {
                        transfer.insert(id);
                    }
                }
            }
            if claim["reference"] != true {
                continue;
            }
            let a = self.usable(&claim, false)?;
            if a["storage"] == "stack" && a["scope"] == scope {
                return Err("return of frame-local reference".into());
            }
            for id in self.ancestors(claim["loan"].as_str())? {
                if self.loans[&id]["scope"] == scope {
                    transfer.insert(id);
                }
            }
        }
        let local = self
            .allocations
            .iter()
            .filter(|(name, a)| {
                a["alive"] == true
                    && (a["storage"] == "stack" && a["scope"] == scope
                        || a["storage"] == "heap"
                            && a["owner_scope"] == scope
                            && !owner_transfer.contains(*name))
            })
            .map(|(name, _)| name.clone())
            .collect::<BTreeSet<_>>();
        for handle in returned {
            let claim = self.claim(handle)?;
            if claim["reference"] == true && local.contains(text(&claim["allocation"])?) {
                return Err("borrow escapes dropped owner allocation".into());
            }
        }
        let ending = self
            .loans
            .iter()
            .filter(|(name, l)| {
                l["active"] == true && l["scope"] == scope && !transfer.contains(*name)
            })
            .map(|(name, _)| name.clone())
            .collect::<BTreeSet<_>>();
        for (name, a) in &self.allocations {
            if a["alive"] != true || local.contains(name) {
                continue;
            }
            for relocation in a["relocations"].as_array().unwrap() {
                let claim = self.claim(&relocation["handle"])?;
                if claim["reference"] == true
                    && (local.contains(text(&claim["allocation"])?)
                        || ending.contains(text(&claim["loan"])?))
                {
                    return Err("frame reference escapes through memory".into());
                }
            }
        }
        self.charge()?;
        for name in owner_transfer {
            self.allocations.get_mut(&name).unwrap()["owner_scope"] = json!(caller);
        }
        for id in transfer {
            self.loans.get_mut(&id).unwrap()["scope"] = json!(caller);
        }
        for id in ending {
            self.loans.get_mut(&id).unwrap()["active"] = json!(false);
        }
        for name in local {
            self.release_backing(&name)?;
        }
        for id in &self.protected[&scope] {
            let loan = self.loans.get_mut(id).unwrap();
            loan["protected"] = json!(uint(&loan["protected"])? - 1);
        }
        self.scopes.pop();
        Ok(())
    }
    pub fn snapshot(&self) -> Result<Value> {
        fn named(table: &BTreeMap<String, Value>, key: &str) -> Vec<Value> {
            table
                .iter()
                .map(|(name, value)| {
                    let mut value = value.clone();
                    value[key] = json!(name);
                    value
                })
                .collect()
        }
        let mut result = json!({"schema":"ailig.provenance-memory-state/0.4","memory_sha256":self.model["memory_sha256"],
            "allocations":named(&self.allocations,"name"),"loans":named(&self.loans,"id"),"handles":named(&self.handles,"id"),
            "types":self.types.iter().map(|(id,node)|json!({"type_sha256":id,"type":node})).collect::<Vec<_>>(),
            "scopes":self.scopes,"parents":self.parents,"protected":self.protected,"unsafe":self.unsafe_scopes,"operations":self.operations,
            "next_address":self.next_address,"total_bytes":self.total_bytes,"layout_bytes":self.layout_bytes,"type_bytes":self.type_bytes,
            "capabilities":named(&self.capabilities,"id"),"read_only":true});
        if wire(&result)? > 8 * 1048576 {
            return Err("memory state wire budget exhausted".into());
        }
        result["state_sha256"] = json!(canonical_hash(&result)?);
        Ok(result)
    }
}

pub fn execute(request: &Value) -> Result<Value> {
    crate::memory_json_0_4::bounded(request, 8 * 1048576)?;
    exact(request, &["memory", "capabilities", "events"])?;
    let events = request["events"]
        .as_array()
        .ok_or("events must be an array")?;
    if events.is_empty() || events.len() > 1000 {
        return Err("trace requires 1..1000 events".into());
    }
    let mut memory = Memory::new(&request["memory"], &request["capabilities"])?;
    let mut values = BTreeMap::<String, Value>::new();
    let mut value_bytes = 0usize;
    fn register(values: &BTreeMap<String, Value>, name: &Value) -> Result<Value> {
        values
            .get(text(name)?)
            .cloned()
            .ok_or_else(|| "unknown handle register".into())
    }
    for event in events {
        let op = text(&event["op"])?;
        let fields: &[&str] = match op {
            "allocate" => &[
                "op",
                "name",
                "region",
                "type",
                "value",
                "initialized",
                "capability",
                "representation",
                "result",
            ],
            "allocate-register" => &[
                "op",
                "name",
                "region",
                "type",
                "value_register",
                "capability",
                "representation",
                "result",
            ],
            "borrow" => &["op", "allocation", "access", "result"],
            "read" => &["op", "type", "handle", "result"],
            "write" => &["op", "type", "handle", "value"],
            "write-register" => &["op", "type", "handle", "value_register"],
            "free" => &["op", "allocation"],
            "end-borrow" => &["op", "handle"],
            "field" => &["op", "handle", "name", "result"],
            "index" => &["op", "handle", "index", "length", "result"],
            "reborrow" => &["op", "handle", "access", "result"],
            "slice" => &["op", "handle", "start", "length", "result"],
            "slice-index" => &["op", "slice_register", "index", "result"],
            "case" => &["op", "handle", "name", "result"],
            "raw" => &["op", "allocation", "mutable", "result"],
            "to-raw" => &["op", "handle", "result"],
            "cast" => &["op", "handle", "type", "result"],
            "offset" => &["op", "handle", "delta", "result"],
            "from-address" => &[
                "op",
                "type",
                "address",
                "address_space",
                "mutable",
                "result",
            ],
            "unsafe-enter" => &["op", "operations", "obligations"],
            "unsafe-leave" => &["op"],
            "frame-enter" => &["op", "handles", "result"],
            "frame-leave" => &["op", "returned"],
            "drop" => &["op", "register"],
            _ => return Err("unknown trace event".into()),
        };
        exact(event, fields)?;
        let result_name = event.get("result").map(text).transpose()?;
        if let Some(name) = result_name
            && (name.is_empty() || name.chars().count() > 96 || values.contains_key(name))
        {
            return Err("invalid or duplicate result register".into());
        }
        let output = match op {
            "allocate" => memory.allocate(event, &event["value"]),
            "allocate-register" => {
                memory.allocate(event, &register(&values, &event["value_register"])?)
            }
            "borrow" => memory.borrow(text(&event["allocation"])?, text(&event["access"])?),
            "read" => memory.read(&event["type"], &register(&values, &event["handle"])?),
            "write" | "write-register" => {
                let value = if op == "write" {
                    event["value"].clone()
                } else {
                    register(&values, &event["value_register"])?
                };
                memory.write(
                    &event["type"],
                    &register(&values, &event["handle"])?,
                    &value,
                )?;
                Ok(Value::Null)
            }
            "free" => {
                memory.free(text(&event["allocation"])?)?;
                Ok(Value::Null)
            }
            "end-borrow" => {
                memory.end_borrow(&register(&values, &event["handle"])?)?;
                Ok(Value::Null)
            }
            "field" => memory.field(&register(&values, &event["handle"])?, text(&event["name"])?),
            "index" => memory.index(
                &register(&values, &event["handle"])?,
                uint(&event["index"])?,
                if event["length"].is_null() {
                    None
                } else {
                    Some(uint(&event["length"])?)
                },
            ),
            "reborrow" => memory.reborrow(
                &register(&values, &event["handle"])?,
                text(&event["access"])?,
            ),
            "slice" => memory.make_slice(
                &register(&values, &event["handle"])?,
                uint(&event["start"])?,
                uint(&event["length"])?,
            ),
            "slice-index" => memory.slice_index(
                &register(&values, &event["slice_register"])?,
                uint(&event["index"])?,
            ),
            "case" => memory.case(&register(&values, &event["handle"])?, text(&event["name"])?),
            "raw" => memory.raw(text(&event["allocation"])?, boolean(&event["mutable"])?),
            "to-raw" => memory.to_raw(&register(&values, &event["handle"])?),
            "cast" => memory.cast(&register(&values, &event["handle"])?, &event["type"]),
            "offset" => {
                let handle = register(&values, &event["handle"])?;
                let claim = memory.claim(&handle)?;
                let delta = event["delta"]
                    .as_i64()
                    .ok_or("invalid pointer byte delta")?;
                let address = uint(&claim["address"])?
                    .checked_add_signed(delta)
                    .ok_or("pointer arithmetic exceeds target width")?;
                memory.with_address(&handle, address)
            }
            "from-address" => memory.from_address(
                &event["type"],
                uint(&event["address"])?,
                text(&event["address_space"])?,
                boolean(&event["mutable"])?,
            ),
            "unsafe-enter" => {
                memory.enter_unsafe(&event["operations"], &event["obligations"])?;
                Ok(Value::Null)
            }
            "unsafe-leave" => {
                memory.leave_unsafe()?;
                Ok(Value::Null)
            }
            "frame-enter" | "frame-leave" => {
                let key = if op == "frame-enter" {
                    "handles"
                } else {
                    "returned"
                };
                let handles = event[key]
                    .as_array()
                    .ok_or("frame handles must be an array")?
                    .iter()
                    .map(|n| register(&values, n))
                    .collect::<Result<Vec<_>>>()?;
                if op == "frame-enter" {
                    memory.enter_frame(&handles)
                } else {
                    memory.leave_frame(&handles)?;
                    Ok(Value::Null)
                }
            }
            "drop" => {
                let name = text(&event["register"])?;
                let value = values.remove(name).ok_or("unknown register")?;
                value_bytes -= wire(&value)?;
                Ok(Value::Null)
            }
            _ => unreachable!(),
        }?;
        if let Some(name) = result_name {
            let size = wire(&output)?;
            if value_bytes + size > 1048576 {
                return Err("trace register values exceed 1 MiB".into());
            }
            values.insert(name.to_owned(), output);
            value_bytes += size;
        }
    }
    let mut result = json!({"schema":"ailig.provenance-memory-receipt/0.4","memory_sha256":request["memory"]["memory_sha256"],"trace_sha256":canonical_hash(request)?,"state":memory.snapshot()?,
        "values":values.iter().map(|(name,value)|json!({"name":name,"value":value})).collect::<Vec<_>>(),"read_only":true});
    result["receipt_sha256"] = json!(canonical_hash(&result)?);
    Ok(result)
}
