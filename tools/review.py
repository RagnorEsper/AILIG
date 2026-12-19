"""Offline cross-check of historical milestone records against the current tree."""
import ast
import json
from pathlib import Path
import re

from ailig.memory_json_0_4 import equal
from tools.m9.acceptance import evaluate
from tools.m9.evidence import read

ROOT = Path(__file__).resolve().parents[1]
# These are historical minimums, not the number of workflows required on a new PR.
CRITERIA = (5, 7, 7, 3, 4, 4, 3)
RUNS = (6, 6, 7, 1, 9, 10, 10, 9, 9)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def local_file(name):
    path = (ROOT / name).resolve()
    require(path.is_relative_to(ROOT) and path.is_file(), f"missing local evidence {name}")
    return path


def check_witnesses(witnesses):
    count = 0
    for name, tests in witnesses.items():
        path = local_file(name)
        if path.suffix == ".py":
            tree = ast.parse(path.read_bytes())
            found = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        else:
            require(path.suffix == ".rs", f"unexpected witness {name}")
            found = set(re.findall(r"(?m)^#\[test\]\s+fn (\w+)\(", path.read_text(encoding="utf8")))
        require(tests and set(tests) <= found and len(tests) == len(set(tests)),
                f"missing or repeated M7 test in {name}")
        count += len(tests)
    require(count >= 19, "incomplete M7 witnesses")
    return count


def check_record(index, record):
    label = f"M{index}"
    require(record["milestone"] == label, f"{label} identity")
    if index == 9:
        require(equal(evaluate(), record), "M9 differs from archived evidence")
        return {"milestone": label, "revision": record["implementation_sha"]}
    key = "evaluated_revision" if index == 0 else "implementation_commit" if index < 7 else "implementation_sha"
    revision = record[key]
    require(re.fullmatch("[0-9a-f]{40}", revision), f"{label} revision")
    result = {"milestone": label, "revision": revision}
    repo = "RagnorEsper/CDBOS-Parallel" if index <= 3 else "RagnorEsper/AILIG"
    if index < 7:
        require(record["repository"] == repo and record["status"] == "complete", f"{label} origin or status")
        criteria = record["criteria"]
        ids = {c["id"] for c in criteria}
        require(len(ids) == len(criteria) >= CRITERIA[index] and all(ids), f"{label} criteria")
        for criterion in criteria:
            allowed = ("passed", "accepted") if index == 0 else ("met",)
            require(criterion["status"] in allowed, f"{label} unmet criterion")
            evidence = criterion.get("evidence", criterion.get("tests", []))
            if index:
                require(evidence, f"{label} missing evidence")
            for item in [evidence] if isinstance(evidence, str) else evidence:
                if not item.startswith(f"https://github.com/{repo}/"):
                    local_file(item)
        result["criteria"] = len(ids)
    else:
        require(record["promotion_state"] == "blocked", f"{label} unexpected promotion")
    for key in ("contract", "target_descriptor"):
        if key in record:
            local_file(record[key])
    group = "workflow_runs" if index == 0 else "workflow_evidence" if index <= 4 else "workflows"
    runs = record[group]
    require(len({run["name"] for run in runs}) == len({run["url"] for run in runs})
            == len(runs) >= RUNS[index], f"{label} missing or duplicate workflows")
    for run in runs:
        match = re.fullmatch(rf"https://github.com/{repo}/actions/runs/([0-9]+)", run["url"])
        require(match and ("id" not in run or str(run["id"]) == match[1])
                and run["conclusion"] == "success", f"{label} workflow identity or result")
        if index < 5:
            require(run["head_sha" if index == 0 else "head_revision"] == revision,
                    f"{label} workflow revision")
    result["recorded_runs"] = len(runs)
    if index == 7:
        result["witnesses"] = check_witnesses(record["witnesses"])
    if index == 8:
        installed = record["installed"]
        require(installed["revision"] == revision and installed["diagnostics"] == "passed"
                and installed["rollback"] == "passed" and installed["negative_checks"] >= 5,
                "M8 installed evidence")
    return result


def review():
    return [check_record(i, read(ROOT / f"docs/AILIG_M{i}_ACCEPTANCE.json")) for i in range(10)]


if __name__ == "__main__":
    print(json.dumps(review(), indent=2))
