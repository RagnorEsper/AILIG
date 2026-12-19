"""Compare the actual state after each instruction, including failed assignments."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_bytes, canonical_hash
from tools.bench import pilot
from tools.interpreter.oracle import corpus
from tools.novel.evaluate import compile_both, execute_both, require

DATA = pilot.ROOT / "docs/interpreter"
SEALED = "a91004279e6de6b6a11855784afd172665ed45c9"
FROZEN = "d7de651a58649b7819450ef2b57374ad7b909b7a"
MASK = (1 << 52)-1
STATUS = ("ok","syntax","unbound","division_by_zero","range")


def scripts():
    def git(*args):
        return subprocess.check_output(["git",*args], cwd=pilot.ROOT).strip()
    require(git("rev-parse",FROZEN+"^").decode() == SEALED, "unexpected commit order")
    git("merge-base","--is-ancestor",FROZEN,"HEAD")
    for commit, paths in [(SEALED, ["tools/interpreter/oracle.py", "docs/interpreter/commitment.txt"]),
                          (FROZEN, ["docs/interpreter/assign.ailig"])]:
        require(not git("ls-tree", commit, "docs/interpreter/seed.txt"), "early reveal")
        git("diff","--exit-code",commit,"--",*paths)
    programs = corpus((DATA/"seed.txt").read_text().strip())
    require(canonical_hash(programs) == (DATA/"commitment.txt").read_text().strip(),"script drift")
    return programs


def controls(tmp, programs):
    here = Path(__file__).resolve().parent
    for cmd in (["cc", "-O2", "-Wall", "-Wextra", "-Werror", here/"control.c"],
                ["rustc", "--edition", "2024", "-D", "warnings", "-O", here/"control.rs"]):
        exe = tmp/cmd[0]
        subprocess.run([*cmd, "-o", exe], check=True, timeout=90)
        for script in programs:
            data = "".join(text+"\n" for text, _ in script)
            output = subprocess.check_output([exe], input=data, text=True, timeout=10)
            require(output.splitlines() == [str(v) for _,v in script], "control mismatch")


def run(tmp, programs):
    controls(tmp, programs)
    artifact = compile_both(tmp,(DATA/"assign.ailig").read_text())
    counts = Counter()
    receipts = []
    recoveries = 0
    for program in programs:
        state = 0
        failed = False
        for text, target in program:
            raw = text.encode("ascii")
            require(len(raw) <= 8, "instruction exceeds input word")
            args = [len(raw),state,int.from_bytes(raw,"little")]
            out = execute_both(tmp,artifact,args)
            require(out["status"] == "succeeded", "unexpected trap")
            word = out["receipt"]["result"]["value"]
            require(word == target, (text,state,word,target))
            code = word >> 56
            counts[STATUS[code]] += 1
            if code:
                require(word & MASK == state,"failed assignment mutated state")
            elif failed:
                recoveries += 1
            failed = bool(code)
            state = word & MASK
            receipts.append(out["outcome_sha256"])
    require(set(counts) == set(STATUS) and recoveries > 0,"missing coverage")
    return dict(programs=len(programs),steps=len(receipts),counts=dict(counts),recoveries=recoveries,
                artifact=artifact["artifact_sha256"],outcomes=canonical_hash(receipts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        report = run(Path(directory),scripts())
    if args.output:
        args.output.write_bytes(canonical_bytes(report)+b"\n")
    else:
        require(json.loads((DATA/"report.json").read_bytes()) == report,"report drift")
    print(report)
