"""Apply, test and undo 100 module edits against the committed oracle."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_hash
from tools.chain.replay import edit
from tools.fused.oracle import MAX, commitment, order, suites
from tools.fused.source import NAMES, dispatch, unit
from tools.modules.replay import (StructuredPackageStore03, build_structured_package_lock_0_3,
                                  build_structured_project_manifest_0_3, compare, compile_both)
from tools.novel.evaluate import ROOT, exercise, require

DATA = ROOT/"docs/fused"
SEALED = "6454ed8ed7fc6b755bcea4f88eeb0baef3d63e37"
FROZEN = "5624e5613008e15fbb6b0dd7f4a7308eb27baed7"


def reserved():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT).strip()
    require(git("rev-parse", FROZEN+"^").decode() == SEALED, "wrong ancestry")
    git("merge-base", "--is-ancestor", FROZEN, "HEAD")
    for commit, paths in [(SEALED, ["tools/fused/oracle.py", "docs/fused/commitment.txt"]),
                          (FROZEN, ["tools/fused/source.py"])]:
        require(not git("ls-tree", commit, "docs/fused/seed.txt"), "early reveal")
        git("diff", "--exit-code", commit, "--", *paths)
    seed = (DATA/"seed.txt").read_text().strip()
    require(commitment(seed) == (DATA/"commitment.txt").read_text().strip(), "vector drift")
    return suites(seed)


def integrated(tmp, modules, cases):
    store = StructuredPackageStore03(tmp/"store")
    deps = {name: compile_both(tmp, src) for name,src in modules.items()}
    for artifact in deps.values():
        store.publish(artifact)
    return linked_check(tmp, dispatch(), deps, cases)


def linked_check(tmp, root, deps, cases, reject=None):
    base = deps[NAMES[0]]
    typ = next(t["type_sha256"] for t in base["linked"]["interface"]["types"]
               if t["type"].get("name") == "u64")
    tests = [dict(name=f"case{i:03}", arguments=[dict(type_sha256=typ, value=v) for v in args],
                  expected=dict(status="succeeded", value=value))
             for i, (args, value) in enumerate(cases)]
    manifest = build_structured_project_manifest_0_3("fused", "pipeline.ailig",
        sha256(root.encode()).hexdigest(), "main", base["limits"], tests)
    lock = build_structured_package_lock_0_3(manifest["manifest_sha256"], [
        dict(name=k, artifact_sha256=v["artifact_sha256"]) for k, v in sorted(deps.items())])
    return compare(tmp, root, deps, manifest, lock, reject)


def replay(tmp):
    tests = reserved()
    initial = {name: unit(i, 0) for i, name in enumerate(NAMES)}
    state, history, changes = initial.copy(), [], []
    regressions = {name: [] for name in NAMES}
    for version, (code, cases) in enumerate(zip(order(), tests, strict=True), 1):
        group, op = divmod(code, 10)
        name = NAMES[group]
        before = canonical_hash(state)
        delta = edit(unit(group, op), unit(group, op+1))
        src = delta.apply(state[name])
        result = exercise(tmp, src, cases + regressions[name])
        require(result["status"] == "passed", f"version {version}: {result}")
        regressions[name].append(cases[0])
        state[name] = src
        after = canonical_hash(state)
        history.append(f'{version},{code},{name},{after},{result["evidence_sha256"]}')
        changes.append((before, after, name, delta, cases[0]))
        if version % 10 == 0:
            print(version, "accepted", flush=True)
    sweep = [row[0] for row in tests] + [([code,0,0,0], MAX) for code in (100, MAX)]
    report = integrated(tmp, state, sweep)
    print("linked", report, flush=True)
    for n, (before, after, name, delta, witness) in enumerate(reversed(changes), 1):
        require(canonical_hash(state) == after, "wrong rollback order")
        state[name] = delta.apply(state[name], undo=True)
        require(canonical_hash(state) == before, "rollback drift")
        require(witness[1] != MAX, "ambiguous witness")
        require(regressions[name].pop() == witness, "witness order drift")
        result = exercise(tmp, state[name], [(witness[0], MAX)] + regressions[name])
        require(result["status"] == "passed", "rollback behavior mismatch")
        if n % 10 == 0:
            print(n, "reverted", flush=True)
    require(state == initial, "initial state not restored")
    return "version,code,module,state_sha256,evidence_sha256\n"+"\n".join(history)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        history = replay(Path(tmp))
    path = DATA/"history.csv"
    if args.write:
        path.write_text(history)
    else:
        require(path.read_text() == history, "history drift")
