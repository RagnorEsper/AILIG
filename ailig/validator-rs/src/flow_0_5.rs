//! Flow 0.5 source compiler and offline receipt interpreter. No live providers.
use crate::{
    Result, canonical_hash, hosted_clock_0_4 as clock, hosted_create_0_4 as create,
    hosted_file_0_4 as file,
};
use serde_json::{Map, Value as V, json};
use std::{fs::File, io::Read};

fn name(s: &str) -> Result<&str> {
    if s.len() > 48
        || !s.as_bytes().first().is_some_and(u8::is_ascii_lowercase)
        || !s
            .bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'_')
    {
        return Err("invalid Flow name".into());
    }
    Ok(s)
}
fn number(s: &str) -> Result<u64> {
    if s.len() > 20 || (s.len() > 1 && s.starts_with('0')) || !s.bytes().all(|c| c.is_ascii_digit())
    {
        return Err("invalid decimal".into());
    }
    s.parse().map_err(|_| "expected u64".into())
}
fn exact(v: &V, keys: &[&str]) -> Result<()> {
    if !v
        .as_object()
        .is_some_and(|m| m.len() == keys.len() && keys.iter().all(|k| m.contains_key(*k)))
    {
        return Err("invalid Flow fields".into());
    }
    Ok(())
}
fn digest(v: &V, key: &str) -> Result<()> {
    let mut body = v.clone();
    let hash = body
        .as_object_mut()
        .and_then(|m| m.remove(key))
        .ok_or("missing hash")?;
    if hash != canonical_hash(&body)? {
        return Err("incorrect Flow hash".into());
    }
    Ok(())
}
fn binding(item: &V, kind: &str) -> Result<()> {
    exact(item, &["kind", "artifact", "arguments"])?;
    if item["kind"] != kind {
        return Err("effect kind mismatch".into());
    }
    let (a, args) = (&item["artifact"], &item["arguments"]);
    match kind {
        "network" | "process" => {
            exact(
                a,
                &[
                    "schema",
                    "kind",
                    "capability",
                    "request",
                    "result",
                    "artifact_sha256",
                ],
            )?;
            name(a["capability"].as_str().ok_or("capability")?)?;
            if a["schema"] != "ailig.resource/0.5"
                || a["kind"] != kind
                || a["result"] != "u64"
                || args != &json!([])
                || (kind == "network" && !a["request"].is_u64())
                || (kind == "process" && !a["request"].is_null())
            {
                return Err("invalid resource".into());
            }
            digest(a, "artifact_sha256")?;
        }
        "create" => {
            if create::prepare(a, args)?["status"] != "succeeded" {
                return Err("invalid create".into());
            }
        }
        "clock" | "read" => {
            if kind == "clock" {
                clock::preflight(a, args)?
            } else {
                file::preflight(a, args)?
            }
            let i = &a["kernel"]["interface"];
            let f = i["functions"]
                .as_array()
                .and_then(|fs| fs.iter().find(|f| f["name"] == a["entrypoint"]))
                .ok_or("missing entry")?;
            if !i["types"].as_array().is_some_and(|ts| {
                ts.iter().any(|t| {
                    t["type_sha256"] == f["type_sha256"]
                        && t["type"]["result"] == json!({"kind":"primitive","name":"u64"})
                })
            }) {
                return Err("expected u64 kernel".into());
            }
        }
        _ => return Err("unknown effect".into()),
    }
    Ok(())
}
fn base(tokens: &[&str], pure: bool) -> Result<V> {
    let op = tokens[0];
    let max = match op {
        "const" | "add" | "sub" | "mul" | "min" | "max" => Some(u64::MAX),
        "push" | "pop" | "clear" | "length" | "sum" => None,
        "get" => Some(255),
        _ if pure => return Err("unavailable in pure".into()),
        "free" => None,
        "alloc" => Some(4096),
        "byte" => Some(4095),
        "fill" => Some(255),
        "load_le" | "load_be" | "store_le" | "store_be" => Some(4088),
        _ => return Err("unknown base operation".into()),
    };
    let arg = match (tokens, max) {
        ([_], None) => V::Null,
        ([_, s], Some(limit)) => {
            let n = number(s)?;
            if n > limit || (op == "alloc" && n == 0) {
                return Err("operand out of range".into());
            }
            json!(n)
        }
        _ => return Err("wrong operand count".into()),
    };
    Ok(json!({"op":"base","name":op,"arg":arg}))
}
type Rows<'a> = std::vec::IntoIter<Vec<&'a str>>;
fn block(
    rows: &mut Rows<'_>,
    depth: usize,
    pure: bool,
    imports: &Map<String, V>,
) -> Result<(V, bool)> {
    if depth > 12 {
        return Err("nesting limit".into());
    }
    let mut body = Vec::new();
    while let Some(t) = rows.next() {
        match t.as_slice() {
            ["end"] | ["else"] if !body.is_empty() => return Ok((V::Array(body), t[0] == "else")),
            ["call", f] => body.push(json!({"op":"call","function":name(f)?})),
            ["effect", i] if imports.contains_key(*i) => {
                body.push(json!({"op":"effect","import":i}))
            }
            ["repeat", s] => {
                let n = number(s)?;
                let (inner, other) = block(rows, depth + 1, pure, imports)?;
                if !(1..=64).contains(&n) || other {
                    return Err("invalid repeat".into());
                }
                body.push(json!({"op":"repeat","count":n,"body":inner}))
            }
            ["if_eq", s] => {
                let n = number(s)?;
                let (yes, other) = block(rows, depth + 1, pure, imports)?;
                if !other {
                    return Err("missing else".into());
                }
                let (no, extra) = block(rows, depth + 1, pure, imports)?;
                if extra {
                    return Err("unexpected else".into());
                }
                body.push(json!({"op":"if_eq","value":n,"then":yes,"else":no}))
            }
            _ => body.push(base(&t, pure)?),
        }
        if body.len() > 64 {
            return Err("block too long".into());
        }
    }
    Err("unterminated block".into())
}
fn cost(body: &V, functions: &V, depth: usize) -> Result<u64> {
    if depth > 12 {
        return Err("call depth".into());
    }
    let mut total = 0;
    for i in body.as_array().ok_or("missing function")? {
        total += 1 + match i["op"].as_str() {
            Some("call") => cost(
                &functions[i["function"].as_str().unwrap()],
                functions,
                depth + 1,
            )?,
            Some("repeat") => {
                i["count"].as_u64().unwrap() * cost(&i["body"], functions, depth + 1)?
            }
            Some("if_eq") => {
                cost(&i["then"], functions, depth + 1)? + cost(&i["else"], functions, depth + 1)?
            }
            _ => 0,
        };
        if total > 128 {
            return Err("flow expansion limit".into());
        }
    }
    Ok(total)
}
pub(crate) fn compile(src: &str, bindings: &V) -> Result<V> {
    if !src.is_ascii() || src.len() > 65536 || !bindings.is_object() {
        return Err("invalid flow input".into());
    }
    let mut rows = src
        .split(['\n', '\r', '\x0b', '\x0c', '\x1c', '\x1d', '\x1e'])
        .map(|s| {
            s.split('#')
                .next()
                .unwrap()
                .split(|c: char| c.is_ascii_whitespace() || c == '\x1f')
                .filter(|x| !x.is_empty())
                .collect::<Vec<_>>()
        })
        .filter(|v| !v.is_empty())
        .collect::<Vec<_>>()
        .into_iter();
    if rows.next().as_deref() != Some(&["ailig", "flow", "0.5"][..]) {
        return Err("flow header".into());
    }
    let profile = match rows.next().as_deref() {
        Some(
            [
                "profile",
                p @ ("hosted" | "pure" | "systems" | "freestanding"),
            ],
        ) => *p,
        _ => return Err("flow profile".into()),
    };
    let mut imports = Map::new();
    let mut functions = Map::new();
    while let Some(t) = rows.next() {
        match t.as_slice() {
            ["import", n, k]
                if profile == "hosted" && functions.is_empty() && !imports.contains_key(*n) =>
            {
                name(n)?;
                binding(&bindings[*n], k)?;
                imports.insert(n.to_string(), bindings[*n].clone());
            }
            ["fn", n] if !functions.contains_key(*n) => {
                name(n)?;
                let (body, other) = block(&mut rows, 0, profile == "pure", &imports)?;
                if other {
                    return Err("unexpected else".into());
                }
                functions.insert(n.to_string(), body);
            }
            _ => return Err("invalid declaration".into()),
        }
        if functions.len() > 16 || imports.len() > 16 {
            return Err("table limit".into());
        }
    }
    if imports.len() != bindings.as_object().ok_or("bindings")?.len() {
        return Err("undeclared Flow binding".into());
    }
    if !functions.contains_key("main") {
        return Err("missing main".into());
    }
    let funcs = V::Object(functions);
    for b in funcs.as_object().unwrap().values() {
        cost(b, &funcs, 0)?;
    }
    let p =
        json!({"schema":"ailig.flow/0.5","profile":profile,"imports":imports,"functions":funcs});
    if p.to_string().len() > 4194304 {
        return Err("program too large".into());
    }
    Ok(p)
}

