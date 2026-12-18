"""Deterministic local edit and recovery controls. No model or tokenizer is used."""
import argparse
from pathlib import Path

from ailig import ai_typed_patch_0_4 as patch
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.memory_json_0_4 import equal
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
from tools.bench.corpus import TASKS, vectors
from tools.bench.pilot import CORPUS, HERE
from tools.m8.projection import project

CHANGES = {
    "u64.add.wrapping": "u64.sub.wrapping", "u64.add.checked": "u64.sub.wrapping",
    "u64.sub.checked": "u64.add.wrapping", "u64.sub.wrapping": "u64.add.wrapping",
    "u64.mul.checked": "u64.add.wrapping", "u64.mul.wrapping": "u64.add.wrapping",
    "u64.xor": "u64.and", "u64.and": "u64.or", "u64.or": "u64.and",
    "u64.shr": "u64.shl", "u64.shl": "u64.shr", "u64.eq": "u64.lt",
}
LIMITS = build_structured_linked_execution_limits_0_3(16, 1024, 2048, 4096, 65536)


def mutate(node):
    op = node["cir"]["op"]
    lhs, rhs = node["statement"].split(" = ")
    if op in CHANGES:
        return f"{lhs} = {CHANGES[op]} {rhs.split(' ', 1)[1]}"
    if op in ("const.u64", "const.u32"):
        return f"{lhs} = {int(rhs) ^ 1}"
    if rhs.startswith("call step "):
        _, _, a, b = rhs.split()
        return f"{lhs} = call step {b} {a}"
    return None


def observe(linked, case):
    u64 = next(t["type_sha256"] for t in linked["interface"]["types"] if t["type"].get("name") == "u64")
    word = int.from_bytes(bytes.fromhex(case["data_hex"]), "little")
    args = [dict(type_sha256=u64, value=v) for v in (word, case["initial"])]
    result = execute_structured_linked_module_outcome_0_3(linked, "main", args, LIMITS)
    if result["status"] == "failed":
        return {"failure": result["failure"]["code"]}
    return result["receipt"]["result"]["value"]


def edits(task, cases):
    path = HERE / f"{task}.ailig"
    original = patch.build_snapshot(path.read_text(encoding="utf8"), path.name)
    valid = patch._replay(original)
    if not all(equal(observe(valid, case), case["expected"]) for case in cases):
        raise ValueError(f"{task} control did not match the oracle")
    rows = []
    for node in original["nodes"]:
        replacement = mutate(node)
        if replacement is None:
            continue
        identity = node["node_id"]
        forward = patch.build_patch(original, {identity: replacement})
        changed = patch.apply(original, forward, [identity])["snapshot"]
        linked = patch._replay(changed)
        for index, case in enumerate(cases):
            observed = observe(linked, case)
            if not equal(observed, case["expected"]):
                break
        else:
            # A mutation without a behavioral witness cannot serve as a repair test.
            continue
        inverse = patch.build_patch(changed, {identity: node["statement"]})
        restored = patch.apply(changed, inverse, [identity])
        if not equal(original, restored["snapshot"]):
            raise ValueError("edit did not restore all nodes and source bytes")
        if not equal(observe(patch._replay(restored["snapshot"]), case), case["expected"]):
            raise ValueError("repaired program failed its behavioral witness")
        view = project(changed, [identity])
        sizes = dict(source=len(changed["source"].encode()), linked_cir=len(canonical_bytes(linked)),
                     projection=len(canonical_bytes(view)), patch=len(canonical_bytes(inverse)))
        rows.append(dict(node=identity, line=node["line"], mutation=replacement,
                         witness=index, observed=observed, expected=case["expected"],
                         edited_sha256=changed["snapshot_sha256"], repair_sha256=inverse["patch_sha256"],
                         receipt_sha256=restored["receipt"]["receipt_sha256"], bytes=sizes))
        if len(rows) == 25:
            break
    if len(rows) != 25:
        raise ValueError(f"{task} has only {len(rows)} witnessed edits")
    return rows


def run():
    cases = vectors()
    if canonical_hash(cases) != CORPUS:
        raise ValueError("different corpus")
    tasks = {task: edits(task, cases[task]) for task in TASKS}
    rows = [row for items in tasks.values() for row in items]
    if len({row["edited_sha256"] for row in rows}) != 100:
        raise ValueError("repeated change")
    totals = {key: sum(row["bytes"][key] for row in rows) for key in rows[0]["bytes"]}
    return dict(schema="ailig.maintenance-controls/0.1", corpus_sha256=CORPUS,
                method="known inverse, one independent operation per case",
                inference_usage=None, tasks=tasks, total_bytes=totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run()
    args.output.write_bytes(canonical_bytes(report) + b"\n")
    print("Verified 100 witnessed changes and inverse patches.", canonical_hash(report))
