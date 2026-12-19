//! Trusted embedding API for Flow 0.5. No grant constructors are exposed to flow source.
pub mod trust;
use crate::{
    Result, canonical_hash, flow_0_5 as flow, hosted_clock_0_4 as clock,
    hosted_create_0_4 as create,
    hosted_create_store_0_4::{Approval, CreateStore, Outcome, ProgramRequest},
    hosted_file_0_4 as file,
};
use serde_json::{Value as V, json};
use std::{
    collections::BTreeMap,
    fs::{self, File},
    io::{self, Read, Write},
    net::TcpStream,
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    time::{Duration, Instant},
};

fn ioerr(e: io::Error) -> String {
    e.to_string()
}
fn persist(path: &Path, value: &V) -> Result<()> {
    let mut f = File::create_new(path).map_err(ioerr)?;
    f.write_all(value.to_string().as_bytes()).map_err(ioerr)?;
    f.sync_all().map_err(ioerr)?;
    sync_dir(path.parent().ok_or("journal parent")?)
}
fn sync_dir(path: &Path) -> Result<()> {
    #[cfg(unix)]
    File::open(path).and_then(|f| f.sync_all()).map_err(ioerr)?;
    #[cfg(not(unix))]
    let _ = path;
    Ok(())
}
fn load(path: &Path) -> Result<V> {
    let mut bytes = Vec::new();
    File::open(path)
        .map_err(ioerr)?
        .take(16777217)
        .read_to_end(&mut bytes)
        .map_err(ioerr)?;
    if bytes.len() > 16777216 {
        return Err("journal size".into());
    }
    serde_json::from_slice(&bytes).map_err(|e| e.to_string())
}
fn session_path(root: &Path, id: &str) -> Result<PathBuf> {
    if !clock::hex(id, 32) {
        return Err("expected 32 lowercase hex session digits".into());
    }
    Ok(root.join(format!("session-{id}")))
}

