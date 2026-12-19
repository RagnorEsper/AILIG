"""Offline scoring of the live pilot. No CLI or network needed."""
from collections import Counter
import json
from statistics import median
import subprocess

from tools.clarify_live.pilot import OUT, checked, digest, require

SEALED = "7b7c33c78ea35ff24033894691dbb67bb0a6c5ed"


def score(records):
    tasks = checked()
    require(len(tasks) == len(records) == 30, "incomplete")
    require(len({r["session"] for r in records}) == 30, "session reuse")
    hits, counts, usage = Counter(), Counter(), Counter()
    errors, misses, elapsed = 0, [], []
    for i, (task, row) in enumerate(zip(tasks, sorted(records, key=lambda r: r["index"]))):
        require(type(row["index"]) is int and row["index"] == i, "wrong index")
        require(row["prompt"] == digest(task["prompt"]), "wrong prompt")
        kinds = row["kinds"]
        require(kinds.count("agent_message") == 1 and
                set(kinds) <= {"agent_message", "error", "reasoning"}, "unexpected item")
        errors += kinds.count("error")
        u = row["usage"]
        require(all(type(v) is int and v >= 0 for v in u.values()), "invalid usage")
        require(u["cached_input_tokens"] <= u["input_tokens"] and
                u["reasoning_output_tokens"] <= u["output_tokens"], "invalid subset")
        usage.update(u)
        require(type(row["elapsed_ns"]) is int and row["elapsed_ns"] > 0, "bad time")
        elapsed.append(row["elapsed_ns"])
        kind = task["kind"]
        counts[kind] += 1
        if task["answer"] == row["answer"]:
            hits[kind] += 1
        else:
            misses.append(i)
    total = usage["input_tokens"] + usage["output_tokens"]
    return dict(correct=sum(hits.values()), by_kind={k:[hits[k], n] for k,n in counts.items()},
                missed=misses, usage=dict(usage), total=total, cli_errors=errors,
                median_seconds=round(median(elapsed)/1e9, 3))


if __name__ == "__main__":
    subprocess.run(["git", "merge-base", "--is-ancestor", SEALED, "HEAD"], check=True)
    subprocess.run(["git", "diff", "--exit-code", SEALED, "--",
                    "tools/clarify_live/pilot.py", "docs/clarify_live/seal.txt"], check=True)
    rows = [json.loads(line) for line in (OUT/"sessions.jsonl").read_text().splitlines()]
    print(json.dumps(score(rows), indent=2))
