"""Compare already loaded native kernels with identical guarded inputs."""
import argparse
import platform
from pathlib import Path
from statistics import median
import subprocess
import tempfile

from ailig.canonical import canonical_bytes
from tools.bench import pilot
from tools.bench.corpus import MAX, expected, vectors
from tools.m9.evidence import read
from tools.profile1a.verify import DATA
from tools.profile1a.arrays import prepare
from tools.profile1a.native import AS, HERE, compile_kernel


def collect(tmp):
    prepare(tmp)
    result = dict(reference=pilot.REFERENCE, host=platform.platform(), assembler=pilot.digest(AS),
                  cc=pilot.output("cc", "--version").splitlines()[0], words_per_sample=32768,
                  driver=pilot.digest(HERE / "pairs.c"), tasks={})
    for task, cases in vectors().items():
        src = (pilot.HERE / (task + ".ailig")).read_text()
        src = src.replace("ailig 0.3", "ailig 0.4", 1).replace("profile pure", "profile freestanding", 1)
        scalar = compile_kernel(tmp, task, src, object_only=True)
        rows = result["tasks"][task] = {}
        for n in (1, 16, 128):
            symbol = f"ailig_array_v1_{n}"
            obj = compile_kernel(tmp, task + str(n), pilot.batch_source(task, src, n),
                                 symbol=symbol, object_only=True)
            exe = tmp / "compare"
            subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-Werror", f"-DN={n}",
                            f"-DRESET={int(task == 'rle')}", f"-DBATCH={symbol}",
                            HERE / "pairs.c", scalar, obj, "-o", exe], check=True)
            initial = state = 0 if task == "rle" else MAX - 17
            words, checksum = [], 0
            for i in range(n):
                data = bytes.fromhex(cases[i % len(cases)]["data_hex"])
                words.append(str(int.from_bytes(data, "little")))
                state = expected(task, data, 0 if task == "rle" else state)
                checksum = (checksum * 257 + state) & MAX
            raw = subprocess.check_output([exe, str(initial), str(checksum), *words], timeout=30)
            pairs = [list(map(int, line.split())) for line in raw.splitlines()]
            if len(pairs) != 12 or any(len(p) != 2 or min(p) <= 0 for p in pairs):
                raise ValueError("invalid timing series")
            rows[str(n)] = dict(binary=pilot.digest(exe), initial=initial, checksum=checksum,
                                scalar_bytes=scalar.stat().st_size, batch_bytes=obj.stat().st_size,
                                pairs_ns=pairs)
            print(task, n, round(median(100*(1-b/a) for a, b in pairs), 1),
                  scalar.stat().st_size, obj.stat().st_size)
    return result


def audit(current):
    baseline = None
    for i in (1, 2):
        report = read(DATA / f"pairs-{i}.json")
        if (report["reference"] != pilot.REFERENCE or report["driver"] != current["driver"]
                or report["words_per_sample"] != 32768 or set(report["tasks"]) != set(pilot.TASKS)):
            raise ValueError("invalid native pair report")
        for task, table in report["tasks"].items():
            if set(table) != {"1", "16", "128"}:
                raise ValueError("missing scale")
            for n, row in table.items():
                pairs = row.pop("pairs_ns")
                if len(pairs) != 12 or any(len(p) != 2 or any(type(x) is not int or x <= 0 for x in p)
                                            for p in pairs):
                    raise ValueError("invalid archived measurements")
                reference = current["tasks"][task][n]
                if any(row[k] != reference[k] for k in ("initial", "checksum")):
                    raise ValueError("different input or output")
        if baseline is not None and baseline != report:
            raise ValueError("different builds between archived rounds")
        baseline = report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        report = collect(Path(directory))
    audit(report)
    if args.output:
        args.output.write_bytes(canonical_bytes(report) + b"\n")