/// The trusted operator owns the private directory. Never expose it to a guest provider.
pub struct Journal {
    root: PathBuf,
    quota: u32,
    policy: Option<String>,
}
impl Journal {
    pub fn initialize(root: &Path, quota: u32) -> Result<Self> {
        Self::new_store(root, quota, None)
    }
    fn new_store(root: &Path, quota: u32, policy: Option<String>) -> Result<Self> {
        if !root.is_absolute() || !(1..=100000).contains(&quota) {
            return Err("invalid journal configuration".into());
        }
        fs::create_dir(root).map_err(ioerr)?;
        let config = match policy {
            Some(hash) => json!({"quota":quota,"policy":hash}),
            None => json!(quota),
        };
        persist(&root.join("quota"), &config)?;
        sync_dir(root.parent().ok_or("journal parent")?)?;
        Self::open(root)
    }
    pub fn open(root: &Path) -> Result<Self> {
        if !root.is_absolute() {
            return Err("absolute journal path required".into());
        }
        let config = load(&root.join("quota"))?;
        let (limit, policy) = if config.is_object() {
            let hash = config["policy"]
                .as_str()
                .filter(|h| clock::hex(h, 64))
                .ok_or("invalid journal policy")?;
            (&config["quota"], Some(hash.to_owned()))
        } else {
            (&config, None)
        };
        let quota = limit
            .as_u64()
            .filter(|n| (1..=100000).contains(n))
            .ok_or("quota")? as u32;
        Ok(Self {
            root: root.to_owned(),
            quota,
            policy,
        })
    }
    fn start(&self, id: &str, hash: &str) -> Result<PathBuf> {
        let dir = session_path(&self.root, id)?;
        fs::create_dir(&dir).map_err(ioerr)?;
        sync_dir(&self.root)?;
        persist(&dir.join("program"), &json!(hash))?;
        Ok(dir)
    }
    fn reserve(&self, id: &str, dir: &Path, index: usize, name: &str) -> Result<()> {
        // Serialize allocation across processes. Never remove a charged slot.
        let lock = File::open(self.root.join("quota")).map_err(ioerr)?;
        fs2::FileExt::try_lock_exclusive(&lock).map_err(ioerr)?;
        let slot = |n: u32| self.root.join(format!("charge-{n}"));
        let (mut lo, mut hi) = (0, self.quota);
        while lo < hi {
            let mid = lo + (hi - lo) / 2;
            if slot(mid).try_exists().map_err(ioerr)? {
                lo = mid + 1
            } else {
                hi = mid
            }
        }
        if lo >= self.quota {
            return Err("persistent quota exceeded".into());
        }
        let ticket = json!({"session":id,"seq":index,"import":name,"charge":lo});
        persist(&slot(lo), &ticket)?;
        persist(&dir.join(format!("{index}.intent")), &ticket)
    }
    /// Null receipt means no confirmed result. This method never retries an effect.
    pub fn recover(&self, id: &str) -> Result<V> {
        let dir = session_path(&self.root, id)?;
        let program = load(&dir.join("program"))?;
        let mut events = vec![];
        for n in 0..128 {
            let intent = dir.join(format!("{n}.intent"));
            if !intent.try_exists().map_err(ioerr)? {
                break;
            }
            let ticket = load(&intent)?;
            let slot = ticket["charge"]
                .as_u64()
                .filter(|q| *q < self.quota as u64)
                .ok_or("invalid journal charge")?;
            if ticket["session"] != id
                || ticket["seq"] != n
                || ticket != load(&self.root.join(format!("charge-{slot}")))?
            {
                return Err("journal charge mismatch".into());
            }
            let result = dir.join(format!("{n}.receipt"));
            let receipt = if result.try_exists().map_err(ioerr)? {
                load(&result)?
            } else {
                V::Null
            };
            events.push(json!({"ticket":ticket,"receipt":receipt}));
        }
        Ok(json!({"program_sha256":program,"events":events}))
    }
    /// Verify a complete journal against the source without invoking any grant.
    pub fn replay(&self, id: &str, source: &str, bindings: &V) -> Result<V> {
        let p = compile(source, bindings)?;
        let trace = self.recover(id)?;
        if trace["program_sha256"] != identity(&p)? {
            return Err("different flow".into());
        }
        let events = trace["events"]
            .as_array()
            .unwrap()
            .iter()
            .map(|row| {
                if row["receipt"].is_null() {
                    return Err("unconfirmed effect".to_string());
                }
                Ok(json!({"import":row["ticket"]["import"],"receipt":row["receipt"]}))
            })
            .collect::<Result<Vec<_>>>()?;
        flow::execute(&p, &events)
    }
}

#[derive(Default, Clone)]
pub struct Stop(Arc<AtomicBool>);
impl Stop {
    pub fn cancel(&self) {
        self.0.store(true, Ordering::Release);
    }
    fn stopped(&self) -> bool {
        self.0.load(Ordering::Acquire)
    }
}
struct Budget<'a> {
    stop: &'a Stop,
    until: Instant,
}
impl Budget<'_> {
    fn check(&self) -> std::result::Result<(), &'static str> {
        if self.stop.stopped() {
            Err("cancelled")
        } else if Instant::now() >= self.until {
            Err("timeout")
        } else {
            Ok(())
        }
    }
    fn wait(&self) -> std::result::Result<(), &'static str> {
        self.check()?;
        std::thread::sleep(Duration::from_millis(5));
        self.check()
    }
}

