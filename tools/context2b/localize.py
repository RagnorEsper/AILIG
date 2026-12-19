"""Replay operator localization across the five modules of bank v5."""
import json
import tempfile
from pathlib import Path

from tools.bank.revisions import sources
from tools.bank.oracle import vectors
from tools.bank.replay import StructuredPackageStore03, check, compile_both, require

DATA = Path(__file__).resolve().parents[2]/"docs/context2b/localization.json"
ROOT = "bank.transaction"
FAULTS = [
    (ROOT, "flag", "or", "and"),
    ("bank.index", "shifted", "shr", "shl"),
    ("bank.guard", "delta", "xor", "or"),
    ("bench.store", "sum", "add.wrapping", "sub.wrapping"),
    ("bank.quota", "excess", "lt", "le"),
    ("bank.guard", "changed", "and", "or"),
]
SPEC = """Locate one wrong binary operator in these AILIG modules. No tools.
Return exactly three space-separated fields: module name, let variable name,
correct operator (including u64. prefix and any suffix). No explanation.
Mode 1 reads a byte at key (256 if invalid). Otherwise write only when mode
and cancel are both zero, key < 8 and the masked low byte matches expected.
Apply eight little-endian commands. Low three bits select a cell. Upper five
bits set it, except 31 increments modulo 256. Roll back if the resulting
sum of all eight bytes exceeds quota. Byte zero is least significant."""


def damaged(index):
    root, packages = sources(5)
    modules = {ROOT: root, **packages}
    module, variable, correct, wrong = FAULTS[index]
    lines = modules[module].splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.strip().startswith(f"let {variable}:")
            and f" = u64.{correct} " in line]
    require(len(hits) == 1, "mutation drift")
    i = hits[0]
    lines[i] = lines[i].replace(f" = u64.{correct} ", f" = u64.{wrong} ")
    modules[module] = "".join(lines)
    return modules


def prompt(index):
    return SPEC + "\n" + "\n".join(damaged(index).values())


def target(index):
    module, name, op, _ = FAULTS[index]
    return f"{module} {name} u64.{op}"


def validate(tmp, modules, cases):
    store = StructuredPackageStore03(tmp/"store")
    deps = {}
    for name, src in modules.items():
        if name != ROOT:
            deps[name] = compile_both(tmp, src)
            store.publish(deps[name])
    return check(tmp, modules[ROOT], deps, cases)


def replay(records):
    require(len(records) == len(FAULTS), "missing trials")
    cases = vectors("ailig-2c-localization-01")[4]
    solved = attempts = total = reasoning = 0
    for i, rows in enumerate(records):
        modules = damaged(i)
        with tempfile.TemporaryDirectory() as directory:
            try:
                validate(Path(directory), modules, cases)
            except ValueError as exc:
                failed = exc.args[0]
                if not (isinstance(failed, list) and failed and
                        all(name.startswith("case") for name in failed)):
                    raise
            else:
                raise ValueError("mutation not detected")
        require(1 <= len(rows) <= 2, "attempt limit")
        for j, row in enumerate(rows):
            usage = row["usage"]
            attempts += 1
            total += usage["input_tokens"] + usage["output_tokens"]
            reasoning += usage["reasoning_output_tokens"]
            if row["answer"] != target(i):
                require(len(rows) == 2, "missing retry")
                continue
            require(j == len(rows)-1, "unexpected retry")
            module, name, op = row["answer"].split()
            old = f"u64.{FAULTS[i][3]}"
            lines = modules[module].splitlines(keepends=True)
            modules[module] = "".join(
                line.replace(f" = {old} ", f" = {op} ")
                if line.strip().startswith(f"let {name}:") else line for line in lines)
            root, packages = sources(5)
            require(modules == {ROOT: root, **packages}, "repair drift")
            with tempfile.TemporaryDirectory() as directory:
                validate(Path(directory), modules, cases)
            solved += 1
        print(i, len(failed), "failed before repair", flush=True)
    return dict(solved=solved, attempts=attempts, cases=len(cases),
                total=total, reasoning=reasoning)


if __name__ == "__main__":
    result = replay(json.loads(DATA.read_text()))
    require(result == dict(solved=6, attempts=6, cases=53, total=97395, reasoning=0),
            "recorded localization results changed")
    print(result)
