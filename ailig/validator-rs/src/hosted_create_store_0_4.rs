//! Host-only create-new primitive. No guest ABI or serialized approval authority.
use cap_std::fs::{Dir, OpenOptions};
use fs2::FileExt;
use std::{
    fs::File,
    io::{self, Read, Write},
    path::Path,
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, Ordering},
    },
    time::{Duration, Instant},
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Outcome {
    Created,
    Conflict,
    Uncertain,
}

/// Opaque operator approval, usable only by its issuing live store.
pub struct Approval {
    issuer: Arc<()>,
    session: String,
    nonce: String,
    path: String,
    bytes: Vec<u8>,
    expires: Instant,
    intent_sha256: String,
}

impl Approval {
    /// Identity of the private grant, not a transferable authorization token.
    pub fn intent_sha256(&self) -> &str {
        &self.intent_sha256
    }
}

/// A host-approved pure computation; this does not grant filesystem access.
pub struct ProgramRequest<'a> {
    pub kernel: &'a serde_json::Value,
    pub entrypoint: &'a serde_json::Value,
    pub arguments: &'a serde_json::Value,
    pub limits: &'a serde_json::Value,
}

#[derive(Clone, Copy)]
pub struct CreateBudget {
    pub max_approvals: u32,
    pub max_content_bytes: u64,
}
impl Default for CreateBudget {
    fn default() -> Self {
        Self {
            max_approvals: 64,
            max_content_bytes: 4_194_304,
        }
    }
}

pub struct CreateStore {
    pub(crate) roots: (std::path::PathBuf, std::path::PathBuf),
    active: AtomicBool,
    remaining: Mutex<CreateBudget>,
    issuer: Arc<()>,
    operation: Mutex<()>,
    root: Dir,
    state: Dir,
    session: String,
    _lock: File,
}

fn invalid() -> io::Error {
    io::Error::other("invalid create-store state or approval")
}
fn token(s: &str) -> bool {
    s.len() == 32
        && s.bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
}
#[cfg(test)]
fn crash_at(phase: &str) {
    if std::env::var("AILIG_CREATE_TEST_CRASH").as_deref() == Ok(phase) {
        std::process::exit(73);
    }
}
fn exclusive(dir: &Dir, name: &str, bytes: &[u8]) -> io::Result<()> {
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    let mut f = dir.open_with(name, &options)?;
    f.write_all(bytes)?;
    f.sync_all()?;
    // Dir may hold O_PATH on Linux: duplicating that descriptor cannot fsync.
    // Open this same directory read-only relative to its retained handle.
    #[cfg(unix)]
    dir.open(".")?.sync_all()?;
    Ok(())
}

impl CreateStore {
    /// Both directories are trusted host configuration, pre-existing and private
    /// from untrusted writers. They must be disjoint and on the same filesystem.
    pub fn open(root: &Path, state: &Path, session: &str) -> io::Result<Self> {
        Self::open_with_budget(root, state, session, CreateBudget::default())
    }

    pub fn open_with_budget(
        root: &Path,
        state: &Path,
        session: &str,
        budget: CreateBudget,
    ) -> io::Result<Self> {
        if !token(session)
            || budget.max_approvals == 0
            || budget.max_approvals > 64
            || budget.max_content_bytes > 4_194_304
        {
            return Err(invalid());
        }
        let root_path = root.canonicalize()?;
        let state_path = state.canonicalize()?;
        if root_path.starts_with(&state_path) || state_path.starts_with(&root_path) {
            return Err(invalid());
        }
        let roots = (root_path.clone(), state_path.clone());
        let root = Dir::open_ambient_dir(root_path, cap_std::ambient_authority())?;
        let state = Dir::open_ambient_dir(state_path, cap_std::ambient_authority())?;
        let mut options = OpenOptions::new();
        options.read(true).write(true).create(true);
        let lock = state.open_with("lock", &options)?.into_std();
        lock.try_lock_exclusive()?;
        exclusive(&state, &format!("session-{session}"), b"live-session-v1")?;
        Ok(Self {
            roots,
            active: AtomicBool::new(true),
            remaining: Mutex::new(budget),
            issuer: Arc::new(()),
            operation: Mutex::new(()),
            root,
            state,
            session: session.into(),
            _lock: lock,
        })
    }