#[derive(Default)]
struct State {
    value: u64,
    items: Vec<u64>,
    memory: Option<Vec<u8>>,

    bytes: usize,
    failure: V,
    status: String,
}
impl State {
    fn apply(&mut self, op: &str, n: u64) -> std::result::Result<(), &'static str> {
        let v = self.value;
        let at = n as usize;
        match op {
            "const" => self.value = n,
            "add" => self.value = v.checked_add(n).ok_or("overflow")?,
            "sub" => self.value = v.checked_sub(n).ok_or("overflow")?,
            "mul" => self.value = v.checked_mul(n).ok_or("overflow")?,
            "min" => self.value = v.min(n),
            "max" => self.value = v.max(n),
            "push" if self.items.len() >= 256 => return Err("capacity"),
            "push" => self.items.push(v),
            "pop" => self.value = self.items.pop().ok_or("empty")?,
            "clear" => self.items.clear(),
            "length" => self.value = self.items.len() as u64,
            "get" => self.value = *self.items.get(at).ok_or("bounds")?,
            "sum" => {
                self.value = self
                    .items
                    .iter()
                    .copied()
                    .try_fold(0u64, u64::checked_add)
                    .ok_or("overflow")?
            }
            "alloc" if self.memory.is_some() => return Err("already_allocated"),
            "alloc" => self.memory = Some(vec![0; at]),
            _ => {
                let m = self.memory.as_mut().ok_or("unallocated")?;
                match op {
                    "free" => self.memory = None,
                    "fill" => m.fill(n as u8),
                    "byte" => self.value = *m.get(at).ok_or("bounds")? as u64,
                    _ => {
                        let slot = m.get_mut(at..at + 8).ok_or("bounds")?;
                        match op {
                            "store_le" => slot.copy_from_slice(&v.to_le_bytes()),
                            "store_be" => slot.copy_from_slice(&v.to_be_bytes()),
                            "load_le" => self.value = u64::from_le_bytes(slot.try_into().unwrap()),
                            "load_be" => self.value = u64::from_be_bytes(slot.try_into().unwrap()),
                            _ => unreachable!(),
                        }
                    }
                }
            }
        }
        Ok(())
    }
    fn effect(&mut self, p: &V, name: &str, event: &V) -> Result<()> {
        let item = &p["imports"][name];
        let a = &item["artifact"];

        exact(event, &["import", "receipt"])?;
        let r = &event["receipt"];

        self.bytes += r.to_string().len();
        if self.bytes > 16777216 || event["import"] != name || r["arguments"] != item["arguments"] {
            return Err("unexpected observation".into());
        }
        match item["kind"].as_str().unwrap() {
            "clock" => clock::validate_receipt(a, r)?,
            "read" => file::validate_receipt(a, r)?,
            "create" => {
                create::validate_receipt(a, r)?;
                if r["status"] != "created" {
                    self.status = r["status"].as_str().ok_or("create status")?.into();
                }
                return Ok(());
            }
            kind => {
                exact(
                    r,
                    &[
                        "schema",
                        "artifact_sha256",
                        "arguments",
                        "value",
                        "error",
                        "status",
                        "receipt_sha256",
                    ],
                )?;
                digest(r, "receipt_sha256")?;
                if r["schema"] != "ailig.resource-receipt/0.5"
                    || r["artifact_sha256"] != a["artifact_sha256"]
                {
                    return Err("wrong resource identity".into());
                }
                if r["error"].is_null() {
                    let n = r["value"].as_u64().ok_or("invalid resource value")?;
                    if r["status"] != "succeeded" || (kind == "process" && n > u32::MAX as u64) {
                        return Err("invalid resource success".into());
                    }
                    self.value = n;
                } else {
                    let code = r["error"].as_str().ok_or("invalid error")?;
                    let allowed = matches!(
                        code,
                        "timeout" | "revoked" | "cancelled" | "consumed" | "io_error"
                    ) || (kind == "process" && code == "terminated")
                        || (kind == "network" && code == "short_reply");
                    if !allowed || !r["value"].is_null() || r["status"] != "failed" {
                        return Err("invalid resource failure".into());
                    }
                    self.failure = json!({"operation":name,"code":code});
                    self.status = "failed".into();
                }
                return Ok(());
            }
        }
        if r["status"] == "succeeded" {
            self.value = r["kernel_outcome"]["receipt"]["result"]["value"]
                .as_u64()
                .ok_or("invalid kernel result")?;
        } else {
            self.status = "failed".into();
        }
        Ok(())
    }
    fn walk(&mut self, p: &V, b: &V, events: &mut impl FnMut(&str, &V) -> Result<V>) -> Result<()> {
        for i in b.as_array().unwrap() {
            if self.status != "succeeded" {
                break;
            }
            match i["op"].as_str().unwrap() {
                "base" => {
                    let op = i["name"].as_str().unwrap();
                    if let Err(code) = self.apply(op, i["arg"].as_u64().unwrap_or_default()) {
                        self.status = "base_error".into();
                        self.failure = json!({"operation":op,"code":code});
                    }
                }
                "call" => self.walk(p, &p["functions"][i["function"].as_str().unwrap()], events)?,
                "repeat" => {
                    for _ in 0..i["count"].as_u64().unwrap() {
                        self.walk(p, &i["body"], events)?
                    }
                }
                "if_eq" => self.walk(
                    p,
                    &i[if i["value"] == self.value {
                        "then"
                    } else {
                        "else"
                    }],
                    events,
                )?,
                "effect" => {
                    let n = i["import"].as_str().unwrap();
                    let event = events(n, &p["imports"][n])?;
                    self.effect(p, n, &event)?;
                }
                _ => unreachable!(),
            }
        }
        Ok(())
    }
}
pub(crate) fn execute(p: &V, events: &[V]) -> Result<V> {
    let mut input = events.iter();
    let result = evaluate(p, |_, _| {
        input
            .next()
            .cloned()
            .ok_or_else(|| "missing observation".into())
    })?;
    if input.next().is_some() {
        return Err("unused events".into());
    }
    Ok(result)
}
pub(crate) fn evaluate(p: &V, mut next: impl FnMut(&str, &V) -> Result<V>) -> Result<V> {
    let mut s = State {
        status: "succeeded".into(),
        ..Default::default()
    };
    let mut events = Vec::new();
    s.walk(p, &p["functions"]["main"], &mut |n, item| {
        let event = next(n, item)?;
        events.push(event.clone());
        Ok(event)
    })?;
    let mut r = json!({"schema":"ailig.flow-receipt/0.5","program_sha256":canonical_hash(p)?,
        "events":events,"status":s.status,"value":s.value,"failure":s.failure});
    r["receipt_sha256"] = json!(canonical_hash(&r)?);
    Ok(r)
}
fn read(path: &str, limit: usize) -> Result<String> {
    let mut s = String::new();
    File::open(path)
        .map_err(|e| e.to_string())?
        .take(limit as u64 + 1)
        .read_to_string(&mut s)
        .map_err(|e| e.to_string())?;
    if s.len() > limit {
        return Err("input too large".into());
    }
    Ok(s)
}
fn document(path: &str, limit: usize) -> Result<V> {
    let s = read(path, limit)?;
    let v: V = serde_json::from_str(&s).map_err(|e| e.to_string())?;
    if serde_json::to_string(&v).map_err(|e| e.to_string())? != s {
        return Err("expected canonical JSON".into());
    }
    Ok(v)
}
pub(crate) fn cli(args: &[String]) -> Result<i32> {
    if matches!(
        args.first().map(String::as_str),
        Some("init-journal" | "dispatch" | "recover")
    ) {
        return host_cli(args);
    }
    let [mode, path, rest @ ..] = args else {
        return Err("flow-0.5 check|run|replay SOURCE".into());
    };
    let bindings =
        match (mode.as_str(), rest) {
            ("check" | "run", []) => json!({}),
            ("check", [b]) | ("replay", [b, _]) => document(b, 4194304)?,
            _ => return Err(
                "flow-0.5 check SOURCE [BINDINGS] | run SOURCE | replay SOURCE BINDINGS RECEIPT"
                    .into(),
            ),
        };
    let p = compile(&read(path, 65536)?, &bindings)?;
    let result = match mode.as_str() {
        "check" => p,
        "run" => execute(&p, &[])?,
        _ => {
            let receipt = document(&rest[1], 17825792)?;
            let expected = execute(&p, receipt["events"].as_array().ok_or("missing events")?)?;
            if expected != receipt {
                return Err("receipt mismatch".into());
            }
            expected
        }
    };
    println!("{result}");
    Ok(i32::from(mode == "run" && result["status"] == "base_error"))
}

