"""Replay the five linked store versions against committed behavior."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_bytes, canonical_hash
from tools.bank.oracle import vectors
from tools.bank.revisions import DATA, ROOT, sources
from tools.modules.replay import (
    StructuredPackageStore03, build_structured_package_lock_0_3,
    build_structured_project_manifest_0_3, compare, compile_both, equal, require,
)

SEALED = "05555b1a9d4303971a2275251471a209beaf65de"
FROZEN = "fae0fd1413d009222ffb03c8d8a03db8065d10bc"


def committed_cases():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT).strip()
    require(git("rev-parse", FROZEN+"^").decode() == SEALED, "unexpected history")
    git("merge-base", "--is-ancestor", FROZEN, "HEAD")
    for commit, files in [(SEALED, ["tools/bank/oracle.py", "docs/bank/commitment.txt"]),
                          (FROZEN, ["tools/bank/revisions.py", "docs/bank/index.ailig",
                                    "docs/bank/quota.ailig", "tools/bench/store.ailig"])]:
        require(not git("ls-tree", commit, "docs/bank/seed.txt"), "premature reveal")
        git("diff", "--exit-code", commit, "--", *files)
    tests = vectors((DATA/"seed.txt").read_text().strip())
    require(canonical_hash(tests) == (DATA/"commitment.txt").read_text().strip(), "case drift")
    return tests


def check(tmp, root, deps, cases, reject=None):
    base = deps["bench.store"]
    typ = next(t["type_sha256"] for t in base["linked"]["interface"]["types"]
               if t["type"].get("name") == "u64")
    tests = [dict(name=f"case{i:03}", arguments=[dict(type_sha256=typ, value=v) for v in args],
                  expected=dict(status="succeeded", value=answer))
             for i, (args, answer) in enumerate(cases)]
    manifest = build_structured_project_manifest_0_3("bank", "pipeline.ailig",
        sha256(root.encode()).hexdigest(), "main", base["limits"], tests)
    lock = build_structured_package_lock_0_3(manifest["manifest_sha256"], [
        dict(name=k, artifact_sha256=v["artifact_sha256"]) for k, v in sorted(deps.items())])
    return compare(tmp, root, deps, manifest, lock, reject)


def controls(tmp, suites):
    here = Path(__file__).resolve().parent
    commands = [["cc", "-O2", "-std=c17", "-Wall", "-Wextra", "-Werror", here/"control.c"],
                ["rustc", "--edition", "2024", "-D", "warnings", "-O", here/"control.rs"]]
    rows, outputs = [], []
    for version, suite in enumerate(suites, 1):
        for args, answer in suite:
            rows.append(" ".join(map(str, [version, *args])))
            outputs.append(str(answer))
    for command in commands:
        binary = tmp/command[0]
        subprocess.run([*command, "-o", binary], check=True, timeout=90)
        raw = subprocess.check_output([binary], input="\n".join(rows)+"\n", text=True, timeout=10)
        require(raw.splitlines() == outputs, f"control mismatch: {command[0]}")


def replay(tmp):
    cases = committed_cases()
    controls(tmp, cases)
    store = StructuredPackageStore03(tmp/"store")
    previous, deps, history = {}, {}, []
    for version, suite in enumerate(cases, 1):
        root, current = sources(version)
        changed = sorted(k for k, text in current.items() if previous.get(k) != text)
        updated = dict(deps)
        for key in changed:
            updated[key] = compile_both(tmp, current[key])
            store.publish(updated[key])
        if version == 3:
            check(tmp, root, deps, suite, "signature mismatch")
            check(tmp, sources(2)[0], updated, cases[1], "signature mismatch")
        if version in (2, 4):
            check(tmp, root, deps, suite, "not locked")
        result = check(tmp, root, updated, suite)
        delta = sum(a != b for a, b in zip(cases[version-2], suite)) if version > 1 else 0
        require(version == 1 or delta > 0, "unchanged behavior")
        history.append(dict(version=version, changed=["bank.transaction", *changed],
                            artifacts={k: v["artifact_sha256"] for k, v in updated.items()},
                            changed_results=delta, result=result))
        previous, deps = current, updated
        print(version, "accepted", flush=True)
    for entry in reversed(history[:-1]):
        version = entry["version"]
        restored = {k: store.load(v) for k, v in entry["artifacts"].items()}
        actual = check(tmp, sources(version)[0], restored, cases[version-1])
        require(equal(actual, entry["result"]), "rollback mismatch")
        print(version, "restored", flush=True)
    return history


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        history = replay(Path(directory))
    if args.output:
        args.output.write_bytes(canonical_bytes(history)+b"\n")
    else:
        require(equal(history, json.loads((DATA/"history.json").read_bytes())), "history drift")
