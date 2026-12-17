//! Read-only, handle-anchored file observations; replay is independent of I/O.
use crate::hosted_clock_0_4::{exact, hex, name, nodes, parameters};
use crate::{
    Result, canonical_hash, execute_structured_linked_module_outcome_0_3,
    validate_structured_linked_execution_limits_0_3, validate_structured_linked_module_0_3,
    validate_typed_runtime_value_0_3,
};
#[cfg(unix)]
use cap_fs_ext::OpenOptionsSyncExt;
use cap_std::fs::{Dir, OpenOptions};
use serde_json::{Value, json};
use std::{
    collections::BTreeMap,
    fs,
    io::{self, BufRead, Read, Write},
    path::Path,
    sync::{Arc, Mutex},
    time::{Duration, Instant},
};

pub const MAX_FILE: u64 = 1_048_576;
pub const MAX_TOTAL: u64 = 4_194_304;
const FAILURES: [&str; 14] = [
    "authority_denied",
    "revoked",
    "cancelled",
    "expired",
    "call_budget_exceeded",
    "byte_budget_exceeded",
    "not_found",
    "not_regular",
    "size_exceeded",
    "access_denied",
    "io_error",
    "backend_timeout",
    "backend_unavailable",
    "backend_protocol_error",
];

pub fn safe_path(path: &str) -> bool {
    !path.is_empty()
        && path.len() <= 1024
        && path
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"_./-".contains(&b))
        && path.split('/').all(|part| {
            let stem = part.split('.').next().unwrap_or("").to_ascii_lowercase();
            let device = matches!(stem.as_str(), "con" | "prn" | "aux" | "nul")
                || (stem.len() == 4
                    && (stem.starts_with("com") || stem.starts_with("lpt"))
                    && stem.as_bytes()[3].is_ascii_digit());
            !part.is_empty() && part != "." && part != ".." && !part.ends_with('.') && !device
        })
}