// Explicit operator switches only. Guest source cannot select providers or filesystem roots.
fn host_cli(args: &[String]) -> Result<i32> {
    use crate::flow_host_0_5::{Grant, Journal, Session, Stop};
    use std::{
        collections::{BTreeMap, BTreeSet},
        path::Path,
        time::Duration,
    };
    if let [mode, dir, quota] = args
        && mode == "init-journal"
    {
        let n = u32::try_from(number(quota)?).map_err(|_| "quota")?;
        Journal::initialize(Path::new(dir), n)?;
        println!("{}", json!({"status":"initialized","quota":n}));
        return Ok(0);
    }
    let [mode, src, imports, dir, id, rest @ ..] = args else {
        return Err("expected source, bindings, journal and session".into());
    };
    let source = read(src, 65536)?;
    let bindings = document(imports, 4194304)?;
    let journal = Journal::open(Path::new(dir))?;
    if mode == "recover" && rest.is_empty() {
        println!("{}", journal.replay(id, &source, &bindings)?);
        return Ok(0);
    }
    let [flag, hash, mut_args @ ..] = rest else {
        return Err("missing approval".into());
    };
    if mode != "dispatch" || flag != "--approved-sha256" {
        return Err("invalid operator mode".into());
    }
    let p = compile(&source, &bindings)?;
    if canonical_hash(&p)? != *hash {
        return Err("flow not approved".into());
    }
    let mut remaining = mut_args;
    let mut grants = BTreeMap::new();
    while !remaining.is_empty() {
        let [switch, n, cap, target, epoch, tail @ ..] = remaining else {
            return Err("incomplete grant".into());
        };
        let item = &p["imports"][n];
        let a = &item["artifact"];
        let grant = match switch.as_str() {
            "--allow-clock" if item["kind"] == "clock" => Grant::clock(
                item,
                clock::ClockAuthority::new(
                    a["artifact_sha256"].as_str().ok_or("clock identity")?,
                    BTreeMap::from([(cap.clone(), BTreeSet::from([target.clone()]))]),
                    epoch,
                    64,
                    30000,
                )?,
            )?,
            "--allow-read" if item["kind"] == "read" => Grant::read(
                item,
                file::FileAuthority::new(a, cap, Path::new(target), epoch, 64, 4194304, 30000)?,
            )?,
            _ => return Err("unsupported grant".into()),
        };
        if grants.insert(n.clone(), grant).is_some() {
            return Err("duplicate grant".into());
        }
        remaining = tail;
    }
    let result = Session {
        journal: &journal,
        id,
        approved_sha256: hash,
        timeout: Duration::from_secs(30),
        stop: Stop::default(),
        grants,
    }
    .execute(&source, &bindings)?;
    println!("{result}");
    Ok(i32::from(result["status"] != "succeeded"))
}
