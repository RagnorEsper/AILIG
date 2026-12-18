"""Compare one and six complete calls in the same Linux CLI build."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile

from ailig.canonical import canonical_bytes, canonical_hash
from tools.bench import pilot
from tools.bench.verify import verify
from tools.m9.evidence import read
from tools.profile1a.probe import build
from tools.profile1a.verify import DATA


def measure(helper, cmd, count, expected):
    proc = subprocess.run([helper, *cmd], capture_output=True, check=True, timeout=90,
                          env={"LC_ALL": "C", "PATH": "", "AILIG_BENCH_COUNT": str(count)})
    if not expected or proc.stdout != expected * count:
        raise ValueError("repeated output mismatch")
    stats = json.loads(proc.stderr)
    if stats["peak_rss_kib"] == 0:
        stats["peak_rss_kib"] = None
    return stats


def collect(tmp, binary):
    controls = pilot.run(0)
    verify(controls)
    original = pilot.prepare(tmp)
    result = dict(reference=pilot.REFERENCE, tree=pilot.TREE, calls=6,
                  environment=controls["environment"], binary=pilot.digest(binary),
                  original=pilot.digest(original["ailig"]), results={})
    for task in pilot.TASKS:
        rows = result["results"][task] = {}
        for n in (1, 16, 128):
            data = controls["results"][task][str(n)]
            app = pilot.artifact(task, tmp, n)
            if app.artifact_sha256 != data["artifact_sha256"]:
                raise ValueError("artifact drift")
            index = pilot.SAMPLE_INDEX[task] if n == 1 else 0
            identities, samples = [], []
            for i, case in enumerate(data["cases"]):
                argv = pilot.commands(task, case, original, app)["ailig"]
                expected = subprocess.check_output(argv, timeout=60)
                pilot.check_output("ailig", expected, case["expected"], app)
                identities.append(json.loads(expected)["outcome_sha256"])
                argv[0] = binary
                for rep in range(9 if i == index else 1):
                    order = (1, 6) if rep % 2 else (6, 1)
                    pair = {str(k): measure(tmp / "measure", argv, k, expected) for k in order}
                    if rep:
                        samples.append(pair)
            rows[str(n)] = dict(case=index, samples=samples, outcomes_sha256=canonical_hash(identities))
            print(task, n, flush=True)
    return result


def audit(report):
    baseline = read(DATA / "phases-linux.json")
    if (report["reference"] != pilot.REFERENCE or report["tree"] != pilot.TREE
            or report["binary"] == report["original"]
            or report["calls"] != 6 or set(report["results"]) != set(pilot.TASKS)):
        raise ValueError("unexpected comparison")
    for task, rows in report["results"].items():
        if set(rows) != {"1", "16", "128"}:
            raise ValueError("missing scale")
        for n, row in rows.items():
            old = baseline["results"][task][n]
            pairs = row["samples"]
            if len(pairs) != 8 or any(row[k] != old[k] for k in ("case", "outcomes_sha256")):
                raise ValueError("case mismatch")
            for pair in pairs:
                if set(pair) != {"1", "6"}:
                    raise ValueError("missing timing")
                for stats in pair.values():
                    pilot.summarize([stats])
            gains = [100 * (1 - p["6"]["wall_ns"] / (6 * p["1"]["wall_ns"])) for p in pairs]
            print(task, n, *(round(f(gains), 1) for f in (min, median, max)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            report = collect(directory, build(directory, repeat=True))
        audit(report)
        args.output.write_bytes(canonical_bytes(report) + b"\n")
    else:
        audit(read(DATA / "reuse-linux.json"))