pub fn validate_artifact(artifact: &Value) -> Result<()> {
    exact(
        artifact,
        &[
            "schema",
            "kernel",
            "entrypoint",
            "bindings",
            "limits",
            "read_only",
            "artifact_sha256",
        ],
    )?;
    if artifact["schema"] != "ailig.hosted-file-artifact/0.4" || artifact["read_only"] != true {
        return Err("unsupported hosted file artifact".into());
    }
    validate_structured_linked_module_0_3(&artifact["kernel"])?;
    validate_structured_linked_execution_limits_0_3(&artifact["limits"])?;
    if artifact["kernel"]["interface"]["profile"] != "hosted"
        || !artifact["kernel"]["entrypoints"]
            .as_array()
            .unwrap()
            .contains(&artifact["entrypoint"])
    {
        return Err("file observations require exported hosted kernel".into());
    }
    let bindings = artifact["bindings"]
        .as_array()
        .ok_or("invalid file bindings")?;
    if bindings.is_empty() || bindings.len() > 64 || bindings.len() != parameters(artifact).len() {
        return Err("file binding count differs".into());
    }
    let types = nodes(artifact);
    let (mut args, mut reads, mut reservation) = (0, 0, 0);
    for (binding, parameter) in bindings.iter().zip(parameters(artifact)) {
        if binding["kind"] == "file-read" {
            exact(binding, &["kind", "capability", "path", "max_bytes"])?;
            if !binding["capability"].as_str().is_some_and(name)
                || !binding["path"].as_str().is_some_and(safe_path)
            {
                return Err("invalid file import path/capability".into());
            }
            let max = binding["max_bytes"]
                .as_u64()
                .filter(|m| *m <= MAX_FILE)
                .ok_or("invalid file bound")?;
            if types[parameter["type_sha256"].as_str().unwrap()]
                != json!({"kind":"bytes","max_bytes":max})
            {
                return Err("file import must match bounded bytes parameter".into());
            }
            reservation += max + 1;
            reads += 1;
        } else {
            exact(binding, &["kind", "index"])?;
            if binding["kind"] != "argument" || binding["index"].as_u64() != Some(args) {
                return Err("file arguments must be consecutive".into());
            }
            args += 1;
        }
    }
    if reads == 0 || reservation > MAX_TOTAL {
        return Err("invalid aggregate file capacity".into());
    }
    let mut unsigned = artifact.clone();
    unsigned.as_object_mut().unwrap().remove("artifact_sha256");
    if artifact["artifact_sha256"] != canonical_hash(&unsigned)? {
        return Err("file artifact identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn preflight(artifact: &Value, arguments: &Value) -> Result<()> {
    validate_artifact(artifact)?;
    let args = arguments.as_array().ok_or("file arguments must be array")?;
    let bindings = artifact["bindings"].as_array().unwrap();
    if args.len() != bindings.iter().filter(|b| b["kind"] == "argument").count() {
        return Err("file argument count differs".into());
    }
    let types = nodes(artifact);
    for (binding, parameter) in bindings.iter().zip(parameters(artifact)) {
        if binding["kind"] == "argument" {
            let arg = &args[binding["index"].as_u64().unwrap() as usize];
            exact(arg, &["type_sha256", "value"])?;
            if arg["type_sha256"] != parameter["type_sha256"] {
                return Err("file argument type differs".into());
            }
            validate_typed_runtime_value_0_3(
                &arg["value"],
                &types[parameter["type_sha256"].as_str().unwrap()],
            )?;
        }
    }
    Ok(())
}

pub fn replay(
    artifact: &Value,
    arguments: &Value,
    observations: &Value,
    failure: &Value,
) -> Result<Value> {
    preflight(artifact, arguments)?;
    let imports: Vec<_> = artifact["bindings"]
        .as_array()
        .unwrap()
        .iter()
        .enumerate()
        .filter(|(_, b)| b["kind"] == "file-read")
        .collect();
    let observed = observations.as_array().ok_or("invalid file observations")?;
    if observed.len() > imports.len() {
        return Err("too many file observations".into());
    }
    let mut epoch = None;
    for (value, (index, binding)) in observed.iter().zip(&imports) {
        exact(
            value,
            &[
                "binding",
                "capability",
                "operation",
                "path",
                "epoch",
                "value",
            ],
        )?;
        if value["binding"].as_u64() != Some(*index as u64)
            || value["operation"] != "file.read"
            || value["capability"] != binding["capability"]
            || value["path"] != binding["path"]
        {
            return Err("file observation differs from import".into());
        }
        let current = value["epoch"]
            .as_str()
            .filter(|e| hex(e, 32))
            .ok_or("invalid file epoch")?;
        if epoch.is_some_and(|e| e != current) {
            return Err("file observations mix epochs".into());
        }
        epoch = Some(current);
        validate_typed_runtime_value_0_3(
            &value["value"],
            &json!({"kind":"bytes","max_bytes":binding["max_bytes"]}),
        )?;
    }
    if failure.is_null() {
        if observed.len() != imports.len() {
            return Err("missing file observations".into());
        }
    } else {
        exact(failure, &["binding", "code"])?;
        if observed.len() == imports.len()
            || failure["binding"].as_u64() != Some(imports[observed.len()].0 as u64)
            || !failure["code"]
                .as_str()
                .is_some_and(|s| FAILURES.contains(&s))
        {
            return Err("invalid file terminal failure".into());
        }
    }
    let mut kernel = Value::Null;
    if failure.is_null() {
        let by_index: BTreeMap<_, _> = observed
            .iter()
            .map(|v| (v["binding"].as_u64().unwrap() as usize, v))
            .collect();
        let values: Vec<_> = artifact["bindings"]
            .as_array()
            .unwrap()
            .iter()
            .zip(parameters(artifact))
            .enumerate()
            .map(|(i, (b, p))| {
                if b["kind"] == "argument" {
                    arguments[b["index"].as_u64().unwrap() as usize].clone()
                } else {
                    json!({"type_sha256":p["type_sha256"],"value":by_index[&i]["value"]})
                }
            })
            .collect();
        kernel = execute_structured_linked_module_outcome_0_3(
            &artifact["kernel"],
            &artifact["entrypoint"],
            &json!(values),
            &artifact["limits"],
        )?;
    }
    let mut receipt = json!({"schema":"ailig.hosted-file-receipt/0.4","artifact_sha256":artifact["artifact_sha256"],
        "arguments":arguments,"observations":observations,"terminal_failure":failure,
        "status":if kernel["status"] == "succeeded" {"succeeded"} else {"failed"},"kernel_outcome":kernel,"read_only":false});
    receipt["receipt_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}

pub fn validate_receipt(artifact: &Value, receipt: &Value) -> Result<()> {
    exact(
        receipt,
        &[
            "schema",
            "artifact_sha256",
            "arguments",
            "observations",
            "terminal_failure",
            "status",
            "kernel_outcome",
            "read_only",
            "receipt_sha256",
        ],
    )?;
    if *receipt
        != replay(
            artifact,
            &receipt["arguments"],
            &receipt["observations"],
            &receipt["terminal_failure"],
        )?
    {
        return Err("file receipt mismatch".into());
    }
    Ok(())
}

struct State {
    remaining: u64,
    bytes: u64,
    revoked: bool,
    cancelled: bool,
}
#[derive(Clone)]
pub struct FileAuthority {
    configured_root: std::path::PathBuf,
    artifact: Arc<Value>,
    root: Arc<Dir>,
    capability: String,
    epoch: String,
    start: Instant,
    ttl: Duration,
    state: Arc<Mutex<State>>,
}
impl FileAuthority {
    pub(crate) fn flow_scope(&self) -> Result<Value> {
        let state = self.state.lock().map_err(|_| "file authority poisoned")?;
        if state.cancelled || state.revoked || self.start.elapsed() >= self.ttl {
            return Err("inactive file grant".into());
        }
        Ok(
            json!({"artifact":self.artifact["artifact_sha256"],"epoch":self.epoch,
                  "root":self.configured_root.to_str().ok_or("non-UTF8 root")?,
                  "capability":self.capability,"calls":state.remaining,
                  "bytes":state.bytes,"ttl_ms":self.ttl.as_millis()}),
        )
    }
    pub fn new(
        artifact: &Value,
        capability: &str,
        root: &Path,
        epoch: &str,
        calls: u64,
        bytes: u64,
        ttl_ms: u64,
    ) -> Result<Self> {
        validate_artifact(artifact)?;
        if !name(capability)
            || !root.is_absolute()
            || !hex(epoch, 32)
            || calls > 64
            || bytes > MAX_TOTAL
            || !(1..=60000).contains(&ttl_ms)
        {
            return Err("invalid file authority configuration".into());
        }
        let configured_root = root.to_owned();
        let root = Dir::open_ambient_dir(root, cap_std::ambient_authority())
            .map_err(|_| "file root unavailable")?;
        Ok(Self {
            configured_root,
            artifact: Arc::new(artifact.clone()),
            root: Arc::new(root),
            capability: capability.to_owned(),
            epoch: epoch.to_owned(),
            start: Instant::now(),
            ttl: Duration::from_millis(ttl_ms),
            state: Arc::new(Mutex::new(State {
                remaining: calls,
                bytes,
                revoked: false,
                cancelled: false,
            })),
        })
    }
    pub fn revoke(&self) -> Result<()> {
        self.state
            .lock()
            .map_err(|_| "file authority poisoned")?
            .revoked = true;
        Ok(())
    }
    pub fn cancel(&self) -> Result<()> {
        self.state
            .lock()
            .map_err(|_| "file authority poisoned")?
            .cancelled = true;
        Ok(())
    }
    fn interrupted(&self) -> std::result::Result<(), &'static str> {
        let state = self.state.lock().map_err(|_| "io_error")?;
        if state.cancelled {
            Err("cancelled")
        } else if state.revoked {
            Err("revoked")
        } else {
            Ok(())
        }
    }
    fn read_binding(
        &self,
        artifact: &str,
        index: usize,
    ) -> std::result::Result<Value, &'static str> {
        let binding = self.artifact["bindings"]
            .get(index)
            .ok_or("authority_denied")?;
        if artifact != self.artifact["artifact_sha256"]
            || binding["kind"] != "file-read"
            || binding["capability"] != self.capability
        {
            return Err("authority_denied");
        }
        let max = binding["max_bytes"].as_u64().unwrap();
        {
            let mut state = self.state.lock().map_err(|_| "io_error")?;
            if state.cancelled {
                return Err("cancelled");
            }
            if state.revoked {
                return Err("revoked");
            }
            if self.start.elapsed() >= self.ttl {
                return Err("expired");
            }
            if state.remaining == 0 {
                return Err("call_budget_exceeded");
            }
            if state.bytes < max + 1 {
                return Err("byte_budget_exceeded");
            }
            state.remaining -= 1;
            state.bytes -= max + 1;
        }
        let mut options = OpenOptions::new();
        options.read(true);
        #[cfg(unix)]
        options.nonblock(true);
        let mut file = self
            .root
            .open_with(binding["path"].as_str().unwrap(), &options)
            .map_err(io_code)?;
        let metadata = file.metadata().map_err(io_code)?;
        if !metadata.is_file() {
            return Err("not_regular");
        }
        if metadata.len() > max {
            return Err("size_exceeded");
        }
        let mut bytes = Vec::new();
        let mut chunk = [0u8; 16384];
        while bytes.len() as u64 <= max {
            self.interrupted()?;
            let capacity = chunk.len().min((max + 1 - bytes.len() as u64) as usize);
            let count = file.read(&mut chunk[..capacity]).map_err(io_code)?;
            if count == 0 {
                break;
            }
            bytes.extend_from_slice(&chunk[..count]);
        }
        self.interrupted()?;
        if bytes.len() as u64 > max {
            return Err("size_exceeded");
        }
        Ok(
            json!({"binding":index,"capability":binding["capability"],"operation":"file.read","path":binding["path"],
            "epoch":self.epoch,"value":{"bytes":crate::bounded_executor_0_3::encode_base64url(&bytes)}}),
        )
    }
}

fn io_code(error: io::Error) -> &'static str {
    match error.kind() {
        io::ErrorKind::NotFound => "not_found",
        io::ErrorKind::PermissionDenied => "access_denied",
        _ => "io_error",
    }
}
pub fn execute(artifact: &Value, arguments: &Value, authority: &FileAuthority) -> Result<Value> {
    preflight(artifact, arguments)?;
    let mut observations = Vec::new();
    let mut failure = Value::Null;
    for (index, binding) in artifact["bindings"].as_array().unwrap().iter().enumerate() {
        if binding["kind"] == "file-read" {
            match authority.read_binding(artifact["artifact_sha256"].as_str().unwrap(), index) {
                Ok(value) => observations.push(value),
                Err(code) => {
                    failure = json!({"binding":index,"code":code});
                    break;
                }
            }
        }
    }
    replay(artifact, arguments, &json!(observations), &failure)
}

fn read(path: &str) -> Result<Value> {
    serde_json::from_slice(&fs::read(path).map_err(|_| "cannot read file ABI input")?)
        .map_err(|_| "invalid file ABI JSON".into())
}
fn serve(authority: &FileAuthority) -> Result<()> {
    let mut output = io::stdout().lock();
    writeln!(output,"{}",json!({"ready":true,"artifact_sha256":authority.artifact["artifact_sha256"],"epoch":authority.epoch})).map_err(|_| "provider output failed")?;
    output.flush().map_err(|_| "provider output failed")?;
    let mut input = io::stdin().lock();
    loop {
        let mut line = Vec::new();
        let count = (&mut input)
            .take(8193)
            .read_until(b'\n', &mut line)
            .map_err(|_| "provider input failed")?;
        if count == 0 {
            break;
        }
        if line.len() > 8192 || line.last() != Some(&b'\n') {
            return Err("invalid provider request size".into());
        }
        let request: Value =
            serde_json::from_slice(&line).map_err(|_| "invalid provider request")?;
        exact(&request, &["schema", "artifact_sha256", "binding"])?;
        if request["schema"] != "ailig.file-provider-request/0.4" {
            return Err("invalid provider schema".into());
        }
        let sha = request["artifact_sha256"]
            .as_str()
            .ok_or("invalid provider artifact identity")?;
        let index = request["binding"]
            .as_u64()
            .filter(|i| *i < 64)
            .ok_or("invalid provider binding")? as usize;
        let (observation, failure) = match authority.read_binding(sha, index) {
            Ok(v) => (v, Value::Null),
            Err(code) => (Value::Null, json!(code)),
        };
        writeln!(output,"{}",json!({"schema":"ailig.file-provider-response/0.4","artifact_sha256":sha,"binding":index,"observation":observation,"failure":failure})).map_err(|_| "provider output failed")?;
        output.flush().map_err(|_| "provider output failed")?;
    }
    Ok(())
}
pub fn cli(args: &[String]) -> Result<i32> {
    match args {
        [cmd, path] if cmd == "check" => { validate_artifact(&read(path)?)?; println!("{{\"valid\":true}}"); }
        [cmd, path, receipt] if cmd == "replay" => {let value = read(receipt)?; validate_receipt(&read(path)?, &value)?; println!("{value}");}
        [cmd, path, arguments, flag, cap, root, epoch] if cmd == "run" && flag == "--allow-read" => {
            let artifact = read(path)?; let arguments = if Path::new(arguments).is_file() {read(arguments)?} else {serde_json::from_str(arguments).map_err(|_| "invalid file arguments")?};
            preflight(&artifact, &arguments)?;
            let authority = FileAuthority::new(&artifact, cap, Path::new(root), epoch, 64, MAX_TOTAL, 5000)?;
            println!("{}", execute(&artifact, &arguments, &authority)?);
        }
        [cmd, path, cap, root, epoch, calls, bytes, ttl] if cmd == "serve" => {
            let authority = FileAuthority::new(&read(path)?, cap, Path::new(root), epoch,
                calls.parse().map_err(|_| "invalid call budget")?, bytes.parse().map_err(|_| "invalid byte budget")?, ttl.parse().map_err(|_| "invalid lease")?)?;
            serve(&authority)?;
        }
        _ => return Err("usage: ailig hosted-files check ARTIFACT | replay ARTIFACT RECEIPT | run ARTIFACT ARGUMENTS --allow-read CAP ROOT EPOCH_HEX32".into()),
    }
    Ok(0)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};
    static NEXT: AtomicU64 = AtomicU64::new(0);
    fn fixture(calls: u64, bytes: u64) -> (FileAuthority, std::path::PathBuf) {
        let artifact: Value =
            serde_json::from_str(include_str!("../../examples/hosted_file_artifact_0_4.json"))
                .unwrap();
        let root = std::env::temp_dir().canonicalize().unwrap().join(format!(
            "ailig-file-read-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&root).unwrap();
        fs::write(root.join("input.txt"), b"hello").unwrap();
        let a = FileAuthority::new(
            &artifact,
            "workspace",
            &root,
            &"1".repeat(32),
            calls,
            bytes,
            60000,
        )
        .unwrap();
        (a, root)
    }
    fn cleanup(root: &Path) {
        let target = root.canonicalize().unwrap();
        let parent = std::env::temp_dir().canonicalize().unwrap();
        assert_eq!(Some(parent.as_path()), target.parent());
        assert!(
            target
                .file_name()
                .unwrap()
                .to_str()
                .unwrap()
                .starts_with("ailig-file-read-")
        );
        fs::remove_dir_all(target).unwrap();
    }
    #[test]
    fn native_authority_binding_revocation_and_byte_reservation() {
        let (a, root) = fixture(4, 17);
        let sha = a.artifact["artifact_sha256"].as_str().unwrap();
        assert_eq!(Err("authority_denied"), a.read_binding(&"0".repeat(64), 0));
        assert!(a.read_binding(sha, 0).is_ok());
        assert_eq!(Err("byte_budget_exceeded"), a.read_binding(sha, 0));
        a.revoke().unwrap();
        assert_eq!(Err("revoked"), a.read_binding(sha, 0));
        a.cancel().unwrap();
        assert_eq!(Err("cancelled"), a.read_binding(sha, 0));
        drop(a);
        cleanup(&root);
    }
    #[test]
    fn native_concurrent_reads_share_one_finite_counter() {
        let (a, root) = fixture(4, MAX_TOTAL);
        let threads: Vec<_> = (0..24)
            .map(|_| {
                let a = a.clone();
                std::thread::spawn(move || {
                    a.read_binding(a.artifact["artifact_sha256"].as_str().unwrap(), 0)
                        .is_ok()
                })
            })
            .collect();
        assert_eq!(
            4,
            threads
                .into_iter()
                .map(|t| u32::from(t.join().unwrap()))
                .sum::<u32>()
        );
        drop(a);
        cleanup(&root);
    }
}
