"""Verify prospective trials offline against both AILIG implementations."""
import json
from pathlib import Path
import tempfile

from tools.context2b.coverage_eval import edit, failures
from tools.context2b.holdout import ARMS, OUT, correct, damaged, draw, jobs, prompt, sha256
from tools.context2b.localize import require, validate
from tools.context2b.recovery import baseline, model, vectors


def controls(seed):
    cases = vectors(seed)[4]
    # Change state even when a high byte is preserved, so rollback is observable.
    for value in (1, 2, 4, 8, 16, 32, 64):
        args = [0x0909090909090909, 0, 0, 1, 0, 0, 1, value]
        cases.append([args, model(5, args)])
    for cell in range(8):
        batch = int.from_bytes(bytes([8+cell])*8, "little")
        for quota in (0, 1):
            args = [batch, 0, 0, 0, 255, 0, quota, 0]
            cases.append([args, model(5, args)])
    return cases


def verify_cases(seed):
    cases = controls(seed)
    for i, pair in enumerate(draw(seed)):
        for change in pair:
            modules = baseline()
            edit(modules, *change)
            failures(modules, cases)
        print(i, failures(damaged(pair), cases), "failures", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        validate(Path(tmp), baseline(), cases)


def audit(data):
    stats = {arm: dict(first=0, solved=0, attempts=0, tokens=0, more=0,
                       reasoning=0, cached=0) for arm in ARMS}
    for (i, pair, arm), rows in zip(jobs(data["seed"]), data["records"], strict=True):
        require(1 <= len(rows) <= 2, "invalid attempt count")
        result = stats[arm]
        for attempt, row in enumerate(rows):
            previous = rows[0]["answer"] if attempt else None
            digest = sha256(prompt(pair, arm, previous).encode()).hexdigest()
            require(row["prompt_sha256"] == digest and row["arm"] == arm
                    and row["index"] == i, "request drift")
            usage = row["usage"]
            for key in ("input_tokens", "output_tokens", "cached_input_tokens",
                        "reasoning_output_tokens"):
                require(type(usage[key]) is int and usage[key] >= 0, "invalid usage")
            require(usage["input_tokens"] >= usage["cached_input_tokens"] and
                    usage["output_tokens"] >= usage["reasoning_output_tokens"], "usage drift")
            result["attempts"] += 1
            result["tokens"] += usage["input_tokens"] + usage["output_tokens"]
            result["cached"] += usage["cached_input_tokens"]
            result["reasoning"] += usage["reasoning_output_tokens"]
            result["more"] += int(row["answer"] == "MORE")
            if not correct(pair, row["answer"]):
                require(len(rows) == 2, "missing retry")
                continue
            require(attempt == len(rows)-1, "redundant retry")
            fixed = damaged(pair)
            bad = {(name, var): value for name, var, _, value in pair}
            for line in row["answer"].splitlines():
                name, var, value = line.split()
                edit(fixed, name, var, bad[name, var], int(value))
            require(fixed == baseline(), "repair drift")
            result["first"] += int(attempt == 0)
            result["solved"] += 1
    return stats


if __name__ == "__main__":
    record = json.loads(OUT.read_text())
    results = audit(record)
    require(results["guarded"]["first"] == 6 and results["combined"]["more"] == 1
            and all(r["solved"] == 6 for r in results.values()), "outcome drift")
    print(results)
    verify_cases(record["seed"])
