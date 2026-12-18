"""Offline export and scoring of independent single-turn repair trials. No provider calls."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from ailig import ai_typed_patch_0_4 as patch
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.memory_json_0_4 import equal
from tools.bench.corpus import TASKS, vectors
from tools.bench.maintenance import observe
from tools.bench.pilot import HERE
from tools.bench.verify import verify_changes
from tools.m8.projection import project
from tools.m9.evidence import read

ARMS = ("source", "linked_cir", "projection")
METRICS = ("input_tokens", "output_tokens", "reasoning_tokens", "elapsed_ms")
SPEC = {
    "expr": "Evaluate two-digit decimal terms DD[+-*]DD[+-*]DD left to right. Add initial to the first term.",
    "vm": "Each byte uses its two low bits for add, xor, multiply or subtract (0..3). The upper six bits are the operand. Start with initial.",
    "rle": "Encode eight 0..15 bytes as runs (length << 4) | symbol. Pack the first run most significant. Start at zero.",
    "store": "Eight byte cells start at initial. Low three command bits index a cell (0 is least significant). Store the upper five bits, except 31 increments the byte modulo 256.",
}


def prompt(arm, task, snapshot, linked, node, example, observed):
    if arm == "source":
        context = snapshot["source"]
    elif arm == "linked_cir":
        context = linked
    elif arm == "projection":
        context = project(snapshot, [node["node_id"]])
    else:
        raise ValueError("unknown representation")
    return dict(
        instruction="Repair only the target in this pure AILIG 0.3 program. Return one unindented let statement or null to abstain. Read data_hex in byte order, input is little endian u64. Arithmetic wraps modulo 2^64.",
        specification=SPEC[task], representation=arm, context=context,
        target={k: node[k] for k in ("function", "block", "operation", "line", "statement")},
        example=dict(**example, observed=observed))


def fixtures(changes):
    verify_changes(changes)
    cases = vectors()
    for task in TASKS:
        path = HERE / f"{task}.ailig"
        original = patch.build_snapshot(path.read_text(encoding="utf8"), path.name)
        for row in changes["tasks"][task]:
            identity = row["node"]
            change = patch.build_patch(original, {identity: row["mutation"]})
            snapshot = patch.apply(original, change, [identity])["snapshot"]
            if snapshot["snapshot_sha256"] != row["edited_sha256"]:
                raise ValueError("changed fixture")
            node = next(n for n in snapshot["nodes"] if n["node_id"] == identity)
            linked = patch._replay(snapshot)
            index = row["witness"]
            requests = {}
            for arm in ARMS:
                body = prompt(arm, task, snapshot, linked, node, cases[task][index], row["observed"])
                requests[arm] = dict(prompt_sha256=canonical_hash(body), prompt=body)
            yield requests, snapshot, linked, identity, cases[task], index


def export(changes, path):
    with path.open("xb") as stream:
        for requests, *_ in fixtures(changes):
            for request in requests.values():
                stream.write(canonical_bytes(request) + b"\n")


def evaluate(snapshot, identity, cases, witness, before, statement):
    if statement is None:
        return dict(status="abstained", regressions=None)
    try:
        candidate = patch.build_patch(snapshot, {identity: statement})
        updated = patch.apply(snapshot, candidate, [identity])
    except ValueError:
        return dict(status="rejected", regressions=None)
    linked = patch._replay(updated["snapshot"])
    passed = [equal(observe(linked, case), case["expected"]) for case in cases]
    regressions = [i for i, ok in enumerate(passed) if before[i] and not ok]
    status = "passed" if all(passed) else ("holdout-failed" if passed[witness] else "example-failed")
    return dict(status=status, regressions=regressions, held_out_passed=sum(passed) - int(passed[witness]),
                receipt_sha256=updated["receipt"]["receipt_sha256"])


def validate_records(data):
    if (set(data) != {"schema", "model", "tokenizer", "records"}
            or data["schema"] != "ailig.repair-trials/0.1"
            or not all(isinstance(data[k], str) and data[k].strip() for k in ("model", "tokenizer"))
            or not isinstance(data["records"], list) or len(data["records"]) != 300):
        raise ValueError("expected one model, tokenizer and 300 trials")
    records, sessions, traces = {}, set(), set()
    for row in data["records"]:
        if set(row) != {"prompt_sha256", "session_sha256", "response_sha256", "statement", *METRICS}:
            raise ValueError("incomplete record")
        statement = row["statement"]
        if statement is not None and (type(statement) is not str or len(statement.encode()) > 8192):
            raise ValueError("expected one bounded statement or null")
        for key in ("prompt_sha256", "session_sha256", "response_sha256"):
            if type(row[key]) is not str or not re.fullmatch("[0-9a-f]{64}", row[key]):
                raise ValueError("missing record identity")
        if (row["prompt_sha256"] in records or row["session_sha256"] in sessions
                or row["response_sha256"] in traces):
            raise ValueError("duplicate prompt, session or response")
        for key in METRICS:
            value = row[key]
            if value is not None and (type(value) is not int or not 0 <= value <= 2**63 - 1):
                raise ValueError("usage must be a nonnegative integer or null")
        records[row["prompt_sha256"]] = row
        sessions.add(row["session_sha256"])
        traces.add(row["response_sha256"])
    return records


def aggregate(rows):
    totals = {}
    for key in METRICS:
        values = [row[key] for row in rows if row[key] is not None]
        totals[key] = dict(available=len(values), total=sum(values) if len(values) == len(rows) else None)
    return dict(statuses=dict(Counter(row["status"] for row in rows)), metrics=totals,
                regressed_cases=sum(len(row["regressions"] or []) for row in rows))


def score(changes, data):
    records = validate_records(data)
    results = {arm: [] for arm in ARMS}
    for requests, snapshot, linked, identity, cases, witness in fixtures(changes):
        before = [equal(observe(linked, case), case["expected"]) for case in cases]
        if before[witness]:
            raise ValueError("witness no longer distinguishes mutation")
        for arm, request in requests.items():
            key = request["prompt_sha256"]
            if key not in records:
                raise ValueError("missing prompt")
            row = records.pop(key)
            result = evaluate(snapshot, identity, cases, witness, before, row["statement"])
            results[arm].append(dict(**result, prompt_sha256=key, response_sha256=row["response_sha256"],
                                     **{k: row[k] for k in METRICS}))
    if records:
        raise ValueError("unmatched trials")
    return dict(schema="ailig.repair-scores/0.1", model=data["model"], tokenizer=data["tokenizer"],
                usage_source="operator-supplied", input_sha256=canonical_hash(data),
                totals={arm: aggregate(rows) for arm, rows in results.items()}, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("changes", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--export", type=Path)
    mode.add_argument("--score", type=Path)
    options = parser.parse_args()
    changes = read(options.changes)
    if options.export:
        export(changes, options.export)
    else:
        print(json.dumps(score(changes, read(options.score)), sort_keys=True, allow_nan=False))
