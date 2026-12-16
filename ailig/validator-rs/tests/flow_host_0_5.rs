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
