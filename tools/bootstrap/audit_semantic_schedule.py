"""Compare native validation before/after migration of semantic scheduling.

Use two trusted Linux readers. No timings or performance assertions.
"""
import argparse
from pathlib import Path
import random
import subprocess

from tools.bootstrap.compare_readers import compare, ROOT


def check(reference, candidate):
    readers = tuple(Path(p).resolve(strict=True) for p in (reference, candidate))
    if readers[0].samefile(readers[1]):
        raise ValueError("supply two distinct reader files")
    rng = random.Random(12349)
    sources = sorted((ROOT / "bootstrap/storage").glob("*.ailig"))
    sources += sorted((ROOT / "tools/bootstrap/fixtures").glob("*.ailig"))
    fixtures = []
    for path in sources:
        run = subprocess.run([readers[0], "--validate", path], capture_output=True, timeout=15)
        if run.returncode == 0:
            fixtures.append(path)
        elif run.returncode not in (1, 2):
            raise ValueError(f"reference failed on {path}: {run.returncode}")
    if not fixtures:
        raise ValueError("no valid reference fixtures")
    count = 0
    for path in fixtures:
        data = path.read_bytes()
        raw = compare(readers, "--cir", data, path)
        count += 1
        for mode, value in (("--validate", data), ("--asm", data),
                            ("--check-cir", raw), ("--asm-cir", raw)):
            compare(readers, mode, value, path)
            count += 1
    for i in range(768):
        path = rng.choice(fixtures)
        data = path.read_bytes()
        lines = data.splitlines(keepends=True)
        if i % 4 == 0:
            at = rng.randrange(len(data))
            data = data[:at] + bytes([rng.randrange(32, 127)]) + data[at+1:]
        elif i % 4 == 1:
            at = rng.randrange(len(lines))
            data = b"".join(lines[:at] + lines[at+1:])
        elif i % 4 == 2:
            at = rng.randrange(len(lines))
            data = b"".join(lines[:at] + [lines[at]] + lines[at:])
        else:
            at, other = rng.randrange(len(lines)), rng.randrange(len(lines))
            lines[at], lines[other] = lines[other], lines[at]
            data = b"".join(lines)
        compare(readers, "--validate", data, f"{path} mutation {i}", False)
        count += 1
    print(f"PASS: {count} CLI differential cases ({len(fixtures)} valid fixtures, 768 mutations)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    check(args.reference, args.candidate)