    /// Nonblocking admission revocation; cannot interrupt a running OS syscall.
    pub fn revoke(&self) {
        self.active.store(false, Ordering::Release);
    }
    pub fn cancel(&self) {
        self.revoke();
    }

    /// Trusted operator call; never call automatically on a guest request.
    /// A nonce cannot be issued twice, even if its earlier attempt failed.
    pub fn approve_once(
        &self,
        nonce: &str,
        path: &str,
        bytes: &[u8],
        ttl: Duration,
    ) -> io::Result<Approval> {
        self.approve_bound(nonce, path, bytes, ttl, serde_json::Value::Null)
    }

    /// Explicit operator approval of an exact pure computation. No guest code
    /// runs with filesystem authority. Failed/non-bytes output issues no grant.
    pub fn approve_program(
        &self,
        nonce: &str,
        path: &str,
        request: ProgramRequest<'_>,
        ttl: Duration,
    ) -> io::Result<(Approval, serde_json::Value)> {
        self.approve_scoped_program(nonce, path, request, ttl, None)
    }

    /// Host wrapper may bind its validated artifact identity as an extra scope.
    pub fn approve_scoped_program(
        &self,
        nonce: &str,
        path: &str,
        request: ProgramRequest<'_>,
        ttl: Duration,
        artifact_sha256: Option<&str>,
    ) -> io::Result<(Approval, serde_json::Value)> {
        if artifact_sha256.is_some_and(|s| !crate::hosted_clock_0_4::hex(s, 64)) {
            return Err(invalid());
        }
        if !self.active.load(Ordering::Acquire) || request.kernel["interface"]["profile"] != "pure"
        {
            return Err(invalid());
        }
        let outcome = crate::execute_structured_linked_module_outcome_0_3(
            request.kernel,
            request.entrypoint,
            request.arguments,
            request.limits,
        )
        .map_err(|_| invalid())?;
        if outcome["status"] != "succeeded" {
            return Err(invalid());
        }
        let result = &outcome["receipt"]["result"];
        let identity = result["type_sha256"].as_str().ok_or_else(invalid)?;
        let descriptor = request.kernel["interface"]["types"]
            .as_array()
            .ok_or_else(invalid)?
            .iter()
            .find(|t| t["type_sha256"] == identity)
            .ok_or_else(invalid)?;
        if descriptor["type"]["kind"] != "bytes"
            || !descriptor["type"]["max_bytes"]
                .as_u64()
                .is_some_and(|n| n <= 1_048_576)
        {
            return Err(invalid());
        }
        let bytes = crate::bounded_executor_0_3::decode(&result["value"]).map_err(|_| invalid())?;
        let mut context = serde_json::json!({
            "kind":"pure-program-output",
            "kernel_sha256":crate::canonical_hash(request.kernel).map_err(|_| invalid())?,
            "entrypoint":request.entrypoint,
            "arguments_sha256":crate::canonical_hash(request.arguments).map_err(|_| invalid())?,
            "limits_sha256":crate::canonical_hash(request.limits).map_err(|_| invalid())?,
            "outcome_sha256":outcome["outcome_sha256"]
        });
        if let Some(scope) = artifact_sha256 {
            context["artifact_sha256"] = serde_json::json!(scope);
        }
        let approval = self.approve_bound(nonce, path, &bytes, ttl, context)?;
        Ok((approval, outcome))
    }

