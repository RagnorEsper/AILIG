"""Instrument a disposable copy of the frozen CLI. Never edit the reference tree."""
from pathlib import Path
import re
import subprocess
import tarfile

from tools.bench.pilot import REFERENCE, ROOT, TREE, output

CLOCK = """
thread_local! {
    static MARKS: std::cell::RefCell<Vec<(&'static str, std::time::Instant)>> =
        std::cell::RefCell::new(Vec::with_capacity(20));
    static TRACE: std::cell::Cell<u64> = const { std::cell::Cell::new(0) };
}
fn stamp(name: &'static str) {
    MARKS.with(|m| m.borrow_mut().push((name, std::time::Instant::now())));
}
fn flush_profile() {
    let mut data = serde_json::Map::new();
    MARKS.with(|m| {
        for pair in m.borrow().windows(2) {
            let elapsed = pair[1].1.duration_since(pair[0].1).as_nanos() as u64;
            assert!(data.insert(pair[1].0.into(), elapsed.into()).is_none());
        }
    });
    data.insert("trace".into(), TRACE.with(|v| v.get()).into());
    eprintln!("{}", serde_json::Value::Object(data));
}
"""


def instrument(src):
    def edit(file, changes):
        path = src / (file + ".rs")
        text = path.read_text()
        for old, new in changes:
            if text.count(old) != 1:
                raise ValueError(f"unexpected probe site {file} {old}")
            text = text.replace(old, new)
        path.write_text(text)

    def after(line, name):
        return line, line + f'\n    crate::stamp("{name}");'

    def before(line, name):
        return line, f'crate::stamp("{name}");\n    ' + line

    edit("lib", [("mod api;", CLOCK + "\nmod api;")])
    edit("cli", [
        after("fn execute_ailig_build(path: &str, values: &str, full: bool) -> Result<i32> {", "start"),
        before('serde_json::from_str(&text).map_err(|e| format!("{}: {e}", path.display()))', "read"),
        after("let build = read_json(&build_path)?;\n    let values = read_json_path_or_inline(values)?;", "decode"),
        before("if full {\n        println!(\"{outcome}\");", "outcome"),
        ('println!("{summary}");\n    }\n    Ok(0)\n}\n\nfn validate_store_name',
         'let line = summary.to_string(); crate::stamp("serialize"); println!("{line}");'
         ' crate::stamp("write"); crate::flush_profile();\n    }\n    Ok(0)\n}\n\nfn validate_store_name')
    ])
    edit("structured_runtime_artifact_0_3", [
        after('validate_structured_runtime_artifact_0_3(artifact)?;', "artifact_validation")
    ])
    edit("structured_linked_outcome_0_3", [
        before("if validate_structured_linked_module_0_3(linked).is_err() {", "input_hash_and_setup"),
        before("match execute_structured_linked_module_bounded_0_3(", "outcome_validation")
    ])
    edit("structured_linked_0_3", [
        after("validate_structured_linked_execution_limits_0_3(limits)?;", "executor_validation"),
        before('let result = executor.run(entrypoint, arguments, 1, "borrow")?;', "prepare"),
        after('let result = executor.run(entrypoint, arguments, 1, "borrow")?;', "execute_inclusive"),
        after('receipt["execution_sha256"] = Value::String(canonical_hash(&receipt)?);', "receipt")
    ])
    path = src / "structured_linked_0_3.rs"
    code, sites = re.subn(r'self\.push_trace\(json!\(\{.*?\}\)\)\?;',
                          lambda m: '{ let t = std::time::Instant::now(); ' + m[0] +
                          ' crate::TRACE.with(|v| v.set(v.get()+t.elapsed().as_nanos() as u64)); }',
                          path.read_text(), flags=re.S)
    if sites != 3:
        raise ValueError("trace sites changed")
    path.write_text(code)


def build(directory, candidate=False, repeat=False):
    if output("git", "rev-parse", REFERENCE + ":ailig") != TREE:
        raise ValueError("reference tree mismatch")
    archive = directory / "source.tar"
    subprocess.run(["git", "archive", "--output", archive, REFERENCE, "ailig"], cwd=ROOT, check=True)
    with tarfile.open(archive) as src:
        src.extractall(directory, filter="data")
    crate = directory / "ailig/validator-rs"
    if candidate:
        subprocess.run(["git", "apply", Path(__file__).with_name("no-clone.patch")], cwd=directory, check=True)
    elif not repeat:
        instrument(crate / "src")
    if repeat:
        repeat_exec(crate / "src/cli.rs")
    subprocess.run(["cargo", "build", "--release", "--locked", "--bin", "ailig", "--target-dir", crate / "target"], cwd=crate,
                   check=True, timeout=900)
    return crate / "target/release/ailig"


def repeat_exec(path):
    signature = "fn execute_ailig_build(path: &str, values: &str, full: bool) -> Result<i32> {"
    code = path.read_text()
    if code.count(signature) != 1:
        raise ValueError("unexpected CLI entry point")
    wrapper = """
    let count = match std::env::var("AILIG_BENCH_COUNT").as_deref() {
        Ok("6") => 6,
        _ => 1,
    };
    for _ in 0..count {
        let status = bench_once(path, values, full)?;
        if status != 0 { return Ok(status); }
    }
    Ok(0)
}

"""
    path.write_text(code.replace(signature, signature + wrapper +
                                 signature.replace("execute_ailig_build", "bench_once")))
