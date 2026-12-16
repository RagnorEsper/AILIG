use ailig_validator::{
    flow_host_0_5::{Grant, Journal, Session, Stop, compile, identity},
    hosted_clock_0_4::ClockAuthority,
    hosted_create_store_0_4::CreateStore,
    hosted_file_0_4::FileAuthority,
};
use serde_json::{Value as V, json};
use std::{
    collections::BTreeMap,
    fs,
    io::{Read, Write},
    net::{TcpListener, TcpStream},
    path::{Path, PathBuf},
    time::Duration,
};

const ID: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SECOND: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
struct Temp(PathBuf);
impl Temp {
    fn new() -> Self {
        let mut i = 0;
        loop {
            let p = std::env::temp_dir().join(format!("ailig-host-{}-{i}", std::process::id()));
            match fs::create_dir(&p) {
                Ok(()) => return Self(p),
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => i += 1,
                Err(e) => panic!("{e}"),
            }
        }
    }
    fn db(&self, n: u32) -> Journal {
        Journal::initialize(&self.0.join("quota"), n).unwrap()
    }
}
impl Drop for Temp {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn part(kind: &str, part: &str) -> V {
    let p = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../examples")
        .join(format!("hosted_{kind}_{part}_0_4.json"));
    serde_json::from_slice(&fs::read(p).unwrap()).unwrap()
}
fn binding(kind: &str, n: &str) -> V {
    json!({"kind":kind,"artifact":part(n,"artifact"),"arguments":part(n,"arguments")})
}
fn resource(kind: &str) -> V {
    let mut a = json!({"schema":"ailig.resource/0.5","kind":kind,"capability":"fixture","result":"u64",
        "request":if kind=="network"{json!(40)}else{V::Null}});
    a["artifact_sha256"] = json!(identity(&a).unwrap());
    json!({"kind":kind,"artifact":a,"arguments":[]})
}
fn session<'a>(db: &'a Journal, hash: &'a str, grants: BTreeMap<String, Grant>) -> Session<'a> {
    Session {
        journal: db,
        id: ID,
        approved_sha256: hash,
        stop: Stop::default(),
        timeout: Duration::from_secs(10),
        grants,
    }
}
fn timer(i: &V) -> Grant {
    let auth = ClockAuthority::new(
        i["artifact"]["artifact_sha256"].as_str().unwrap(),
        BTreeMap::from([("timer".into(), ["clock.monotonic-ns".into()].into())]),
        ID,
        8,
        10000,
    )
    .unwrap();
    Grant::clock(i, auth).unwrap()
}
#[test]
fn clock_file_and_recovery() {
    let temp = Temp::new();
    let db = temp.db(4);
    let source = include_str!("../../examples/m7_hosted.flow");
    let b = json!({"input":binding("read","file"),"timer":binding("clock","clock")});
    let hash = identity(&compile(source, &b).unwrap()).unwrap();
    let root = temp.0.join("data");
    fs::create_dir(&root).unwrap();
    fs::write(root.join("input.txt"), "hello").unwrap();
    let reader = FileAuthority::new(
        &b["input"]["artifact"],
        "workspace",
        &root,
        ID,
        4,
        1024,
        10000,
    )
    .unwrap();
    let grants = BTreeMap::from([
        ("input".into(), Grant::read(&b["input"], reader).unwrap()),
        ("timer".into(), timer(&b["timer"])),
    ]);
    let result = session(&db, &hash, grants).execute(source, &b).unwrap();
    assert_eq!(result["value"], 10);
    fs::remove_dir_all(root).unwrap();
    let reopened = Journal::open(&temp.0.join("quota")).unwrap();
    assert_eq!(reopened.replay(ID, source, &b).unwrap(), result);
    let dir = temp.0.join("quota").join(format!("session-{ID}"));
    fs::rename(dir.join("3.receipt"), dir.join("3.pending")).unwrap();
    assert!(reopened.recover(ID).unwrap()["events"][3]["receipt"].is_null());
    assert!(reopened.replay(ID, source, &b).is_err());
    fs::write(dir.join("0.intent"), "{}").unwrap();
    assert!(reopened.recover(ID).is_err());
}
#[test]
fn operator_create_once() {
    let temp = Temp::new();
    let db = temp.db(2);
    let src = "ailig flow 0.5\nprofile hosted\nimport publish create\nfn main\nrepeat 2\neffect publish\nend\nend";
    let b = json!({"publish":binding("create","create")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let root = temp.0.join("out");
    let state = temp.0.join("state");
    fs::create_dir(&root).unwrap();
    fs::create_dir(&state).unwrap();
    let store = CreateStore::open(&root, &state, ID).unwrap();
    let r = part("create", "replay");
    let g = Grant::create(
        &b["publish"],
        store,
        ID,
        SECOND,
        r["intent_sha256"].as_str().unwrap(),
    )
    .unwrap();
    let result = session(&db, &hash, BTreeMap::from([("publish".into(), g)]))
        .execute(src, &b)
        .unwrap();
    assert_eq!(result["events"][0]["receipt"], r);
    assert_eq!(result["events"][1]["receipt"], r);
    assert_eq!(fs::read(root.join("result.txt")).unwrap(), b"hello!");
    fs::remove_file(root.join("result.txt")).unwrap();
    assert_eq!(db.replay(ID, src, &b).unwrap(), result);
    assert!(!root.join("result.txt").exists());
}
#[test]
fn native_process_and_loopback() {
    let temp = Temp::new();
    let db = temp.db(2);
    let src = include_str!("../../examples/m7_resources.flow");
    let b = json!({"job":resource("process"),"channel":resource("network")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let (mut peer, _) = listener.accept().unwrap();
    peer.set_read_timeout(Some(Duration::from_secs(3))).unwrap();
    peer.write_all(&41_u64.to_be_bytes()).unwrap();
    let proc = Grant::process(
        &b["job"],
        Path::new(env!("CARGO_BIN_EXE_ailig")),
        vec![
            "flow-0.5".into(),
            "run".into(),
            Path::new(env!("CARGO_MANIFEST_DIR"))
                .join("../examples/m7_base.flow")
                .to_string_lossy()
                .into_owned(),
        ],
        &temp.0,
    )
    .unwrap();
    let net = Grant::network(&b["channel"], client).unwrap();
    let result = session(
        &db,
        &hash,
        BTreeMap::from([("job".into(), proc), ("channel".into(), net)]),
    )
    .execute(src, &b)
    .unwrap();
    assert_eq!(result["value"], 42);
    let mut buf = [0; 8];
    peer.read_exact(&mut buf).unwrap();
    assert_eq!(u64::from_be_bytes(buf), 40);
    assert_eq!(db.replay(ID, src, &b).unwrap(), result);
}
#[test]
fn denial_cancel_duplicate_and_quota() {
    let temp = Temp::new();
    let db = temp.db(1);
    let src = "ailig flow 0.5\nprofile hosted\nimport tick clock\nfn main\neffect tick\nend";
    let b = json!({"tick":binding("clock","clock")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let grants = || BTreeMap::from([("tick".into(), timer(&b["tick"]))]);
    assert!(session(&db, "wrong", grants()).execute(src, &b).is_err());
    assert!(
        session(&db, &hash, BTreeMap::new())
            .execute(src, &b)
            .is_err()
    );
    let cancelled = session(&db, &hash, grants());
    cancelled.stop.cancel();
    assert!(cancelled.execute(src, &b).is_err());
    assert!(db.recover(ID).is_err());
    assert!(session(&db, &hash, grants()).execute(src, &b).is_ok());
    assert!(session(&db, &hash, grants()).execute(src, &b).is_err());
    let reopened = Journal::open(&temp.0.join("quota")).unwrap();
    let mut second = session(&reopened, &hash, grants());
    second.id = SECOND;
    assert!(second.execute(src, &b).unwrap_err().contains("quota"));
}

#[test]
fn cancellation_while_waiting_for_tcp() {
    let temp = Temp::new();
    let db = temp.db(1);
    let src =
        "ailig flow 0.5\nprofile hosted\nimport channel network\nfn main\neffect channel\nend";
    let b = json!({"channel":resource("network")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let (mut peer, _) = listener.accept().unwrap();
    peer.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
    let net = Grant::network(&b["channel"], client).unwrap();
    let s = session(&db, &hash, BTreeMap::from([("channel".into(), net)]));
    let stop = s.stop.clone();
    let t = std::thread::spawn(move || {
        let mut buf = [0; 8];
        peer.read_exact(&mut buf).unwrap();
        stop.cancel();
        assert_eq!(peer.read(&mut buf).unwrap(), 0);
    });
    assert_eq!(s.execute(src, &b).unwrap_err(), "cancelled");
    t.join().unwrap();
    assert_eq!(
        db.recover(ID).unwrap()["events"][0]["receipt"]["error"],
        "cancelled"
    );
    assert_eq!(db.replay(ID, src, &b).unwrap()["status"], "failed");
}

#[test]
fn only_one_reservation_under_contention() {
    let temp = Temp::new();
    let db = temp.db(1);
    let src = "ailig flow 0.5\nprofile hosted\nimport tick clock\nfn main\neffect tick\nend";
    let b = json!({"tick":binding("clock","clock")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let barrier = std::sync::Barrier::new(2);
    let attempt = |id| {
        let mut s = session(
            &db,
            &hash,
            BTreeMap::from([("tick".into(), timer(&b["tick"]))]),
        );
        s.id = id;
        barrier.wait();
        s.execute(src, &b).is_ok()
    };
    std::thread::scope(|scope| {
        let a = scope.spawn(|| attempt(ID));
        let b = scope.spawn(|| attempt(SECOND));
        assert_ne!(a.join().unwrap(), b.join().unwrap());
    });
}

use ailig_validator::flow_host_0_5::trust::{Policy, Task, signed};
use ed25519_dalek::{Signer, SigningKey};
use std::time::{SystemTime, UNIX_EPOCH};

fn fixture_keys() -> (Policy, SigningKey, SigningKey) {
    // Public deterministic test seeds. No production credentials.
    let operator = SigningKey::from_bytes(&[1; 32]);
    let runtime = SigningKey::from_bytes(&[2; 32]);
    (
        Policy {
            operator: operator.verifying_key(),
            runtime: runtime.verifying_key(),
            deployment: [3; 32],
        },
        operator,
        runtime,
    )
}
fn issue(policy: Policy, s: &Session<'_>, key: &SigningKey, at: u64) -> V {
    let m = policy.preview(s, at, at + 120).unwrap();
    let sig = key.sign(identity(&m).unwrap().as_bytes());
    signed(m, sig)
}
fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_secs()
}
const TICK: &str = "ailig flow 0.5\nprofile hosted\nimport tick clock\nfn main\neffect tick\nend";

#[test]
fn protected_admission_and_reopened_audit() {
    let temp = Temp::new();
    let (policy, operator, runtime) = fixture_keys();
    let path = temp.0.join("signed");
    let db = policy.initialize(&path, 2).unwrap();
    let b = json!({"tick":binding("clock","clock")});
    let hash = identity(&compile(TICK, &b).unwrap()).unwrap();
    let new_session = || {
        session(
            &db,
            &hash,
            BTreeMap::from([("tick".into(), timer(&b["tick"]))]),
        )
    };
    let ticket = issue(policy, &new_session(), &operator, now());
    let expired = issue(policy, &new_session(), &operator, now() - 500);
    let forged = issue(policy, &new_session(), &runtime, now());
    assert!(new_session().execute(TICK, &b).is_err());
    assert!(
        policy
            .execute(new_session(), TICK, &b, &expired, &runtime)
            .is_err()
    );
    assert!(
        policy
            .execute(new_session(), TICK, &b, &forged, &runtime)
            .is_err()
    );
    assert!(
        policy
            .execute(new_session(), TICK, &b, &ticket, &operator)
            .is_err()
    );
    let mut changed = new_session();
    changed.id = SECOND;
    assert!(
        policy
            .execute(changed, TICK, &b, &ticket, &runtime)
            .is_err()
    );
    let mut other = policy;
    other.deployment = [4; 32];
    assert!(other.preview(&new_session(), now(), now() + 5).is_err());
    other.runtime = other.operator;
    assert!(other.initialize(&temp.0.join("invalid"), 1).is_err());
    assert!(!path.join("charge-0").exists());
    let result = std::thread::scope(|scope| {
        Task::spawn(scope, policy, new_session(), TICK, &b, &ticket, &runtime)
            .join()
            .unwrap()
    });
    assert!(
        policy
            .execute(new_session(), TICK, &b, &ticket, &runtime)
            .is_err()
    );
    let reopened = Journal::open(&path).unwrap();
    assert_eq!(policy.audit(&reopened, ID, TICK, &b).unwrap(), result);
    let dir = path.join(format!("session-{ID}"));
    for file in ["approval", "completion"] {
        let original = fs::read(dir.join(file)).unwrap();
        let mut tampered: V = serde_json::from_slice(&original).unwrap();
        tampered["manifest"]["changed"] = json!(true);
        fs::write(dir.join(file), tampered.to_string()).unwrap();
        assert!(policy.audit(&reopened, ID, TICK, &b).is_err());
        fs::write(dir.join(file), original).unwrap();
    }
    fs::remove_file(dir.join("completion")).unwrap();
    assert!(policy.audit(&reopened, ID, TICK, &b).is_err());
    assert_eq!(reopened.replay(ID, TICK, &b).unwrap(), result);
}
#[test]
fn changed_binary_and_root_refused_before_reservation() {
    let tmp = Temp::new();
    let (policy, operator, runtime) = fixture_keys();
    let db = policy.initialize(&tmp.0.join("signed"), 3).unwrap();
    let src = "ailig flow 0.5\nprofile hosted\nimport job process\nfn main\neffect job\nend";
    let b = json!({"job":resource("process")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let path = tmp.0.join("test-file");
    fs::write(&path, "first").unwrap();
    let g = Grant::process(&b["job"], &path, vec![], &tmp.0).unwrap();
    let s = session(&db, &hash, BTreeMap::from([("job".into(), g)]));
    let approval = issue(policy, &s, &operator, now());
    fs::write(&path, "second").unwrap();
    assert!(
        policy
            .execute(s, src, &b, &approval, &runtime)
            .unwrap_err()
            .contains("scope")
    );
    let src = "ailig flow 0.5\nprofile hosted\nimport input read\nfn main\neffect input\nend";
    let b = json!({"input":binding("read","file")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let make = |name: &str| {
        let root = tmp.0.join(name);
        fs::create_dir(&root).unwrap();
        let reader = FileAuthority::new(
            &b["input"]["artifact"],
            "workspace",
            &root,
            ID,
            4,
            1024,
            10000,
        )
        .unwrap();
        let g = Grant::read(&b["input"], reader).unwrap();
        session(&db, &hash, BTreeMap::from([("input".into(), g)]))
    };
    let ticket = issue(policy, &make("first"), &operator, now());
    assert!(
        policy
            .execute(make("second"), src, &b, &ticket, &runtime)
            .is_err()
    );
    assert!(db.recover(ID).is_err());
}
#[test]
fn async_cancel_preserves_intent_without_false_completion() {
    let temp = Temp::new();
    let (policy, operator, runtime) = fixture_keys();
    let db = policy.initialize(&temp.0.join("signed"), 1).unwrap();
    let src = "ailig flow 0.5\nprofile hosted\nimport net network\nfn main\neffect net\nend";
    let b = json!({"net":resource("network")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let (mut peer, _) = listener.accept().unwrap();
    peer.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
    let net = Grant::network(&b["net"], client).unwrap();
    let s = session(&db, &hash, BTreeMap::from([("net".into(), net)]));
    let ticket = issue(policy, &s, &operator, now());
    std::thread::scope(|scope| {
        let task = Task::spawn(scope, policy, s, src, &b, &ticket, &runtime);
        let mut bytes = [0; 8];
        peer.read_exact(&mut bytes).unwrap();
        assert_eq!(u64::from_be_bytes(bytes), 40);
        assert!(!task.is_finished());
        task.cancel();
        assert_eq!(task.join().unwrap_err(), "cancelled");
    });
    assert_eq!(
        db.recover(ID).unwrap()["events"][0]["receipt"]["error"],
        "cancelled"
    );
    assert!(policy.audit(&db, ID, src, &b).is_err());
}

#[test]
fn signed_read_create_and_offline_audit() {
    let temp = Temp::new();
    let (policy, operator, runtime) = fixture_keys();
    let db = policy.initialize(&temp.0.join("signed"), 2).unwrap();
    let src = "ailig flow 0.5\nprofile hosted\nimport input read\nimport publish create\nfn main\neffect input\nif_eq 5\neffect publish\nelse\nconst 0\nend\nend";
    let b = json!({"input":binding("read","file"),"publish":binding("create","create")});
    let hash = identity(&compile(src, &b).unwrap()).unwrap();
    let root = temp.0.join("out");
    let state = temp.0.join("state");
    let data = temp.0.join("data");
    for dir in [&root, &state, &data] {
        fs::create_dir(dir).unwrap();
    }
    fs::write(data.join("input.txt"), "hello").unwrap();
    let read = FileAuthority::new(
        &b["input"]["artifact"],
        "workspace",
        &data,
        ID,
        1,
        1024,
        30000,
    )
    .unwrap();
    let store = CreateStore::open(&root, &state, ID).unwrap();
    let r = part("create", "replay");
    let create = Grant::create(
        &b["publish"],
        store,
        ID,
        SECOND,
        r["intent_sha256"].as_str().unwrap(),
    )
    .unwrap();
    let s = session(
        &db,
        &hash,
        BTreeMap::from([
            ("input".into(), Grant::read(&b["input"], read).unwrap()),
            ("publish".into(), create),
        ]),
    );
    let ticket = issue(policy, &s, &operator, now());
    let result = policy.execute(s, src, &b, &ticket, &runtime).unwrap();
    assert_eq!(result["events"][1]["receipt"], r);
    assert_eq!(fs::read(root.join("result.txt")).unwrap(), b"hello!");
    fs::remove_dir_all(data).unwrap();
    fs::remove_dir_all(root).unwrap();
    assert_eq!(policy.audit(&db, ID, src, &b).unwrap(), result);
}

#[test]
fn interrupted_dispatch_does_not_repeat() {
    const SRC: &str =
        "ailig flow 0.5\nprofile hosted\nimport net network\nfn main\neffect net\nend";
    let b = json!({"net":resource("network")});
    let hash = identity(&compile(SRC, &b).unwrap()).unwrap();
    let (policy, operator, runtime) = fixture_keys();
    if let Some(dir) = std::env::var_os("AILIG_TEST_FLOW_CHILD_DIR") {
        let db = Journal::open(Path::new(&dir)).unwrap();
        let port = std::env::var("AILIG_TEST_FLOW_PORT")
            .unwrap()
            .parse::<u16>()
            .unwrap();
        let stream = TcpStream::connect(("127.0.0.1", port)).unwrap();
        let net = Grant::network(&b["net"], stream).unwrap();
        let mut s = session(&db, &hash, BTreeMap::from([("net".into(), net)]));
        s.timeout = Duration::from_secs(30);
        let ticket = issue(policy, &s, &operator, now());
        let _ = policy.execute(s, SRC, &b, &ticket, &runtime);
        panic!("expected interruption");
    }
    let tmp = Temp::new();
    let dir = tmp.0.join("journal");
    policy.initialize(&dir, 1).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let mut child = std::process::Command::new(std::env::current_exe().unwrap())
        .args(["--exact", "interrupted_dispatch_does_not_repeat"])
        .env("AILIG_TEST_FLOW_CHILD_DIR", &dir)
        .env(
            "AILIG_TEST_FLOW_PORT",
            listener.local_addr().unwrap().port().to_string(),
        )
        .spawn()
        .unwrap();
    let start = std::time::Instant::now();
    let request = loop {
        match listener.accept() {
            Ok((mut peer, _)) => {
                // Windows can inherit nonblocking mode from the listener.
                peer.set_nonblocking(false).unwrap();
                peer.set_read_timeout(Some(Duration::from_secs(10)))
                    .unwrap();
                let mut request = [0; 8];
                let read = peer.read_exact(&mut request);
                child.kill().unwrap();
                child.wait().unwrap();
                read.unwrap();
                break request;
            }
            Err(err)
                if err.kind() == std::io::ErrorKind::WouldBlock
                    && start.elapsed() < Duration::from_secs(10) =>
            {
                assert!(child.try_wait().unwrap().is_none());
                std::thread::sleep(Duration::from_millis(10));
            }
            Err(err) => {
                let _ = child.kill();
                let _ = child.wait();
                panic!("{err}")
            }
        }
    };
    assert_eq!(u64::from_be_bytes(request), 40);
    let reopened = Journal::open(&dir).unwrap();
    let trace = reopened.recover(ID).unwrap();
    assert_eq!(trace["events"].as_array().unwrap().len(), 1);
    assert!(trace["events"][0]["receipt"].is_null());
    assert!(policy.audit(&reopened, ID, SRC, &b).is_err());
    let clock = json!({"tick":binding("clock","clock")});
    let h = identity(&compile(TICK, &clock).unwrap()).unwrap();
    let mut next = session(
        &reopened,
        &h,
        BTreeMap::from([("tick".into(), timer(&clock["tick"]))]),
    );
    next.id = SECOND;
    let approval = issue(policy, &next, &operator, now());
    assert!(
        policy
            .execute(next, TICK, &clock, &approval, &runtime)
            .unwrap_err()
            .contains("quota")
    );
}
