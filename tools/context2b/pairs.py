"""Select failing dependencies by public contract probes, then replay paired repairs."""
import json
import tempfile
from hashlib import sha256
from pathlib import Path

from tools.bench.maintenance import patch, execute_structured_linked_module_outcome_0_3, LIMITS
from tools.context2b.localize import DATA, FAULTS, ROOT, SPEC, damaged, require, target, validate, vectors

OUT = DATA.with_name("pairs.json")
PAIRS = [(0, 1), (2, 3), (1, 4), (0, 5), (3, 4), (1, 2)]
PROBES = {
    "bank.index": [([1, 0x2300], 35), ([8, 0], 256)],
    "bank.guard": [([3, 3, 255], 1), ([1, 0, 0], 1), ([256, 0, 0], 0)],
    "bench.store": [([0xf8f8f8f8f8f8f8f8, 0], 8)],
    "bank.quota": [([1, 1, 0], 1), ([2, 1, 0], 0)],
}
HEADER = """Locate two wrong binary operators in these AILIG modules. No tools.
Return exactly two lines, each with three space-separated fields: module name,
let variable name, correct operator (including u64. prefix and any suffix).
No explanation. Some imported implementations may be omitted.
""" + SPEC[SPEC.index("Mode 1"):]


def combined(pair):
    first, second = pair
    modules = damaged(first)
    name = FAULTS[second][0]
    require(name != FAULTS[first][0], "overlapping modules")
    modules[name] = damaged(second)[name]
    return modules


def select(modules, probes=PROBES, *, root=ROOT):
    selected = {root: modules[root]}
    for name, src in modules.items():
        if name == root:
            continue
        if name not in probes:
            selected[name] = src
            continue
        linked = patch._replay(patch.build_snapshot(src, name+".ailig"))
        typ = next(t["type_sha256"] for t in linked["interface"]["types"]
                   if t["type"].get("name") == "u64")
        for inputs, expected in probes[name]:
            args = [dict(type_sha256=typ, value=x) for x in inputs]
            result = execute_structured_linked_module_outcome_0_3(linked, "main", args, LIMITS)
            if result["status"] != "succeeded" or result["receipt"]["result"]["value"] != expected:
                selected[name] = src
                break
    return selected


def prompt(pair, arm, previous=None):
    modules = combined(pair)
    if arm == "selected" and previous is None:
        modules = select(modules)
    text = HEADER + "\n" + "\n".join(modules.values())
    if previous is not None:
        text += "\nFailed exact validation. Try again. Previous answer:\n" + previous
    return text


def correct(pair, answer):
    return sorted(answer.strip().splitlines()) == sorted(map(target, pair))


def repair(modules, answer):
    updated = modules.copy()
    for line in answer.splitlines():
        module, name, op = line.split()
        lines = updated[module].splitlines(keepends=True)
        hits = [i for i, row in enumerate(lines) if row.strip().startswith(f"let {name}:")]
        require(len(hits) == 1, "ambiguous repair")
        i = hits[0]
        lhs, rhs = lines[i].split(" = ")
        lines[i] = lhs + " = " + op + " " + rhs.split(" ", 1)[1]
        updated[module] = "".join(lines)
    return updated


def replay(records):
    from tools.bank.revisions import sources
    root, packages = sources(5)
    baseline = {ROOT: root, **packages}
    require(list(select(baseline)) == [ROOT], "healthy probe failed")
    require(len(records) == len(PAIRS)*2, "incomplete experiment")
    cases = vectors("paired-2c-v1")[4]
    totals = {arm: dict(first=0, solved=0, attempts=0, tokens=0, reasoning=0, cached=0)
              for arm in ("full", "selected")}
    for i, pair in enumerate(PAIRS):
        modules = combined(pair)
        view = select(modules)
        require(set(view) == {ROOT, *(FAULTS[k][0] for k in pair)}, "localization drift")
        with tempfile.TemporaryDirectory() as tmp:
            try:
                validate(Path(tmp), modules, cases)
            except ValueError as exc:
                failures = exc.args[0]
                if not (isinstance(failures, list) and failures and
                        all(name.startswith("case") for name in failures)):
                    raise
            else:
                raise ValueError("undetected pair")
        print(pair, list(view), len(failures), flush=True)
        restored = False
        for j in range(2):
            arm = ("full", "selected")[(i+j)%2]
            stats = totals[arm]
            rows = records[2*i+j]
            require(1 <= len(rows) <= 2, "attempt limit")
            for attempt, row in enumerate(rows):
                previous = rows[0]["answer"] if attempt else None
                digest = sha256(prompt(pair, arm, previous).encode()).hexdigest()
                require(row["prompt_sha256"] == digest and row["arm"] == arm
                        and row["pair"] == list(pair), "prompt or arm drift")
                u = row["usage"]
                stats["attempts"] += 1
                stats["tokens"] += u["input_tokens"] + u["output_tokens"]
                stats["reasoning"] += u["reasoning_output_tokens"]
                stats["cached"] += u["cached_input_tokens"]
                if not correct(pair, row["answer"]):
                    require(len(rows) == 2, "missing retry")
                    continue
                require(attempt == len(rows)-1, "extra retry")
                fixed = repair(modules, row["answer"])
                require(fixed == baseline, "incorrect reconstruction")
                if not restored:
                    with tempfile.TemporaryDirectory() as tmp:
                        validate(Path(tmp), fixed, cases)
                    restored = True
                stats["solved"] += 1
                stats["first"] += int(attempt == 0)
    return totals


if __name__ == "__main__":
    results = replay(json.loads(OUT.read_text()))
    for stats in results.values():
        require(stats["first"] == stats["solved"] == stats["attempts"] == 6, "result drift")
    print(results)
