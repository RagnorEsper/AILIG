"""Check a saved or newly generated pilot report without trusting its summaries."""
import argparse
from pathlib import Path
import re

from ailig.canonical import canonical_hash
from ailig.memory_json_0_4 import equal
from tools.bench.pilot import (
    BATCH_SIZES, CORPUS, LANGUAGES, REFERENCE, SAMPLE_INDEX, TASKS, TREE, sources, summarize,
)
from tools.m9.evidence import read

RESULTS = "6caad83dd3489a95a907fe4377515aea555ba73d2c4c43793830c106c9ad0209"
CHANGES = "0057e037014df1f8f7ee6e98155ef5fb522d0ac9a41f2205829e3a15583a44cc"


def verify(report):
    if (report["schema"] != "ailig.comparison-pilot/0.1" or report["reference"] != REFERENCE
            or report["ailig_tree"] != TREE or report["corpus_sha256"] != CORPUS
            or report["inference_usage"] is not None or report["sources"] != sources()
            or report["measurement_scope"] != "fresh process with input and output"):
        raise ValueError("wrong experiment identity")
    if (set(report["binaries"]) != set(LANGUAGES) or report["environment"]["arch"] != "x86_64"
            or not all(re.fullmatch("[a-f0-9]{64}", d) for d in
                       [report["helper_sha256"], *report["binaries"].values()])):
        raise ValueError("missing build evidence")
    count = report["samples"]
    if type(count) is not int or not 0 <= count <= 99 or (count and count % 2 == 0):
        raise ValueError("wrong sample count")
    results = report["results"]
    if set(results) != set(TASKS):
        raise ValueError("wrong tasks")
    controls = {}
    for task, data in results.items():
        if set(data) != {str(size) for size in (1, *BATCH_SIZES)}:
            raise ValueError("wrong batch sizes")
        controls[task] = {}
        for size, entry in data.items():
            fields = {"cases", "artifact_sha256"}
            if count:
                fields.update(("measurements", "sample_case"))
            if set(entry) != fields:
                raise ValueError("wrong measurement fields")
            controls[task][size] = dict(cases=entry["cases"], artifact_sha256=entry["artifact_sha256"])
            if not count:
                continue
            index = SAMPLE_INDEX[task] if size == "1" else 0
            if not equal(index, entry["sample_case"]) or set(entry["measurements"]) != set(LANGUAGES):
                raise ValueError("wrong measured case or language")
            for block in entry["measurements"].values():
                rows = block["samples"]
                if not isinstance(rows, list) or len(rows) != count or not equal(summarize(rows), block):
                    raise ValueError("incorrect process metrics")
    if canonical_hash(controls) != RESULTS:
        raise ValueError("wrong corpus, artifact or result")


def verify_changes(report):
    if canonical_hash(report) != CHANGES:
        raise ValueError("maintenance controls changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pilot", type=Path)
    parser.add_argument("changes", type=Path)
    args = parser.parse_args()
    verify(read(args.pilot))
    verify_changes(read(args.changes))
    print("Verified 288 results and 100 maintenance cases.")
