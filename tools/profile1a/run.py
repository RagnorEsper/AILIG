"""Paired Linux process measurements for the frozen AILIG pilot."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_bytes, canonical_hash
from tools.bench import pilot
from tools.bench.verify import RESULTS, verify
from tools.profile1a.probe import build

PHASES = {"read", "decode", "artifact_validation", "input_hash_and_setup", "outcome_validation",
          "executor_validation", "prepare", "execute_inclusive", "trace", "receipt", "outcome",
          "serialize", "write"}


def split(phases, wall):
    if set(phases) != PHASES or any(type(n) is not int or n < 0 for n in phases.values()):
        raise ValueError("invalid clock readings")
    row = dict(phases)
    row["execute"] = row.pop("execute_inclusive") - row["trace"]
    row["outside"] = wall - sum(row.values())
    if min(row.values()) < 0:
        raise ValueError("overlapping intervals")
    return row


def measure(helper, command, instrumented):
    proc = subprocess.run([helper, *command], capture_output=True, check=True,
                          env={"PATH": "", "LC_ALL": "C"}, timeout=60)
    lines = proc.stderr.splitlines()
    if len(lines) != 1 + int(instrumented):
        raise ValueError("unexpected measurement stream")
    stats = json.loads(lines[-1])
    if instrumented:
        stats["phases_ns"] = split(json.loads(lines[0]), stats["wall_ns"])
    if not stats["peak_rss_kib"]:
        stats["peak_rss_kib"] = None
    return proc.stdout, stats


def collect(tmp, probe, repeats, candidate=False):
    controls = pilot.run(0)
    verify(controls)
    binary = pilot.prepare(tmp)
    variant = "candidate" if candidate else "probe"
    report = dict(variant=variant, reference=pilot.REFERENCE, tree=pilot.TREE, functional_sha256=RESULTS,
                  environment=controls["environment"], original=pilot.digest(binary["ailig"]),
                  variant_sha256=pilot.digest(probe), repeats=repeats, results={})
    for task in ("store", "expr", "rle", "vm"):
        table = report["results"][task] = {}
        for n in (1, *pilot.BATCH_SIZES):
            app = pilot.artifact(task, tmp, n)
            data = controls["results"][task][str(n)]
            if app.artifact_sha256 != data["artifact_sha256"]:
                raise ValueError("artifact drift")
            cases = data["cases"]
            index = pilot.SAMPLE_INDEX[task] if n == 1 else 0
            samples = []
            identities = []
            for i, case in enumerate(cases):
                argv = pilot.commands(task, case, binary, app)["ailig"]
                expected = None
                for rep in range(1 + (repeats if i == index else 0)):
                    pair = {}
                    for flag in ((False, True) if rep % 2 else (True, False)):
                        cmd = [probe, *argv[1:]] if flag else argv
                        raw, stats = measure(tmp / "measure", cmd, flag and not candidate)
                        pilot.check_output("ailig", raw, case["expected"], app)
                        if expected is not None and raw != expected:
                            raise ValueError("instrumentation changed the CLI output")
                        expected = raw
                        pair[variant if flag else "original"] = stats
                    if rep:
                        samples.append(pair)
                identities.append(json.loads(expected)["outcome_sha256"])
            table[str(n)] = dict(case=index, bytes=app.path.stat().st_size, samples=samples,
                                 outcomes_sha256=canonical_hash(identities))
            print(task, n, len(samples), flush=True)
    return report


def run(output, repeats=7, candidate=False):
    if repeats < 1:
        raise ValueError("missing samples")
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        report = collect(directory, build(directory, candidate), repeats, candidate)
    output.write_bytes(canonical_bytes(report) + b"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeats", type=int, default=7)
    parser.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    run(args.output, args.repeats, args.candidate)
