"""Replay cumulative source changes, then undo the entire chain."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_hash
from tools.bench.pilot import ROOT, TREE
from tools.chain.oracle import cases, expected, OPS, WIDTHS
from tools.chain.source import BASE, source
from tools.novel.evaluate import exercise, require

DATA = ROOT / "docs/chain"
SEALED = "b9269796920394124da4d348f574488fed5fa111"
FROZEN = "1cd07ede4727c965b1f6e70944ac13a8ab87381f"


def digest(text):
    return sha256(text.encode()).hexdigest()


@dataclass(frozen=True)
class Edit:
    parent: str
    child: str
    index: int
    removed: tuple
    inserted: tuple

    def apply(self, text, undo=False):
        before, after = (self.child, self.parent) if undo else (self.parent, self.child)
        old, new = (self.inserted, self.removed) if undo else (self.removed, self.inserted)
        require(digest(text) == before, "wrong revision")
        lines = text.splitlines(True)
        stop = self.index + len(old)
        require(tuple(lines[self.index:stop]) == old, "edit context mismatch")
        lines[self.index:stop] = new
        result = "".join(lines)
        require(digest(result) == after, "incorrect target")
        return result


def edit(before, after):
    a, b = before.splitlines(True), after.splitlines(True)
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    while min(len(a), len(b)) > i and a[-1] == b[-1]:
        a.pop()
        b.pop()
    require(before != after, "empty edit")
    return Edit(digest(before), digest(after), i, tuple(a[i:]), tuple(b[i:]))


def verify_history():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    require(git("rev-parse", FROZEN + "^") == SEALED and git("rev-parse", "HEAD:ailig") == TREE,
            "unexpected history")
    subprocess.run(["git", "merge-base", "--is-ancestor", FROZEN, "HEAD"], cwd=ROOT, check=True)
    for commit, files in [(SEALED, ["tools/chain/oracle.py", "docs/chain/commitment.txt"]),
                          (FROZEN, ["tools/chain/source.py", "docs/chain/alu.ailig"])]:
        require(not git("ls-tree", commit, "docs/chain/seed.txt"), "seed published too soon")
        subprocess.run(["git", "diff", "--exit-code", commit, "--", *files], cwd=ROOT, check=True)


def replay(tmp):
    verify_history()
    seed = bytes.fromhex((DATA / "seed.txt").read_text())
    vectors = [list(cases(seed, i)) for i in range(1, 101)]
    require(canonical_hash(vectors) == (DATA / "commitment.txt").read_text().strip(), "invalid inputs")
    text, changes = BASE, []
    rows = ["version,width,operation,source_sha256,artifact_sha256,evidence_sha256"]
    for i, tests in enumerate(vectors, 1):
        change = edit(source(i-1), source(i))
        candidate = change.apply(text)
        result = exercise(tmp, candidate, tests)
        require(result["status"] == "passed", f"version {i}: {result}")
        group, op = divmod(i-1, 25)
        rows.append(f"{i},{WIDTHS[group]},{OPS[op]},{change.child}," +
                    result["artifact_sha256"] + "," + result["evidence_sha256"])
        text = candidate
        changes.append(change)
        if i % 25 == 0:
            print(i, "accepted", flush=True)
    require(text == (DATA / "alu.ailig").read_text(), "final source mismatch")
    sweep = [([i, 123456789, 987654321], expected(i, 123456789, 987654321, 100)) for i in range(100)]
    require(exercise(tmp, text, sweep)["status"] == "passed", "final regression")
    for change in reversed(changes):
        text = change.apply(text, undo=True)
    require(text == BASE, "rollback mismatch")
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        log = replay(Path(directory))
    if args.output:
        args.output.write_text(log)
    else:
        require(log == (DATA / "history.csv").read_text(), "history drift")
