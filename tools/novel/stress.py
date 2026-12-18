"""Generated compiler and runtime stress tests, separate from the model's score."""
import argparse
import json
from pathlib import Path
import tempfile
from time import monotonic

from ailig.canonical import canonical_bytes, canonical_hash
from ailig.memory_json_0_4 import equal
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from tools.m9.evidence import read
from tools.novel.evaluate import compile_both, execute_both, require
from tools.novel.tasks import DOCS, MAX

SIZES = (64, 512, 2048, 4096)


def source(rounds):
    lines = ["ailig 0.3", "module novel.stress", "profile pure",
             "export fn main(x:u64) -> u64", "  block entry(x:u64)",
             "    let factor:u64 = 5", "    let term:u64 = 3"]
    previous = "x"
    for index in range(rounds):
        lines.append(f"    let m{index}:u64 = u64.mul.wrapping {previous} factor")
        lines.append(f"    let s{index}:u64 = u64.add.wrapping m{index} term")
        previous = f"s{index}"
    return "\n".join([*lines, f"    return {previous}", "end", ""])


def exercise(directory, rounds):
    text = source(rounds)
    ops = 2 + 2 * rounds
    artifact = compile_both(directory, text, ops)
    require(artifact is not None, "unexpected rejection")
    initial = MAX - 23
    power = 5 ** rounds
    expected = (power * initial + 3 * ((power - 1) // 4)) & MAX
    result = execute_both(directory, artifact, [initial])
    require(result["status"] == "succeeded" and equal(expected, result["receipt"]["result"]["value"]),
            "incorrect result at exact budget")
    short = dict(artifact)
    del short["artifact_sha256"]
    short["limits"] = build_structured_linked_execution_limits_0_3(32, ops - 1, 300000, 65536, 8388608)
    short["artifact_sha256"] = canonical_hash(short)
    (directory / "app.json").write_bytes(canonical_bytes(short))
    denied = execute_both(directory, short, [initial])
    require(denied["status"] == "failed" and denied["receipt"] is None
            and denied["failure"]["code"] == "operation_budget_exceeded", "wrong budget failure")
    return dict(rounds=rounds, operations=ops, input=initial, expected=expected,
                source_bytes=len(text.encode()), artifact_bytes=len(canonical_bytes(artifact)),
                exact_budget=result["outcome_sha256"], short_budget=denied["outcome_sha256"],
                short_budget_failure=denied["failure"]["code"])


def run():
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        for rounds in SIZES:
            start = monotonic()
            results.append(exercise(Path(tmp), rounds))
            print(rounds, results[-1]["operations"], results[-1]["artifact_bytes"],
                  round(monotonic() - start, 2), flush=True)
    return dict(schema="ailig.generated-stress/0.1", participant="automated", results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = run()
    path = DOCS / "stress.json"
    if args.check:
        require(equal(report, read(path)), "stress evidence changed")
    else:
        path.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf8")
