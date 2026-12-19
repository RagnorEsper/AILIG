"""Replay a sealed maintenance sequence against both structured runtimes."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_bytes, canonical_hash
from tools.bank.replay import ROOT, StructuredPackageStore03, check, compile_both, equal, require
from tools.maintenance.changes import DATA
from tools.maintenance.solution import advance, first_attempt
from tools.maintenance.tasks import fixture, suites

SEALED = "db8f8d20ecc1fcab753c25d72ec6c1fee5d6ca8b"
FROZEN = "c859e412c4070185c71ae3cda7e8258fb10804f8"


def cases():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT).strip()
    require(git("rev-parse", FROZEN+"^").decode() == SEALED,"wrong order")
    git("merge-base","--is-ancestor",FROZEN,"HEAD")
    for commit, paths in [
        (SEALED, ["docs/maintenance/TASKS.md","docs/maintenance/commitment.txt",
                  "tools/maintenance/tasks.py","tools/bank","docs/bank","tools/bench/store.ailig"]),
        (FROZEN, ["tools/maintenance/changes.py","docs/maintenance/transfer.ailig",
                  "docs/maintenance/answers.json"]),
    ]:
        require(not git("ls-tree",commit,"docs/maintenance/seed.txt"),"early reveal")
        git("diff","--exit-code",commit,"--",*paths)
    tests = suites((DATA/"seed.txt").read_text().strip())
    require(canonical_hash(tests) == (DATA/"commitment.txt").read_text().strip(),"case drift")
    return tests


def run(tmp):
    tests = cases()
    store = StructuredPackageStore03(tmp/"store")
    root, packages = fixture()
    deps = {name:compile_both(tmp,src) for name,src in packages.items()}
    for artifact in deps.values():
        store.publish(artifact)
    # Eight writes of one unit to cell zero, quota exactly one.
    witness = [0x0808080808080808,0,0,0,255,0,1,0]
    check(tmp,root,deps,[(witness,0)])
    answers = json.loads((DATA/"answers.json").read_bytes())
    require(answers["diagnosis"] == "bank.quota" and answers["mode5"] == "defer"
            and answers["question"].strip(),"missing diagnosis or clarification")
    history, roots = [], []
    for stage, suite in enumerate(tests,1):
        updated, next_packages = advance(stage,root,packages)
        if stage == 2:
            _, rejected = first_attempt(stage, root, packages)
            source = rejected["bank.index"]
            try:
                compile_both(tmp,source)
            except ValueError as error:
                require(str(error).count("duplicate value bits") == 2, "unexpected first failure")
            else:
                raise ValueError("first attempt unexpectedly accepted")
        modified = sorted(k for k,v in next_packages.items() if packages.get(k) != v)
        compiled = deps.copy()
        for name in modified:
            compiled[name] = compile_both(tmp,next_packages[name])
            store.publish(compiled[name])
        if stage == 1:
            check(tmp,updated,compiled,[(witness,1)])
        if stage in (2,3):
            # Keep new unrelated dependencies present to isolate signature errors.
            check(tmp,root,compiled,[],"signature mismatch")
            check(tmp,updated,{**compiled,**deps},[],"signature mismatch")
        result = check(tmp,updated,compiled,suite)
        history.append(dict(stage=stage,corrections=2 if stage == 2 else 0,modified=modified+["bank.transaction"]*(updated!=root),
                            identities={n:a["artifact_sha256"] for n,a in compiled.items()},
                            result=result))
        roots.append(updated)
        root, packages, deps = updated, next_packages, compiled
        print(stage,"accepted",flush=True)
    for row in reversed(history[:-1]):
        i = row["stage"]-1
        restored = {n:store.load(identity) for n,identity in row["identities"].items()}
        require(equal(row["result"],check(tmp,roots[i],restored,tests[i])),"rollback mismatch")
        print(i+1,"restored",flush=True)
    return history


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        report = run(Path(tmp))
    if args.output:
        args.output.write_bytes(canonical_bytes(report)+b"\n")
    else:
        require(equal(json.loads((DATA/"report.json").read_bytes()),report),"report drift")