enum Provider {
    Clock(clock::ClockAuthority),
    Read(file::FileAuthority),
    Create {
        store: CreateStore,
        approval: Box<Approval>,
        session: String,
        nonce: String,
        prepared: V,
        cached: Option<V>,
    },
    Process(Option<(PathBuf, Vec<String>, PathBuf)>),
    Network(Option<TcpStream>),
}
/// Grants bind the canonical import including arguments. Commands and endpoints stay on the host.
pub struct Grant {
    hash: String,
    kind: &'static str,
    provider: Provider,
}
impl Grant {
    fn bind(item: &V, kind: &'static str, provider: Provider) -> Result<Self> {
        if item["kind"] != kind {
            return Err("provider kind".into());
        }
        Ok(Self {
            hash: canonical_hash(item)?,
            kind,
            provider,
        })
    }
    pub fn clock(item: &V, authority: clock::ClockAuthority) -> Result<Self> {
        Self::bind(item, "clock", Provider::Clock(authority))
    }
    pub fn read(item: &V, authority: file::FileAuthority) -> Result<Self> {
        Self::bind(item, "read", Provider::Read(authority))
    }
    pub fn process(item: &V, exe: &Path, args: Vec<String>, cwd: &Path) -> Result<Self> {
        let ext = exe
            .extension()
            .and_then(|s| s.to_str())
            .unwrap_or("")
            .to_ascii_lowercase();
        if !exe.is_absolute()
            || !cwd.is_absolute()
            || matches!(ext.as_str(), "bat" | "cmd")
            || args.len() > 31
            || args.iter().any(|a| a.len() > 4096 || a.contains('\0'))
        {
            return Err("invalid host command".into());
        }
        Self::bind(
            item,
            "process",
            Provider::Process(Some((exe.to_owned(), args, cwd.to_owned()))),
        )
    }
    pub fn network(item: &V, stream: TcpStream) -> Result<Self> {
        stream.peer_addr().map_err(ioerr)?;
        stream.set_nonblocking(true).map_err(ioerr)?;
        Self::bind(item, "network", Provider::Network(Some(stream)))
    }
    pub fn create(
        item: &V,
        store: CreateStore,
        session: &str,
        nonce: &str,
        approved_intent: &str,
    ) -> Result<Self> {
        let (a, args) = (&item["artifact"], &item["arguments"]);
        if item["kind"] != "create" || !clock::hex(session, 32) || !clock::hex(nonce, 32) {
            return Err("create grant".into());
        }
        let outcome = create::prepare(a, args)?;
        if outcome["status"] != "succeeded"
            || create::intent(a, args, &outcome, session, nonce)? != approved_intent
        {
            return Err("create intent not approved".into());
        }
        let (approval, prepared) = store
            .approve_scoped_program(
                nonce,
                a["target"]["path"].as_str().ok_or("path")?,
                ProgramRequest {
                    kernel: &a["kernel"],
                    entrypoint: &a["entrypoint"],
                    arguments: args,
                    limits: &a["limits"],
                },
                Duration::from_secs(60),
                a["artifact_sha256"].as_str(),
            )
            .map_err(ioerr)?;
        if prepared != outcome || approval.intent_sha256() != approved_intent {
            return Err("create intent mismatch".into());
        }
        Self::bind(
            item,
            "create",
            Provider::Create {
                store,
                approval: Box::new(approval),
                session: session.into(),
                nonce: nonce.into(),
                prepared,
                cached: None,
            },
        )
    }
    fn invoke(&mut self, item: &V, budget: &Budget<'_>) -> Result<V> {
        let (a, args) = (&item["artifact"], &item["arguments"]);
        let raw = match &mut self.provider {
            Provider::Clock(auth) => return clock::execute(a, args, auth),
            Provider::Read(auth) => return file::execute(a, args, auth),
            Provider::Create {
                store,
                approval,
                session,
                nonce,
                prepared,
                cached,
            } => {
                if let Some(receipt) = cached {
                    return Ok(receipt.clone());
                }
                let status = match store.apply(approval).unwrap_or(Outcome::Uncertain) {
                    Outcome::Created => "created",
                    Outcome::Conflict => "conflict",
                    Outcome::Uncertain => "uncertain",
                };
                let r = create::receipt_from_prepared(a, args, session, nonce, status, prepared)?;
                *cached = Some(r.clone());
                return Ok(r);
            }
            Provider::Process(job) => job
                .take()
                .ok_or("consumed")
                .and_then(|(exe, args, cwd)| process(exe, args, cwd, budget)),
            Provider::Network(stream) => stream
                .take()
                .ok_or("consumed")
                .and_then(|s| exchange(s, a["request"].as_u64().unwrap(), budget)),
        };
        let mut r = json!({"schema":"ailig.resource-receipt/0.5","artifact_sha256":a["artifact_sha256"],
          "arguments":[],"status":if raw.is_ok(){"succeeded"}else{"failed"},"value":raw.ok(),"error":raw.err()});
        r["receipt_sha256"] = json!(canonical_hash(&r)?);
        Ok(r)
    }
}
type Observation = std::result::Result<u64, &'static str>;
fn process(exe: PathBuf, args: Vec<String>, cwd: PathBuf, budget: &Budget<'_>) -> Observation {
    budget.check()?;
    let mut child = Command::new(exe)
        .args(args)
        .current_dir(cwd)
        .env_clear()
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|_| "io_error")?;
    loop {
        let cause = match child.try_wait() {
            Ok(Some(status)) => return status.code().map(|v| v as u32 as u64).ok_or("terminated"),
            Ok(None) => match budget.wait() {
                Ok(()) => continue,
                Err(e) => e,
            },
            Err(_) => "io_error",
        };
        let _ = child.kill();
        child.wait().map_err(|_| "io_error")?;
        return Err(cause);
    }
}
fn exchange(mut stream: TcpStream, value: u64, budget: &Budget<'_>) -> Observation {
    let request = value.to_be_bytes();
    let mut answer = [0; 8];
    let (mut sent, mut got) = (0, 0);
    while got < 8 {
        budget.check()?;
        let sending = sent < 8;
        let r = if sending {
            stream.write(&request[sent..])
        } else {
            stream.read(&mut answer[got..])
        };
        match r {
            Ok(0) => return Err(if sending { "io_error" } else { "short_reply" }),
            Ok(n) if sending => sent += n,
            Ok(n) => got += n,
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => budget.wait()?,
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(_) => return Err("io_error"),
        }
    }
    Ok(u64::from_be_bytes(answer))
}

