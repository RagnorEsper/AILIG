"""Paired G1/G6 diagnostic experiment."""
from hashlib import sha256
import json
from pathlib import Path

from tools.diagnostics.branch import diagnose, REASON
from tools.novel.evaluate import DOCS, exercise, inputs, oracle, require

OUT = DOCS.parent/"diagnostics/trial.json"
ORDER = [("G1", False), ("G1", True), ("G6", True), ("G6", False)]


def original(task):
    return (DOCS/"first"/(task+".ailig")).read_text(encoding="utf8")


def prompt(source, enhanced):
    error = diagnose(source, enhanced)
    require(error is not None, "expected a rejected input")
    return ("Fix this AILIG 0.3 program. Preserve behavior, signatures and types. "
            "Return only the complete corrected source, no markdown. No tools.\n"
            + error + "\n" + source)


def replay(records):
    from tempfile import TemporaryDirectory
    from tools.novel.evaluate import compile_both
    seed = (DOCS/"seed.txt").read_text().strip()
    stats = {key: dict(attempts=0, tokens=0, repeated=0, passed=0, cases=0)
             for key in ("original", "enhanced")}
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        for task in ("G1", "G6"):
            require(compile_both(directory, original(task)) is None, "expected branch rejection")
        for (task, enhanced), rows in zip(ORDER, records, strict=True):
            totals = stats["enhanced" if enhanced else "original"]
            source = original(task)
            require(1 <= len(rows) <= 2, "attempt count")
            for attempt, row in enumerate(rows):
                digest = sha256(prompt(source, enhanced).encode()).hexdigest()
                require(row["task"] == task and row["enhanced"] is enhanced and
                        row["prompt_sha256"] == digest, "request drift")
                usage = row["usage"]
                totals["attempts"] += 1
                totals["tokens"] += usage["input_tokens"] + usage["output_tokens"]
                source = row["answer"]
                error = diagnose(source)
                if error:
                    totals["repeated"] += int(REASON in error)
                    require(len(rows) == 2, "missing second attempt")
                    continue
                require(attempt == len(rows)-1, "extra attempt")
                result = exercise(directory, source, ((args, oracle(task, args))
                                                      for args in inputs(seed, task)))
                totals["passed"] += int(result["status"] == "passed")
                totals["cases"] += result["executions"]
                print(task, enhanced, result["status"], result["executions"], flush=True)
    return stats


if __name__ == "__main__":
    results = replay(json.loads(OUT.read_text()))
    for stats in results.values():
        require(stats["passed"] == 2 and stats["cases"] == 725 and
                stats["attempts"] == 2 and stats["repeated"] == 0, "diagnostic trial drift")
    print(results)
