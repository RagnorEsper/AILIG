"""Export one checked revision to a new directory."""
import argparse
import csv
from pathlib import Path

from tools.fused.replay import DATA, canonical_hash, edit, require
from tools.fused.oracle import order
from tools.fused.source import NAMES, dispatch, unit


def revision(version):
    require(0 <= version <= 100, "revision out of range")
    state = {name: unit(i, 0) for i, name in enumerate(NAMES)}
    with (DATA/"history.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == 100, "incomplete history")
    for n, code in enumerate(order()[:version], 1):
        group, op = divmod(code, 10)
        name = NAMES[group]
        row = rows[n-1]
        require((int(row["version"]), int(row["code"]), row["module"]) == (n, code, name),
                "revision order drift")
        state[name] = edit(unit(group, op), unit(group, op+1)).apply(state[name])
        require(canonical_hash(state) == row["state_sha256"], "revision mismatch")
    return {"fused.dispatch": dispatch(), **state}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", type=int)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    modules = revision(args.version)
    args.output.mkdir()
    for key, source in modules.items():
        (args.output/(key+".ailig")).write_bytes(source.encode())