/// Compile without granting authority. The operator must independently review the returned program.
pub fn compile(source: &str, bindings: &V) -> Result<V> {
    if source.len() > 65536 || bindings.to_string().len() > 4194304 {
        return Err("input limit".into());
    }
    flow::compile(source, bindings)
}
pub fn identity(program: &V) -> Result<String> {
    canonical_hash(program)
}
pub struct Session<'a> {
    pub journal: &'a Journal,
    pub id: &'a str,
    pub approved_sha256: &'a str,
    pub timeout: Duration,
    pub stop: Stop,
    pub grants: BTreeMap<String, Grant>,
}
impl Session<'_> {
    pub fn execute(self, source: &str, bindings: &V) -> Result<V> {
        self.dispatch(source, bindings, None)
    }
    fn dispatch(mut self, source: &str, bindings: &V, signed: Option<&V>) -> Result<V> {
        if self.journal.policy.is_some() != signed.is_some() {
            return Err("journal admission mode mismatch".into());
        }
        let p = compile(source, bindings)?;
        let hash = identity(&p)?;
        if hash != self.approved_sha256
            || self.timeout.is_zero()
            || self.timeout > Duration::from_secs(60)
        {
            return Err("flow approval or timeout".into());
        }
        for (name, item) in p["imports"].as_object().unwrap() {
            let grant = self.grants.get(name).ok_or("missing host grant")?;
            if grant.kind != item["kind"] || grant.hash != canonical_hash(item)? {
                return Err("grant mismatch".into());
            }
        }
        let budget = Budget {
            stop: &self.stop,
            until: Instant::now() + self.timeout,
        };
        budget.check()?;
        let dir = self.journal.start(self.id, &hash)?;
        if let Some(ticket) = signed {
            persist(&dir.join("approval"), ticket)?;
        }
        let mut seq = 0;
        flow::evaluate(&p, |name, item| {
            budget.check()?;
            if let Some(ticket) = signed {
                trust::admit(&ticket["manifest"], name, &self.grants[name])?;
            }
            self.journal.reserve(self.id, &dir, seq, name)?;
            if let Some(ticket) = signed {
                trust::window(&ticket["manifest"], trust::now()?)?;
            }
            budget.check()?;
            let r = self
                .grants
                .get_mut(name)
                .ok_or("grant")?
                .invoke(item, &budget)?;
            if r.to_string().len() > 16777216 {
                return Err("receipt limit".into());
            }
            let pending = dir.join(format!("{seq}.pending"));
            persist(&pending, &r)?;
            fs::rename(pending, dir.join(format!("{seq}.receipt"))).map_err(ioerr)?;
            sync_dir(&dir)?;
            seq += 1;
            budget.check()?;
            Ok(json!({"import":name,"receipt":r}))
        })
    }
}
