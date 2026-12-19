"""Compare early exit, combined diagnostics and full context on mixed faults."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from tools.context2b import localize, recovery
from tools.context2b.recovery import combined
from tools.context2b.localize import ROOT, SPEC, require, validate

OUT = localize.DATA.with_name("partial.json")
SCENARIOS = [(1, 1), (2, 2), (3, 3), (4, 0)]
ARMS = ("full", "early", "combined")
HEADER = """Locate one wrong binary operator and one wrong decimal constant.
No tools. Return two lines, each with module name, let variable name and
correct replacement separated by spaces. Use the complete u64 operator
including any suffix, and an unsigned decimal for the constant.
Some imported implementations may be omitted. If information is missing,
return only MORE. No explanation.
""" + SPEC[SPEC.index("Mode 1"):]


def damaged(i):
    op, literal = SCENARIOS[i]
    modules = localize.damaged(op)
    name = recovery.FAULTS[literal][0]
    require(name != localize.FAULTS[op][0], "overlapping modules")
    modules[name] = recovery.damaged(literal)[name]
    return modules


def prompt(i, arm, previous=None):
    modules = damaged(i)
    if previous is None:
        if arm == "early":
            modules = recovery.recover(modules)[1]
        elif arm == "combined":
            modules = combined(modules)
    text = HEADER + "\n" + "\n".join(modules.values())
    if previous is not None:
        text += "\nFull context now provided. Retry after incomplete repair:\n" + previous
    return text


def correct(i, answer):
    op, literal = SCENARIOS[i]
    name, var, value, _ = recovery.FAULTS[literal]
    return sorted(answer.strip().splitlines()) == sorted(
        [localize.target(op), f"{name} {var} {value}"])


def restore(i, answer):
    require(correct(i, answer), "unexpected edit")
    modules = damaged(i)
    for line in answer.splitlines():
        module, variable, replacement = line.split()
        lines = modules[module].splitlines(keepends=True)
        hits = [n for n, row in enumerate(lines)
                if row.strip().startswith(f"let {variable}:")]
        require(len(hits) == 1, "ambiguous edit")
        n = hits[0]
        lhs, rhs = lines[n].split(" = ")
        _, sep, tail = rhs.rstrip("\n").partition(" ")
        lines[n] = lhs + " = " + replacement + sep + tail + "\n"
        modules[module] = "".join(lines)
    require(modules == recovery.baseline(), "repair drift")
    return modules


def replay(records):
    cases = recovery.suite()
    require(len(records) == len(SCENARIOS)*len(ARMS), "missing records")
    stats = {arm: dict(first=0, solved=0, attempts=0, tokens=0, more=0,
                       reasoning=0, cached=0) for arm in ARMS}
    for i, (op, literal) in enumerate(SCENARIOS):
        modules = damaged(i)
        initial = {ROOT, localize.FAULTS[op][0]}
        require(set(recovery.recover(modules)[1]) == initial, "initial coverage drift")
        require(set(combined(modules)) == initial | {recovery.FAULTS[literal][0]},
                "combined coverage drift")
        with tempfile.TemporaryDirectory() as tmp:
            try:
                validate(Path(tmp), modules, cases)
            except ValueError as exc:
                failures = exc.args[0]
                if not (isinstance(failures, list) and failures and
                        all(k.startswith("case") for k in failures)):
                    raise
                print(i, len(failures), "failures", flush=True)
            else:
                raise ValueError("faults not detected")
        for j in range(len(ARMS)):
            arm = ARMS[(i+j) % len(ARMS)]
            result = stats[arm]
            rows = records[i*len(ARMS)+j]
            require(1 <= len(rows) <= 2, "invalid attempt count")
            for attempt, row in enumerate(rows):
                previous = rows[0]["answer"] if attempt else None
                digest = sha256(prompt(i, arm, previous).encode()).hexdigest()
                require(row["prompt_sha256"] == digest and row["arm"] == arm
                        and row["index"] == i, "request drift")
                usage = row["usage"]
                result["attempts"] += 1
                result["tokens"] += usage["input_tokens"] + usage["output_tokens"]
                result["cached"] += usage["cached_input_tokens"]
                result["reasoning"] += usage["reasoning_output_tokens"]
                result["more"] += int(row["answer"] == "MORE")
                if not correct(i, row["answer"]):
                    require(len(rows) == 2, "missing retry")
                    continue
                require(attempt == len(rows)-1, "redundant retry")
                restore(i, row["answer"])
                result["first"] += int(attempt == 0)
                result["solved"] += 1
    with tempfile.TemporaryDirectory() as tmp:
        validate(Path(tmp), recovery.baseline(), cases)
    return stats


if __name__ == "__main__":
    print(replay(json.loads(OUT.read_text())))
