"""Audit paired samples without treating variable timings as CI thresholds."""
import re
from statistics import median

from tools.bench import pilot
from tools.bench.verify import RESULTS
from tools.m9.evidence import read
from tools.profile1a.run import PHASES

DATA = pilot.ROOT / "docs/benchmarks"


def verify(report, variant, repeats):
    if (report["functional_sha256"] != RESULTS or report["reference"] != pilot.REFERENCE
            or report["tree"] != pilot.TREE or report["variant"] != variant
            or report["repeats"] != repeats or set(report["results"]) != set(pilot.TASKS)
            or report["original"] == report["variant_sha256"]):
        raise ValueError("experiment identity mismatch")
    outcomes = {}
    for task, table in report["results"].items():
        if set(table) != {"1", "16", "128"}:
            raise ValueError("missing scale")
        for n, entry in table.items():
            index = pilot.SAMPLE_INDEX[task] if n == "1" else 0
            if (len(entry["samples"]) != repeats or entry["case"] != index
                    or not re.fullmatch("[0-9a-f]{64}", entry["outcomes_sha256"])):
                raise ValueError("incomplete samples")
            outcomes[task, n] = entry["outcomes_sha256"], entry["bytes"]
            for pair in entry["samples"]:
                if set(pair) != {"original", variant}:
                    raise ValueError("unpaired measurement")
                for key, sample in pair.items():
                    stats = sample.copy()
                    if key == "probe":
                        phases = stats.pop("phases_ns")
                        if (set(phases) != PHASES - {"execute_inclusive"} | {"execute", "outside"}
                                or any(type(v) is not int or v < 0 for v in phases.values())
                                or sum(phases.values()) != stats["wall_ns"]):
                            raise ValueError("phase accounting mismatch")
                    pilot.summarize([stats])
    return outcomes


def check():
    base = read(DATA / "phases-linux.json")
    outputs = verify(base, "probe", 7)
    rounds = [read(DATA / f"clone-{i}.json") for i in (1, 2)]
    for report in rounds:
        if (verify(report, "candidate", 8) != outputs or report["original"] != base["original"]
                or report["variant_sha256"] != rounds[0]["variant_sha256"]
                or report["environment"] != base["environment"]):
            raise ValueError("incompatible rounds")
        for task, table in report["results"].items():
            for n, entry in table.items():
                pairs = entry["samples"]
                def change(metric):
                    return round(100 * median(1 - p["candidate"][metric] / p["original"][metric]
                                              for p in pairs if p["original"][metric] and p["candidate"][metric]), 1)
                print(task, n, change("wall_ns"), change("peak_rss_kib"))


if __name__ == "__main__":
    check()
