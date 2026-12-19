"""Paired evaluation of the frozen bank selector on new constant mutations."""
import json
from hashlib import sha256
from pathlib import Path
import tempfile
from time import perf_counter_ns, process_time_ns

from tools.context2b import recovery
from tools.context2b.localize import require, validate
from tools.context2b.pairs import select
from tools.context2b.partial import HEADER as ORIGINAL

OUT = recovery.DATA.with_name("coverage.json")
ARMS = ("full", "combined")
HEADER = ORIGINAL.replace("one wrong binary operator and one wrong decimal constant",
                          "two wrong decimal constants in distinct modules").replace(
    "Use the complete u64 operator\nincluding any suffix, and an unsigned decimal",
    "Use an unsigned decimal")
SCENARIOS = [
    (("bank.index", "width", 8, 7), ("bench.store", "tag", 31, 30)),
    (("bank.guard", "yes", 1, 0), ("bank.index", "invalid", 256, 257)),
    (("bench.store", "one", 1, 2), ("bank.quota", "byte", 8, 9)),
    (("bank.guard", "zero", 0, 1), ("bank.index", "count", 8, 6)),
    (("bank.guard", "full", 255, 254), ("bank.quota", "pair", 16, 17)),
    (("bank.index", "mask", 255, 191), ("bank.quota", "lanes", 71777214294589695, 71777214294589567)),
]


def edit(modules, name, var, old, new):
    lines = modules[name].splitlines(keepends=True)
    hits = [n for n, line in enumerate(lines) if line.strip().startswith(f"let {var}:")
            and line.endswith(f" = {old}\n")]
    require(len(hits) == 1, "ambiguous constant")
    n = hits[0]
    lines[n] = lines[n].rsplit(" ", 1)[0] + f" {new}\n"
    modules[name] = "".join(lines)


def damaged(i):
    modules = recovery.baseline()
    for change in SCENARIOS[i]:
        edit(modules, *change)
    return modules


def prompt(i, arm, previous=None):
    modules = damaged(i)
    if arm == "combined" and previous is None:
        modules = recovery.combined(modules)
    text = HEADER + "\n" + "\n".join(modules.values())
    if previous is not None:
        text += "\nFull context now provided. Retry after incomplete repair:\n" + previous
    return text


def correct(i, answer):
    wanted = [f"{name} {var} {old}" for name, var, old, _ in SCENARIOS[i]]
    return sorted(answer.strip().splitlines()) == sorted(wanted)


def benchmark(rounds=5):
    """Exclude source generation, model calls, and validation from local timing."""
    samples = []
    for i in range(len(SCENARIOS)):
        modules = damaged(i)
        initial = select(modules)
        view = recovery.combined(modules)
        row = dict(index=i, initial=list(initial), selected=list(view), wall_us=[], cpu_us=[])
        for _ in range(rounds):
            wall, cpu = perf_counter_ns(), process_time_ns()
            actual = recovery.combined(modules)
            row["cpu_us"].append((process_time_ns()-cpu)//1000)
            row["wall_us"].append((perf_counter_ns()-wall)//1000)
            require(view == actual, "selection drift")
        samples.append(row)
    return samples


def cases():
    tests = recovery.vectors("bank-coverage-holdout-01")[4]
    for k in range(8):
        for byte in (1, 64, 128, 255):
            state = byte << (8*k)
            for args in ([0,0,0,k,0,1,0,state], [0,0,0,0,0,0,0,state],
                         [0x0808080808080808,0,byte,0,255,0,2040,0]):
                tests.append([args, recovery.model(5, args)])
    # Preserve cell zero while writing one to cell one. Exercise bit 7 of the quota mask.
    args = [0x0909090909090909,0,0,1,0,0,1,128]
    tests.append([args, recovery.model(5, args)])
    return tests


def failures(modules, tests):
    with tempfile.TemporaryDirectory() as tmp:
        try:
            validate(Path(tmp), modules, tests)
        except ValueError as exc:
            failed = exc.args[0]
            if isinstance(failed, list) and failed and all(k.startswith("case") for k in failed):
                return len(failed)
            raise
    raise ValueError("undetected mutation")


def replay(records):
    tests = cases()
    isolated = recovery.baseline()
    edit(isolated, *SCENARIOS[-1][1])
    require(failures(isolated, tests[-1:]) == 1, "quota regression undetected")
    require(len(records) == 2*len(SCENARIOS), "incomplete experiment")
    stats = {arm: dict(first=0, solved=0, attempts=0, tokens=0, more=0,
                       reasoning=0, cached=0) for arm in ARMS}
    for i, pair in enumerate(SCENARIOS):
        modules = damaged(i)
        require(len(select(modules))-1 == 2-i//2, "initial coverage drift")
        print(i, failures(modules, tests), "failures", flush=True)
        for j in range(2):
            arm = ARMS[(i+j)%2]
            result = stats[arm]
            rows = records[2*i+j]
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
                fixed = modules.copy()
                for name, var, good, bad in pair:
                    edit(fixed, name, var, bad, good)
                require(fixed == recovery.baseline(), "repair drift")
                result["first"] += int(attempt == 0)
                result["solved"] += 1
    with tempfile.TemporaryDirectory() as tmp:
        validate(Path(tmp), recovery.baseline(), tests)
    return stats


if __name__ == "__main__":
    print(replay(json.loads(OUT.read_text())))