    fn approve_bound(
        &self,
        nonce: &str,
        path: &str,
        bytes: &[u8],
        ttl: Duration,
        context: serde_json::Value,
    ) -> io::Result<Approval> {
        if !self.active.load(Ordering::Acquire)
            || !token(nonce)
            || !crate::hosted_file_0_4::safe_path(path)
            || path.contains('/')
            || bytes.len() > 1_048_576
            || ttl.is_zero()
            || ttl > Duration::from_secs(300)
        {
            return Err(invalid());
        }
        {
            let mut remaining = self.remaining.lock().map_err(|_| invalid())?;
            if remaining.max_approvals == 0 || bytes.len() as u64 > remaining.max_content_bytes {
                return Err(invalid());
            }
            remaining.max_approvals -= 1;
            remaining.max_content_bytes -= bytes.len() as u64;
        }
        // Bind exact bytes and target in a private durable grant. JSON escaping
        // and byte encoding are handled by serde, not delimiter concatenation.
        let record = serde_json::json!({
            "session":self.session,"nonce":nonce,"path":path,"bytes":bytes,"context":context
        });
        let intent_sha256 = crate::canonical_hash(&record).map_err(|_| invalid())?;
        let grant = serde_json::to_vec(&record)?;
        exclusive(&self.state, &format!("grant-{nonce}"), &grant)?;
        Ok(Approval {
            issuer: self.issuer.clone(),
            session: self.session.clone(),
            nonce: nonce.into(),
            path: path.into(),
            bytes: bytes.into(),
            expires: Instant::now() + ttl,
            intent_sha256,
        })
    }

    /// Pending attempts are never retried. A crash can leave a complete target
    /// with an uncertain outcome; content equality is not proof of publication.
    pub fn apply(&self, approval: &Approval) -> io::Result<Outcome> {
        if !Arc::ptr_eq(&self.issuer, &approval.issuer) || approval.session != self.session {
            return Err(invalid());
        }
        let _guard = self.operation.lock().map_err(|_| invalid())?;
        let nonce = &approval.nonce;
        if self.state.try_exists(format!("pending-{nonce}"))? {
            return self.inspect(nonce);
        }
        if !self.active.load(Ordering::Acquire) || Instant::now() >= approval.expires {
            return Err(invalid());
        }
        // Durable consumption precedes staging and target namespace mutation.
        match exclusive(&self.state, &format!("pending-{nonce}"), b"consumed-v1") {
            Ok(()) => (),
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => return self.inspect(nonce),
            Err(e) => return Err(e),
        }
        #[cfg(test)]
        crash_at("consumed");
        let stage = format!("stage-{nonce}");
        if exclusive(&self.state, &stage, &approval.bytes).is_err() {
            return Ok(Outcome::Uncertain);
        }
        #[cfg(test)]
        crash_at("staged");
        if !self.active.load(Ordering::Acquire) || Instant::now() >= approval.expires {
            return Ok(Outcome::Uncertain);
        }
        let outcome = match self.state.hard_link(&stage, &self.root, &approval.path) {
            Ok(()) => Outcome::Created,
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => Outcome::Conflict,
            Err(_) => return Ok(Outcome::Uncertain),
        };
        #[cfg(test)]
        crash_at("published");
        #[cfg(unix)]
        if self.root.open(".").and_then(|d| d.sync_all()).is_err() {
            return Ok(Outcome::Uncertain);
        }
        let text = if outcome == Outcome::Created {
            b"created".as_slice()
        } else {
            b"conflict".as_slice()
        };
        let result_stage = format!("result-stage-{nonce}");
        if exclusive(&self.state, &result_stage, text).is_err()
            || self
                .state
                .hard_link(&result_stage, &self.state, format!("result-{nonce}"))
                .is_err()
        {
            return Ok(Outcome::Uncertain);
        }
        #[cfg(unix)]
        if self.state.open(".").and_then(|d| d.sync_all()).is_err() {
            return Ok(Outcome::Uncertain);
        }
        #[cfg(test)]
        crash_at("completed");
        // Retain private stages for conservative recovery/audit. No guest delete.
        Ok(outcome)
    }

