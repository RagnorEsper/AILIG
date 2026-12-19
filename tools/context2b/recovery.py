"""Escalate inconclusive bank diagnostics before invoking a model."""
from hashlib import sha256
import json
import tempfile
from pathlib import Path

from tools.bank.oracle import model
from tools.bank.revisions import sources
from tools.context2b.localize import DATA, ROOT, SPEC, require, validate, vectors
from tools.context2b.pairs import select

OUT = DATA.with_name("recovery.json")
FAULTS = [
    ("bank.index", "count", 8, 7),
    ("bank.quota", "half", 32, 31),
    ("bench.store", "eight", 8, 7),
    ("bank.guard", "full", 255, 127),
    ("bank.index", "mask", 255, 127),
    ("bank.quota", "pair", 16, 15),
]
HEADER = """Locate one wrong decimal constant in these AILIG modules. No tools.
Return exactly three space-separated fields: module name, let variable name,
correct unsigned decimal value. No explanation. Imports may be omitted.
""" + SPEC[SPEC.index("Mode 1"):]


def boundaries():
    word = 0xff80402010080402
    tests = {
        "bank.index": [([k, word], (word >> (8*k)) & 255) for k in range(8)],
        "bank.guard": [([0, 1 << k, 255], 0) for k in range(8)],
        "bank.quota": [],
        "bench.store": [],
    }
    for k in range(8):
        value = 1 << (8*k)
        tests["bank.quota"].extend([([value, q, 0], value if q else 0) for q in (0, 1)])
        batch = int.from_bytes(bytes([8+k])*8, "little")
        tests["bench.store"].append(([batch, 0], model(5, [batch,0,0,0,0,0,2040,0])))
    return tests


def recover(modules):
    view = select(modules)
    if set(view) != {ROOT}:
        return "initial", view
    expanded = select(modules, boundaries())
    if set(expanded) != {ROOT}:
        return "boundary", expanded
    return "full", modules


def combined(modules, *, min_dependencies=1):
    """Check omitted dependencies for additional faults before inference."""
    require(type(min_dependencies) is int and min_dependencies >= 1, "invalid minimum")
    initial = select(modules)
    remaining = {k: v for k, v in modules.items() if k == ROOT or k not in initial}
    extra = select(remaining, boundaries())
    if len((initial.keys() | extra.keys()) - {ROOT}) < min_dependencies:
        return modules
    return {k: v for k, v in modules.items() if k in initial or k in extra}


def baseline():
    root, deps = sources(5)
    return {ROOT: root, **deps}


def damaged(i):
    name, var, good, bad = FAULTS[i]
    modules = baseline()
    src = modules[name]
    key = f"let {var}:"
    hits = [line for line in src.splitlines() if line.strip().startswith(key)
            and line.endswith(f" = {good}")]
    require(len(hits) == 1, "ambiguous constant")
    modules[name] = src.replace(hits[0]+"\n", hits[0].rsplit(" ", 1)[0]+f" {bad}\n")
    return modules


def prompt(i, arm, previous=None):
    modules = damaged(i)
    if arm == "selected" and previous is None:
        modules = recover(modules)[1]
    text = HEADER + "\n" + "\n".join(modules.values())
    if previous is not None:
        text += "\nPrevious answer failed exact validation. Try again: " + previous
    return text


def correct(i, answer):
    name, var, good, _ = FAULTS[i]
    return answer == f"{name} {var} {good}"


def suite():
    cases = vectors("recovery-2c")[4]
    for k in range(8):
        batch = int.from_bytes(bytes([8+k])*8, "little")
        for args in ([batch,0,0,0,255,0,1,0], [batch,0,128,0,255,0,1,0],
                     [0,0,0,k,0,1,0,255 << (8*k)]):
            cases.append([args, model(5, args)])
    return cases


def verify_fault(i, cases):
    modules = damaged(i)
    name = FAULTS[i][0]
    stage, view = recover(modules)
    require(stage == "boundary" and set(view) == {ROOT, name}, "selection drift")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            validate(Path(tmp), modules, cases)
        except ValueError as exc:
            failed = exc.args[0]
            if not (isinstance(failed, list) and failed and
                    all(key.startswith("case") for key in failed)):
                raise
            return len(failed)
    raise ValueError("missing failure")


def restore(i, answer):
    require(correct(i, answer), "unexpected edit")
    name, var, value = answer.split()
    modules = damaged(i)
    lines = modules[name].splitlines(keepends=True)
    for j, line in enumerate(lines):
        if line.strip().startswith(f"let {var}:") and line.endswith(f" = {FAULTS[i][3]}\n"):
            lines[j] = line.rsplit(" ", 1)[0] + " " + value + "\n"
    modules[name] = "".join(lines)
    require(modules == baseline(), "repair mismatch")
    return modules


def replay(records):
    cases = suite()
    require(len(records) == 2*len(FAULTS), "incomplete experiment")
    totals = {arm: dict(first=0, solved=0, attempts=0, tokens=0, reasoning=0, cached=0)
              for arm in ("full", "selected")}
    for i in range(len(FAULTS)):
        print(i, verify_fault(i, cases), "failures", flush=True)
        for j in range(2):
            arm = ("full", "selected")[(i+j)%2]
            stats = totals[arm]
            rows = records[2*i+j]
            require(1 <= len(rows) <= 2, "attempt limit")
            for attempt, row in enumerate(rows):
                previous = rows[0]["answer"] if attempt else None
                digest = sha256(prompt(i, arm, previous).encode()).hexdigest()
                require(row["prompt_sha256"] == digest and row["arm"] == arm
                        and row["index"] == i, "prompt or arm drift")
                u = row["usage"]
                stats["attempts"] += 1
                stats["tokens"] += u["input_tokens"] + u["output_tokens"]
                stats["reasoning"] += u["reasoning_output_tokens"]
                stats["cached"] += u["cached_input_tokens"]
                if not correct(i, row["answer"]):
                    require(len(rows) == 2, "missing retry")
                    continue
                require(attempt == len(rows)-1, "extra retry")
                restore(i, row["answer"])
                stats["solved"] += 1
                stats["first"] += int(attempt == 0)
    # All accepted repairs must reproduce exactly the same five files.
    with tempfile.TemporaryDirectory() as tmp:
        validate(Path(tmp), baseline(), cases)
    return totals


if __name__ == "__main__":
    print(replay(json.loads(OUT.read_text())))
