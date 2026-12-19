"""Offline comparison of exact repair prompts, with no model usage claims."""
import argparse
import json
from pathlib import Path
import subprocess

from ailig import ai_typed_patch_0_4 as patch
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.memory_json_0_4 import equal
from tools.bench.maintenance import observe, vectors, CORPUS, HERE
from tools.context2b.selection import section, restore
from tools.m8.projection import project
from tools.novel.evaluate import require

ROOT = HERE.parents[1]
OUT = ROOT/"docs/context2b/tokens.json"
ARMS = ("source","slice","linked_cir","projection")


def count(texts):
    raw = subprocess.check_output(["node",ROOT/"tools/novel/count.cjs"],
                                  input=canonical_bytes(texts),timeout=180)
    counts = json.loads(raw)
    require(len(counts)==len(texts) and all(type(n) is int and n>0 for n in counts),"tokenizer failure")
    return counts


def choose(sizes):
    return "slice" if sizes["slice"] < sizes["source"] else "source"


def render(changed, key, case, observed, linked):
    target = next(n for n in changed["nodes"] if n["node_id"] == key)
    view = section(changed,key)
    binding = dict(base=changed["snapshot_sha256"],target=key,view=canonical_hash(view))
    # All representations receive identical task metadata and response schema.
    request = dict(instruction="Replace the named operation. Return its complete let statement only.",
                   module=changed["source_name"], function=target["function"], block=target["block"],
                   operation=target["operation"], example=case, observed=observed, binding=binding)
    views = [changed["source"],view["source"],linked,project(changed,[key])]
    prompts = [canonical_bytes(dict(request,representation=k,context=v)).decode()
               for k,v in zip(ARMS,views,strict=True)]
    return prompts, view, binding


def trial(original, row, case):
    key = row["node"]
    before = next(n for n in original["nodes"] if n["node_id"] == key)
    mutation = patch.build_patch(original,{key:row["mutation"]})
    changed = patch.apply(original,mutation,[key])["snapshot"]
    require(changed["snapshot_sha256"] == row["edited_sha256"],"input drift")
    linked = patch._replay(changed)
    require(equal(observe(linked,case),row["observed"]) and row["observed"] != case["expected"],
            "missing failure witness")
    prompts, view, binding = render(changed,key,case,row["observed"],linked)
    inverse, result = restore(changed,binding,before["statement"],[key])
    require(inverse["patch_sha256"] == row["repair_sha256"] and
            result["receipt"]["receipt_sha256"] == row["receipt_sha256"] and
            equal(original,result["snapshot"]),"repair identity mismatch")
    require(equal(observe(patch._replay(result["snapshot"]),case),case["expected"]),"failed repair")
    return prompts+[before["statement"]],view


def measure():
    records = json.loads((HERE/"changes.json").read_bytes())
    cases = vectors()
    require(canonical_hash(cases) == CORPUS == records["corpus_sha256"], "corpus drift")
    rows, identities = [], set()
    for task, edits in records["tasks"].items():
        path = HERE/(task+".ailig")
        original = patch.build_snapshot(path.read_text(),path.name)
        for i,row in enumerate(edits):
            texts, view = trial(original,row,cases[task][row["witness"]])
            rows.append(dict(task=task,index=i,lines=view["lines"],calls=len(view["callees"])))
            rows[-1]["texts"] = texts
            identities.add(row["edited_sha256"])
        print(task,len(edits),flush=True)
    require(len(rows)==len(identities)==100,"missing trials")
    sizes = iter(count([text for r in rows for text in r["texts"]]))
    for row in rows:
        del row["texts"]
        for name in (*ARMS,"answer"):
            row[name] = next(sizes)
        row["selected"] = row[choose(row)]
    totals = {k:sum(r[k] for r in rows) for k in (*ARMS,"answer","selected")}
    return dict(encoding="o200k_base",inference_usage=None,controls=canonical_hash(records),
                totals=totals,rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    report = measure()
    if args.output:
        args.output.write_bytes(canonical_bytes(report)+b"\n")
    else:
        require(equal(json.loads(OUT.read_bytes()),report),"measurement drift")
    print(report["totals"])
