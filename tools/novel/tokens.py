"""Retokenize only the sealed prompt payloads and literal answer files, offline."""
import argparse
import json
from pathlib import Path
import subprocess

from ailig import ai_typed_patch_0_4 as patch
from ailig.canonical import canonical_bytes
from ailig.memory_json_0_4 import equal
from tools.m9.evidence import read
from tools.m8.projection import project
from tools.novel.tasks import ARMS, DOCS, answer_path, prompts, repair_source, seal


def render(task, arm):
    """Same task and examples in each representation, for size comparison only."""
    snapshot = patch.build_snapshot(repair_source(task["id"]))
    if arm == "source":
        context = snapshot["source"]
    elif arm == "linked_cir":
        context = patch._replay(snapshot)
    elif arm == "projection":
        context = project(snapshot, [snapshot["nodes"][0]["node_id"]])
    else:
        raise ValueError("unknown arm")
    return canonical_bytes(dict(task, context=context, representation=arm)).decode()


def count():
    seed = (DOCS / "seed.txt").read_text().strip()
    if not equal(seal(seed), read(DOCS / "commitment.json")):
        raise ValueError("unsealed prompt")
    tasks = prompts(seed)
    texts = []
    details = {}
    for key, task in tasks.items():
        retry = DOCS / "retry" / (key + ".ailig")
        texts.extend([canonical_bytes(task).decode(), answer_path(key).read_bytes().decode(),
                      retry.read_bytes().decode() if retry.exists() else ""])
    paired = [(name, arm) for name in tasks if name.startswith("R") for arm in ARMS]
    for name, arm in paired:
        text = render(tasks[name], arm)
        if tasks[name]["representation"] == arm and text.encode() != canonical_bytes(tasks[name]):
            raise ValueError("representation differs from sealed prompt")
        texts.append(text)
    result = subprocess.run(["node", Path(__file__).with_name("count.cjs")], input=canonical_bytes(texts),
                            check=True, capture_output=True, timeout=60)
    counts = json.loads(result.stdout)
    if len(counts) != len(texts) or any(type(n) is not int or n < 0 for n in counts):
        raise ValueError("incomplete local counts")
    fields = ["prompt", "first", "retry"]
    totals = {}
    for index, (key, task) in enumerate(tasks.items()):
        arm = task.get("representation", "generation" if key.startswith("G") else "prediction")
        row = dict(zip(fields, counts[3*index:3*index+3], strict=True))
        details[key] = dict(arm=arm, **row)
        for group in ("all", arm):
            summary = totals.setdefault(group, dict.fromkeys(fields, 0))
            for field, value in row.items():
                summary[field] += value
    paired_counts = {}
    for (name, arm), value in zip(paired, counts[3*len(tasks):], strict=True):
        paired_counts.setdefault(name, {})[arm] = value
    comparison = dict(tasks=paired_counts, totals={
        arm: sum(row[arm] for row in paired_counts.values()) for arm in ARMS})
    return dict(schema="ailig.local-retokenization/0.1", encoding="o200k_base", tokenizer="tiktoken@1.0.22",
                scope="canonical task JSON and verbatim answer files including final LF",
                provider_usage=None, totals=totals, tasks=details, paired_size_only=comparison)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = count()
    path = DOCS / "tokens.json"
    if args.check:
        if not equal(report, read(path)):
            raise ValueError("retokenization mismatch")
    else:
        path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf8")
    print(report["totals"])
