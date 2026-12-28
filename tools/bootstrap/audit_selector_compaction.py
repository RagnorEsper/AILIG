"""Compare every previously generated selector word, including invalid PCs.

Usage: python tools/bootstrap/audit_selector_compaction.py OLD_GRAPH_SOURCE
       OLD_GRAPH_ASSEMBLY NEW_GRAPH_ASSEMBLY

Both assemblies must be from trusted, independently prepared bootstrap
inputs. Only the generated-plan dispatch actions are called; no arbitrary
scalar actions or user-supplied programs are executed.
"""
import ctypes
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def selectors(source):
    plans = {name.lower().replace(" ", ""): int(count)
             for name, count in re.findall(
                 r"^# BEGIN GENERATED (.+)\n# (\d+) instructions;", source, re.M)}
    main = source.split("export fn main(", 1)[1].split("\nend\n", 1)[0]
    blocks = dict(re.findall(r"^  block (\w+)\([^\n]*\)\n(.*?)(?=^  block |\Z)",
                             main, re.M | re.S))
    mapping = {}
    for body in blocks.values():
        match = re.search(r"let (\w+):u64 = (\d+)\n    let \w+:bool = u64.eq action \1\n"
                          r"    branch \w+ then (\w+)\(", body)
        if not match:
            continue
        call = re.search(r"call (\w+) (?:pc|color)", blocks.get(match[3], ""))
        if call and call[1] in plans:
            mapping[int(match[2])] = call[1]
    if not plans or set(mapping.values()) != set(plans) or len(mapping) != len(plans):
        raise ValueError("not every generated selector has a unique dispatch action")
    return {action: (name, plans[name]) for action, name in mapping.items()}


def load(assembly, library):
    subprocess.run(["cc", "-shared", "-nostdlib", "-Wl,-z,noexecstack",
                    "-o", str(library), str(assembly)], check=True)
    lib = ctypes.CDLL(str(library))
    run = lib.ailig_graph_main
    run.argtypes = [ctypes.c_uint64] * 4
    run.restype = ctypes.c_uint64
    return run


def main():
    old_source, old_assembly, new_assembly = map(Path, sys.argv[1:])
    old = selectors(old_source.read_text())
    new = selectors((Path(__file__).resolve().parents[2] / "bootstrap/graph.ailig").read_text())
    if any(new.get(action) != spec for action, spec in old.items()):
        raise ValueError("existing selector action or size changed")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        before = load(old_assembly, tmp / "old.so")
        after = load(new_assembly, tmp / "new.so")
        checked = 0
        for action, (name, count) in sorted(old.items()):
            for pc in [*range(count + 2), 0xffffffff, (1 << 64) - 1]:
                a, b = before(action, pc, 0, 0), after(action, pc, 0, 0)
                if a != b:
                    raise ValueError(f"{name} PC {pc}: {a:#x} != {b:#x}")
                if pc >= count and a != 0:
                    raise ValueError(f"{name} invalid PC {pc} did not reject")
                checked += 1
        print(f"PASS: {len(old)} selectors, {checked} matching words/boundary PCs")


if __name__ == "__main__":
    main()
