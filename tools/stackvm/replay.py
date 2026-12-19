"""Verify the complete packed VM state on both AILIG implementations."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_bytes, canonical_hash
from tools.bench import pilot
from tools.novel.evaluate import compile_both, execute_both, require
from tools.stackvm.oracle import model, vectors

DATA = pilot.ROOT / "docs/stackvm"
SEALED = "d636d409c069f720ab752b1044ced9308e7a98f3"
FROZEN = "a4d0c4d3a48af41ec9766a1f57fe72fe7eaa949f"
STATUS = ("running","halt","invalid","underflow","overflow","address","budget")


def samples():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=pilot.ROOT).strip()
    require(git("rev-parse", FROZEN+"^").decode() == SEALED, "unexpected commit order")
    git("merge-base", "--is-ancestor", FROZEN, "HEAD")
    for rev, paths in [(SEALED, ["tools/stackvm/oracle.py","docs/stackvm/commitment.txt"]),
                       (FROZEN, ["docs/stackvm/machine.ailig"])]:
        require(not git("ls-tree",rev,"docs/stackvm/seed.txt"), "early reveal")
        git("diff","--exit-code",rev,"--",*paths)
    rows = vectors((DATA/"seed.txt").read_text().strip())
    require(canonical_hash(rows) == (DATA/"commitment.txt").read_text().strip(), "corpus drift")
    programs = [(bytes.fromhex(text),word) for text,word in rows]
    require({p[0] for p,_ in programs if p} == set(range(256)), "incomplete first byte coverage")
    return programs


def execute(tmp, artifact, program):
    require(len(program) <= 8, "program exceeds eight bytes")
    result = execute_both(tmp,artifact,[int.from_bytes(program,"little"),len(program)])
    require(result["status"] == "succeeded", "unexpected runtime trap")
    return result["receipt"]["result"]["value"], result["outcome_sha256"]


def controls(tmp, programs):
    here = Path(__file__).resolve().parent
    data = "".join(f"{int.from_bytes(p, 'little')} {len(p)}\n" for p,_ in programs)
    for cmd in (["cc", "-O2", "-Wall", "-Wextra", "-Werror", here/"control.c"],
                ["rustc", "--edition", "2024", "-D", "warnings", "-O", here/"control.rs"]):
        exe = tmp/cmd[0]
        subprocess.run([*cmd, "-o", exe], check=True, timeout=90)
        output = subprocess.check_output([exe], input=data, text=True, timeout=10)
        require(output.splitlines() == [str(target) for _,target in programs], "control mismatch")


def run(tmp):
    programs = samples()
    extra = [bytes([16+n,48,118,17,80,97,0]) for n in range(16)]
    programs += [(p,model(p)) for p in extra]
    controls(tmp, programs)
    artifact = compile_both(tmp,(DATA/"machine.ailig").read_text())
    counts = Counter()
    receipts = []
    for program, target in programs:
        actual, receipt = execute(tmp,artifact,program)
        require(actual == target, (program.hex(),actual,target))
        counts[STATUS[actual >> 60]] += 1
        receipts.append(receipt)
    require(set(counts) == set(STATUS[1:]),"missing status")
    return dict(programs=len(programs),additional=len(extra),counts=dict(counts),
                artifact=artifact["artifact_sha256"],outcomes=canonical_hash(receipts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        report = run(Path(tmp))
    if args.output:
        args.output.write_bytes(canonical_bytes(report)+b"\n")
    else:
        require(json.loads((DATA/"report.json").read_bytes()) == report,"report drift")
    print(report)
