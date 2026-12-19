"""Offline M8 evaluation of fixed candidate selection and independent regression checks."""
import argparse
import json
import time
import tracemalloc
from pathlib import Path

from ailig import graph_transaction_0_5 as cfg
from ailig.ai_typed_patch_0_4 import build_snapshot, _replay
from ailig.canonical import canonical_hash
from ailig.memory_json_0_4 import equal
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3

SOURCE = """ailig 0.3
module bench
profile pure
export fn pick(x:u64, y:u64, z:u64) -> u64
  block entry(x:u64, y:u64, z:u64)
    return x
end
"""
SITE = ("bench", "pick", "entry")
EVIDENCE = Path(__file__).with_name("evidence") / "cfg_benchmark_0_5.json"


def tasks():
    base = [build_snapshot(SOURCE)]
    linked = _replay(base[0])
    ty = next(t["type_sha256"] for t in linked["interface"]["types"] if t["type"].get("name") == "u64")

    def case(x, y, z):
        return dict(module="bench", entrypoint="pick",
                    arguments=[dict(type_sha256=ty, value=v) for v in (x, y, z)],
                    expected=dict(type_sha256=ty, value=y))

    alternatives = {v: cfg.propose(base, {SITE: "return " + v}) for v in ("y", "z", "missing")}
    held = [case(5, 5, 7), case(0, 9, 1), case(0, 0, 0)]
    for name, order, example, scope in [
        ("first", ["y", "z"], case(1, 2, 3), True),
        ("retry", ["missing", "z", "y"], case(1, 2, 3), True),
        ("no-match", ["z"], case(1, 2, 3), True),
        ("denied", ["y"], case(1, 2, 3), False),
        ("ambiguous", ["z", "y"], case(1, 2, 2), True),
    ]:
        request = dict(command="repair_cfg", snapshots=base, candidates=[alternatives[k] for k in order],
                       allowed=[list(SITE)] if scope else [], cases=[example])
        yield name, request, held


def _evaluate(snapshot, cases, limits):
    linked = _replay(snapshot)
    outcomes = []
    for case in cases:
        out = execute_structured_linked_module_outcome_0_3(
            linked, case["entrypoint"], case["arguments"], limits)
        passed = out["status"] == "succeeded" and equal(case["expected"], out["receipt"]["result"])
        outcomes.append(dict(passed=passed, outcome_sha256=out["outcome_sha256"]))
    return outcomes


def benchmark():
    rows = []
    for name, req, held in tasks():
        scope = {tuple(site) for site in req["allowed"]}
        args = (req["snapshots"], req["candidates"], scope, req["cases"])
        report = cfg.repair(*args)
        cfg.verify_repair(report, *args)
        before = _evaluate(req["snapshots"][0], held, report["limits"])
        selected = report.get("result")
        after = _evaluate(selected["snapshots"][0], held, report["limits"]) if selected else None
        regressions = [i for i, (a, b) in enumerate(zip(before, after or before, strict=True))
                       if a["passed"] and not b["passed"]]
        status = "abstained" if not selected else (
            "passed" if all(r["passed"] for r in after) else "holdout-failed")
        rows.append(dict(task=name, request_sha256=canonical_hash(req), holdout_sha256=canonical_hash(held),
                         report_sha256=report["report_sha256"], status=status, before=before, after=after,
                         regressions=regressions, attempts=[r["status"] for r in report["attempts"]]))
    totals = {status: sum(r["status"] == status for r in rows)
              for status in ("passed", "abstained", "holdout-failed")}
    totals.update(attempts=sum(len(r["attempts"]) for r in rows),
                  regressions=sum(len(r["regressions"]) for r in rows),
                  rejected=sum(r["attempts"].count("rejected") for r in rows),
                  example_failures=sum(r["attempts"].count("example-failed") for r in rows))
    result = dict(schema="ailig.cfg-benchmark/0.5", candidates="fixed", model=None, tokenizer=None,
                  tokens=None, tasks=rows, totals=totals)
    return dict(result, benchmark_sha256=canonical_hash(result))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    if args.measure:
        tracemalloc.start()
    start = time.perf_counter_ns()
    result = benchmark()
    if args.measure:
        elapsed = time.perf_counter_ns() - start
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    if args.check and not equal(result, json.loads(EVIDENCE.read_text(encoding="utf-8"))):
        raise SystemExit("CFG benchmark evidence mismatch")
    output = result["totals"] if args.check else result
    if args.measure:
        output = dict(result=output, elapsed_ns=elapsed, peak_python_bytes=peak)
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
