"""Replay first answers and retries against the sealed tasks on both AILIG runtimes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from ailig import ai_typed_patch_0_4 as patch
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.memory_json_0_4 import equal
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_project_0_3 import build_structured_project_0_3, build_structured_project_manifest_0_3
from ailig.structured_runtime_artifact_0_3 import (
    build_structured_runtime_artifact_0_3, execute_structured_runtime_artifact_0_3,
)
from tools.m9.evidence import read
from tools.novel.tasks import (
    BASE, DOCS, ROOT, SPECS, answer_path, apply_op, consistent, prompts, repair_source, seal,
)
from tools.novel.vectors import inputs, oracle

SEALED = "fa664a5ff819a22aee12fe58d049fdaf6d336fc8"
FIRST = "cabd9c616319320df1d40373498153186a837040"
BIN = ROOT / "ailig/validator-rs/target/release/ailig"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_history():
    def revision(spec):
        return subprocess.check_output(["git", "rev-parse", spec], text=True, cwd=ROOT).strip()
    require(revision(FIRST + "^") == SEALED and revision(SEALED + "^") == BASE, "unexpected history")
    for commit, path in [(SEALED, "tools/novel/tasks.py"), (SEALED, "tools/novel/vectors.py"),
                         (SEALED, "docs/novel/commitment.json"), (FIRST, "docs/novel/first")]:
        subprocess.run(["git", "diff", "--exit-code", commit, "--", path], cwd=ROOT, check=True)
    for commit in (SEALED, FIRST):
        paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", commit, "docs/novel"],
                                        cwd=ROOT, text=True).splitlines()
        require("docs/novel/seed.txt" not in paths, "seed published before commitments")
    require(revision("HEAD:ailig") == revision(BASE + ":ailig"), "AILIG tree differs from baseline")
    require(not subprocess.check_output(["git", "status", "--porcelain", "--", "ailig"], cwd=ROOT),
            "local AILIG changes")


def native(*argv):
    return subprocess.run([BIN, *argv], capture_output=True, timeout=60)


def compile_both(directory, source, operations=100000, *, entrypoint="main"):
    path = directory / "task.ailig"
    manifest_path = directory / "manifest.json"
    path.write_bytes(source.encode())
    limits = build_structured_linked_execution_limits_0_3(32, operations, 300000, 65536, 8388608)
    manifest = build_structured_project_manifest_0_3(
        "novel", path.name, hashlib.sha256(path.read_bytes()).hexdigest(), entrypoint, limits, [])
    manifest_path.write_bytes(canonical_bytes(manifest))
    rust = native("build-structured-project-0.3", manifest_path, path)
    try:
        build = build_structured_project_0_3(manifest, source)
    except (ValueError, BoundedSyntaxError) as error:
        reason = "branch targets must be distinct"
        require(reason in str(error) and rust.returncode == 2 and reason.encode() in rust.stderr,
                f"inconsistent rejection: {error}, {rust.returncode} {rust.stderr[:180]}")
        return None
    require(rust.returncode == 0, str(rust.stderr[:200]))
    require(equal(build, json.loads(rust.stdout)), "different Python and Rust builds")
    build_path = directory / "build.json"
    build_path.write_bytes(rust.stdout)
    artifact = build_structured_runtime_artifact_0_3(build)
    result = native("build-structured-runtime-artifact-0.3", build_path)
    require(result.returncode == 0 and equal(artifact, json.loads(result.stdout)), "different runtime artifacts")
    (directory / "app.json").write_bytes(result.stdout)
    return artifact


def execute_both(directory, artifact, args):
    body = next(b for b in artifact["linked"]["bodies"] if b["function"] == artifact["entrypoint"])
    params = next(b["parameters"] for b in body["blocks"] if b["name"] == "entry")
    typed = [dict(type_sha256=p["type_sha256"], value=v) for p, v in zip(params, args, strict=True)]
    py = execute_structured_runtime_artifact_0_3(artifact, typed)
    rust = native("execute-structured-runtime-artifact-0.3", directory / "app.json", canonical_bytes(typed))
    require(rust.returncode == 0, str(rust.stderr[:200]))
    require(equal(py, json.loads(rust.stdout)), "different Python and Rust outcomes")
    return py


def exercise(directory, source, vectors):
    artifact = compile_both(directory, source)
    if artifact is None:
        return dict(status="compile-rejected", reason="branch targets must be distinct", executions=0)
    evidence, errors = [], []
    for args, target in vectors:
        out = execute_both(directory, artifact, args)
        actual = out["receipt"]["result"]["value"] if out["status"] == "succeeded" else out["failure"]
        evidence.append([args, target, out["outcome_sha256"]])
        if not equal(actual, target):
            errors.append(dict(args=args, expected=target, observed=actual))
    require(evidence, "no test inputs")
    return dict(status="wrong" if errors else "passed", executions=len(evidence),
                evidence_sha256=canonical_hash(evidence), artifact_sha256=artifact["artifact_sha256"],
                failures=len(errors), first_error=errors[0] if errors else None)


def evaluate_task(directory, seed, task):
    name = task["id"]
    path = answer_path(name)
    if name in SPECS:
        source = path.read_text(encoding="utf8")
        if f'export fn main({task["parameters"]}) -> u64' not in source:
            return dict(status="signature-error", executions=0)
        return exercise(directory, source, ((args, oracle(name, args)) for args in inputs(seed, name)))
    answer = read(path)
    if name.startswith("P"):
        result = exercise(directory, task["source"], [((task["x"],), answer)])
        if result["status"] == "wrong":
            diff = result["first_error"]
            result["prediction"], result["returned"] = diff["expected"], diff["observed"]
            del result["first_error"]
        else:
            result["prediction"] = result["returned"] = answer
        return result
    choices = consistent(task["examples"])
    require(choices, "invalid repair prompt")
    if len(choices) > 1:
        return dict(status="abstained-correctly" if answer is None else "ambiguous-guess",
                    choices=choices, executions=0)
    op, = choices
    if answer != f"let result:u64 = u64.{op} a b":
        return dict(status="incorrect-repair", executions=0, expected=op)
    snapshot = patch.build_snapshot(repair_source(name))
    node = snapshot["nodes"][0]["node_id"]
    applied = patch.apply(snapshot, patch.build_patch(snapshot, {node: answer}), [node])
    cases = [((a, b), c) for a, b, c in task["examples"]]
    cases.extend((args, apply_op(op, *args)) for args in inputs(seed, name))
    return exercise(directory, applied["snapshot"]["source"], cases)


def evaluate():
    check_history()
    seed = (DOCS / "seed.txt").read_text().strip()
    require(equal(seal(seed), read(DOCS / "commitment.json")), "seed or sealed prompts changed")
    tasks = prompts(seed)
    require(set((DOCS / "first").iterdir()) == {answer_path(k) for k in tasks}, "wrong response set")
    first, retries = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for key, task in tasks.items():
            result = evaluate_task(Path(tmp), seed, task)
            result["answer_sha256"] = hashlib.sha256(answer_path(key).read_bytes()).hexdigest()
            first[key] = result
            print(key, result["status"], result["executions"], result.get("first_error") or "", flush=True)
        for path in sorted((DOCS / "retry").glob("*.ailig")):
            key = path.stem
            require(key in SPECS and first[key]["status"] != "passed", "invalid retry")
            source = path.read_text(encoding="utf8")
            require(f'export fn main({SPECS[key][0]}) -> u64' in source, "retry signature")
            retries[key] = exercise(Path(tmp), source, ((a, oracle(key, a)) for a in inputs(seed, key)))
            print(key, "retry", retries[key]["status"], retries[key]["executions"], flush=True)
    counts = dict(passed=sum(r["status"] == "passed" for r in first.values()),
                  abstained_correctly=sum(r["status"] == "abstained-correctly" for r in first.values()),
                  retries_passed=sum(r["status"] == "passed" for r in retries.values()),
                  first_vectors=sum(r["executions"] for r in first.values()),
                  retry_vectors=sum(r["executions"] for r in retries.values()))
    return dict(schema="ailig.novel-trial/0.1", base=BASE, sealed=SEALED, first_commit=FIRST,
                participant="Codex, single shared session", provider_usage=None, first=first,
                retries=retries, counts=counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = evaluate()
    path = DOCS / "evaluation.json"
    if args.check:
        require(equal(report, read(path)), "evaluation changed")
    else:
        path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf8")
    print(report["counts"])