    /// Read-only recovery, including previous sessions. Never republishes.
    pub fn inspect(&self, nonce: &str) -> io::Result<Outcome> {
        if !token(nonce) {
            return Err(invalid());
        }
        let mut bytes = Vec::new();
        match self.state.open(format!("result-{nonce}")) {
            Ok(file) => {
                file.take(32).read_to_end(&mut bytes)?;
            }
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(Outcome::Uncertain),
            Err(e) => return Err(e),
        }
        match bytes.as_slice() {
            b"created" => Ok(Outcome::Created),
            b"conflict" => Ok(Outcome::Conflict),
            _ => Err(invalid()),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};
    static NEXT: AtomicU64 = AtomicU64::new(0);
    #[test]
    fn admission_budgets_and_revocation_are_independent_of_tickets() {
        let (p, s) = fixture();
        drop(s);
        let s = CreateStore::open_with_budget(
            &p.join("root"),
            &p.join("state"),
            &"9".repeat(32),
            CreateBudget {
                max_approvals: 2,
                max_content_bytes: 5,
            },
        )
        .unwrap();
        let a = s
            .approve_once(&"1".repeat(32), "first", b"1234", Duration::from_secs(10))
            .unwrap();
        assert!(
            s.approve_once(&"2".repeat(32), "large", b"12", Duration::from_secs(10))
                .is_err()
        );
        let b = s
            .approve_once(&"3".repeat(32), "second", b"5", Duration::from_secs(10))
            .unwrap();
        assert!(
            s.approve_once(&"4".repeat(32), "third", b"", Duration::from_secs(10))
                .is_err()
        );
        assert_eq!(s.apply(&a).unwrap(), Outcome::Created);
        s.cancel();
        assert_eq!(s.apply(&a).unwrap(), Outcome::Created);
        assert!(s.apply(&b).is_err());
        assert!(!p.join("root/second").exists());
        assert!(
            s.approve_once(&"5".repeat(32), "revoked", b"", Duration::from_secs(10))
                .is_err()
        );
        drop(s);
        std::fs::remove_dir_all(p).unwrap();
    }
    #[test]
    fn program_approval_binds_exact_computation_and_output() {
        use serde_json::json;
        let (p, s) = fixture();
        let source = "ailig 0.3\nmodule create.example\nprofile pure\nexport fn main(a:bytes<8>, b:bytes<8>) -> bytes<16>\n  block entry(a:bytes<8>, b:bytes<8>)\n    let joined:bytes<16> = bytes.concat a b\n    return joined\nend\n";
        let (_, _, kernel) = crate::compile_g_structured_0_3(source).unwrap();
        let descriptor = kernel["interface"]["types"]
            .as_array()
            .unwrap()
            .iter()
            .find(|t| t["type"] == json!({"kind":"bytes","max_bytes":8}))
            .unwrap();
        let mut args = json!([
            {"type_sha256":descriptor["type_sha256"],"value":{"bytes":"aGVsbG8"}},
            {"type_sha256":descriptor["type_sha256"],"value":{"bytes":"IQ"}}
        ]);
        let example: serde_json::Value =
            serde_json::from_str(include_str!("../../examples/hosted_file_artifact_0_4.json"))
                .unwrap();
        let entry = json!("main");
        let limits = &example["limits"];
        let (approval, outcome) = s
            .approve_program(
                &"1".repeat(32),
                "program.txt",
                ProgramRequest {
                    kernel: &kernel,
                    entrypoint: &entry,
                    arguments: &args,
                    limits,
                },
                Duration::from_secs(10),
            )
            .unwrap();
        assert_eq!(outcome["status"], "succeeded");
        let grant: serde_json::Value = serde_json::from_slice(
            &std::fs::read(p.join("state").join(format!("grant-{}", approval.nonce))).unwrap(),
        )
        .unwrap();
        assert_eq!(
            approval.intent_sha256(),
            crate::canonical_hash(&grant).unwrap()
        );
        assert_eq!(
            grant["context"]["arguments_sha256"],
            crate::canonical_hash(&args).unwrap()
        );
        args[0]["value"]["bytes"] = json!("YmFk");
        assert_eq!(s.apply(&approval).unwrap(), Outcome::Created);
        assert_eq!(
            std::fs::read(p.join("root/program.txt")).unwrap(),
            b"hello!"
        );
        let (other, _) = s
            .approve_program(
                &"2".repeat(32),
                "different.txt",
                ProgramRequest {
                    kernel: &kernel,
                    entrypoint: &entry,
                    arguments: &args,
                    limits,
                },
                Duration::from_secs(10),
            )
            .unwrap();
        assert_ne!(approval.intent_sha256(), other.intent_sha256());
        let invalid = json!([]);
        assert!(
            s.approve_program(
                &"3".repeat(32),
                "invalid.txt",
                ProgramRequest {
                    kernel: &kernel,
                    entrypoint: &entry,
                    arguments: &invalid,
                    limits
                },
                Duration::from_secs(10)
            )
            .is_err()
        );
        assert!(
            !p.join("state")
                .join(format!("grant-{}", "3".repeat(32)))
                .exists()
        );
        drop(s);
        std::fs::remove_dir_all(p).unwrap();
    }
    #[test]
    fn issuer_expiry_and_corrupt_result_fail_closed() {
        let (p, s) = fixture();
        let (q, other) = fixture();
        let mut a = s
            .approve_once(&"e".repeat(32), "x", b"content", Duration::from_secs(1))
            .unwrap();
        assert!(other.apply(&a).is_err());
        a.expires = Instant::now();
        assert!(s.apply(&a).is_err());
        assert!(!p.join("root/x").exists());
        exclusive(&s.state, &format!("result-{}", a.nonce), b"corrupted").unwrap();
        assert!(s.inspect(&a.nonce).is_err());
        drop(other);
        drop(s);
        std::fs::remove_dir_all(p).unwrap();
        std::fs::remove_dir_all(q).unwrap();
    }
    #[test]
    fn concurrent_approval_application_publishes_once() {
        let (p, s) = fixture();
        let a = s
            .approve_once(&"f".repeat(32), "x", b"complete", Duration::from_secs(10))
            .unwrap();
        std::thread::scope(|scope| {
            let handles: Vec<_> = (0..8)
                .map(|_| scope.spawn(|| s.apply(&a).unwrap()))
                .collect();
            for h in handles {
                assert_eq!(h.join().unwrap(), Outcome::Created);
            }
        });
        assert_eq!(std::fs::read(p.join("root/x")).unwrap(), b"complete");
        drop(s);
        std::fs::remove_dir_all(p).unwrap();
    }
    #[test]
    fn existing_directory_is_preserved() {
        let (p, s) = fixture();
        std::fs::create_dir(p.join("root/existing")).unwrap();
        let a = s
            .approve_once(
                &"f".repeat(32),
                "existing",
                b"content",
                Duration::from_secs(10),
            )
            .unwrap();
        let result = s.apply(&a).unwrap();
        assert!(matches!(result, Outcome::Conflict | Outcome::Uncertain));
        assert!(p.join("root/existing").is_dir());
        drop(s);
        std::fs::remove_dir_all(p).unwrap();
    }
    #[test]
    fn crash_child() {
        let Ok(path) = std::env::var("AILIG_CREATE_TEST_ROOT") else {
            return;
        };
        let p = std::path::PathBuf::from(path);
        let s = CreateStore::open(&p.join("root"), &p.join("state"), &"a".repeat(32)).unwrap();
        let a = s
            .approve_once(
                &"b".repeat(32),
                "output",
                b"complete",
                Duration::from_secs(10),
            )
            .unwrap();
        s.apply(&a).unwrap();
        panic!("crash hook did not fire");
    }
    #[test]
    fn process_crash_recovery_never_republishes() {
        for phase in ["consumed", "staged", "published", "completed"] {
            let (p, s) = fixture();
            drop(s);
            // fixture's first session is intentionally retired before child.
            std::fs::remove_file(p.join("state").join(format!("session-{}", "a".repeat(32))))
                .unwrap();
            let result = std::process::Command::new(std::env::current_exe().unwrap())
                .args(["--exact", "hosted_create_store_0_4::tests::crash_child"])
                .env("AILIG_CREATE_TEST_ROOT", &p)
                .env("AILIG_CREATE_TEST_CRASH", phase)
                .output()
                .unwrap();
            assert_eq!(result.status.code(), Some(73), "{phase}: {:?}", result);
            let s = CreateStore::open(&p.join("root"), &p.join("state"), &"c".repeat(32)).unwrap();
            let expected = if phase == "completed" {
                Outcome::Created
            } else {
                Outcome::Uncertain
            };
            assert_eq!(s.inspect(&"b".repeat(32)).unwrap(), expected);
            let published = matches!(phase, "published" | "completed");
            assert_eq!(p.join("root/output").exists(), published);
            if published {
                assert_eq!(std::fs::read(p.join("root/output")).unwrap(), b"complete");
            }
            drop(s);
            std::fs::remove_dir_all(p).unwrap();
        }
    }
    fn fixture() -> (std::path::PathBuf, CreateStore) {
        let p = std::env::temp_dir().join(format!(
            "ailig-create-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        std::fs::create_dir_all(p.join("root")).unwrap();
        std::fs::create_dir_all(p.join("state")).unwrap();
        let store = CreateStore::open(&p.join("root"), &p.join("state"), &"a".repeat(32)).unwrap();
        (p, store)
    }
    #[test]
    fn complete_publication_and_repeat_never_overwrites() {
        let (p, s) = fixture();
        let n = "b".repeat(32);
        let a = s
            .approve_once(&n, "result.txt", b"hello", Duration::from_secs(10))
            .unwrap();
        assert_eq!(s.apply(&a).unwrap(), Outcome::Created);
        std::fs::write(p.join("root/result.txt"), b"external").unwrap();
        assert_eq!(s.apply(&a).unwrap(), Outcome::Created);
        assert_eq!(
            std::fs::read(p.join("root/result.txt")).unwrap(),
            b"external"
        );
        assert!(
            s.approve_once(&n, "other.txt", b"bad", Duration::from_secs(10))
                .is_err()
        );
        drop(s);
        std::fs::remove_dir_all(p).unwrap();
    }
    #[test]
    fn conflicts_consume_approval_and_pending_never_retries() {
        let (p, s) = fixture();
        let n = "c".repeat(32);
        std::fs::write(p.join("root/x"), b"old").unwrap();
        let a = s
            .approve_once(&n, "x", b"new", Duration::from_secs(10))
            .unwrap();
        assert_eq!(s.apply(&a).unwrap(), Outcome::Conflict);
        std::fs::remove_file(p.join("root/x")).unwrap();
        assert_eq!(s.apply(&a).unwrap(), Outcome::Conflict);
        assert!(!p.join("root/x").exists());
        let b = s
            .approve_once(&"d".repeat(32), "y", b"new", Duration::from_secs(10))
            .unwrap();
        exclusive(&s.state, &format!("pending-{}", b.nonce), b"partial").unwrap();
        assert_eq!(s.apply(&b).unwrap(), Outcome::Uncertain);
        assert!(!p.join("root/y").exists());
        drop(s);
        std::fs::remove_dir_all(p).unwrap();
    }
    #[test]
    fn rejects_paths_sessions_and_competing_store() {
        let (p, s) = fixture();
        for path in ["../x", "a/b", "CON", "x.", "/x"] {
            assert!(
                s.approve_once(&"e".repeat(32), path, b"", Duration::from_secs(1))
                    .is_err()
            );
        }
        assert!(CreateStore::open(&p.join("root"), &p.join("state"), &"f".repeat(32)).is_err());
        drop(s);
        assert!(CreateStore::open(&p.join("root"), &p.join("state"), &"a".repeat(32)).is_err());
        std::fs::remove_dir_all(p).unwrap();
    }
}
