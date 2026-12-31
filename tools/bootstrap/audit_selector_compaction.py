"""Compare every previously generated selector word, including invalid PCs.

Usage: python tools/bootstrap/audit_selector_compaction.py OLD_GRAPH_SOURCE_OR_DIR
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

from selector_registry import SHARDS, shard


def selectors(source):
    plans = {name.lower().replace(" ", ""): int(count)
             for name, count in re.findall(
                 r"^# BEGIN GENERATED (.+)\n# (\d+) instructions;", source, re.M)}
    if not plans:
        return {}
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


def source_registry(path):
    # Monolithic historical source or partitioned source directory.
    paths = [path] if path.is_file() else [path / name for name in
             ("graph.ailig", *(f"{name}.ailig" for name in SHARDS)) if (path/name).exists()]
    result = {}
    for source in paths:
        found = selectors(source.read_text())
        if result.keys() & found.keys():
            raise ValueError("duplicate selector action")
        result.update(found)
    if not result:
        raise ValueError("missing selector registry (supply source directory for split graph)")
    return result


def load(assembly, library):
    parts = [assembly]
    dispatch = assembly.with_name("graph_dispatch.s")
    if dispatch.exists():
        parts.extend(assembly.with_name(name+".s") for name in SHARDS
                     if assembly.with_name(name+".s").exists())
        parts.append(dispatch)
    subprocess.run(["cc", "-shared", "-nostdlib", "-Wl,-z,noexecstack,-z,defs",
                    "-o", str(library), *map(str,parts)], check=True)
    lib = ctypes.CDLL(str(library))
    def bind(name):
        run = getattr(lib,name)
        run.argtypes = [ctypes.c_uint64] * 4
        run.restype = ctypes.c_uint64
        return run
    return bind("ailig_graph_main"), bind if dispatch.exists() else None


def main():
    old_source, old_assembly, new_assembly = map(Path, sys.argv[1:])
    old = source_registry(old_source)
    new = source_registry(Path(__file__).resolve().parents[2] / "bootstrap")
    if any(new.get(action) != spec for action, spec in old.items()):
        raise ValueError("existing selector action or size changed")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        before, _ = load(old_assembly, tmp / "old.so")
        after, shard_bind = load(new_assembly, tmp / "new.so")
        checked = 0
        for action, (name, count) in sorted(old.items()):
            direct = shard_bind("ailig_"+shard(action)+"_main") if shard_bind else None
            for pc in [*range(count + 2), 0xffffffff, (1 << 64) - 1]:
                a, b = before(action, pc, 0, 0), after(action, pc, 0, 0)
                if a != b or (direct and b!=direct(action,pc,0,0)):
                    raise ValueError(f"{name} PC {pc}: {a:#x} != {b:#x}")
                if pc >= count and a != 0:
                    raise ValueError(f"{name} invalid PC {pc} did not reject")
                checked += 1
        print(f"PASS: {len(old)} selectors, {checked} matching words/boundary PCs")
        if shard_bind:
            # Bounded public scalar dispatch and all holes of the route
            # table. Test high IDs to catch low-byte aliasing.
            core = shard_bind("ailig_graph_core")
            direct_shards = {name: shard_bind("ailig_"+name+"_main") for name in SHARDS}
            routes=0
            for action in [*range(max(new)+2), 255,256,281,0xffffffff,(1<<64)-1]:
                if action in new:
                    if any(run(action,0,0,0)!=0 for name,run in direct_shards.items()
                           if name!=shard(action)):
                        raise ValueError("unassigned action accepted by wrong shard")
                    routes+=1
                if action in old or action in new:
                    continue
                for args in ((0,0,0),(1,1,1),(2,3,1),(7,64,0)):
                    x=before(action,*args)
                    if x!=after(action,*args) or x!=core(action,*args):
                        raise ValueError(f"nonselector route changed: {action}, {args}")
                    if any(run(action,*args)!=0 for run in direct_shards.values()):
                        raise ValueError(f"nonselector accepted by shard: {action}")
                    routes+=1
            print(f"PASS: {routes} core/hole/high-ID and disjoint-shard routing cases")


if __name__ == "__main__":
    main()
