"""Roll out an output mask across the ten instruction units, then expose it."""
import argparse
import json
from pathlib import Path
import tempfile

from tools.fused.export import revision
from tools.fused.replay import (DATA, MAX, NAMES, StructuredPackageStore03, compile_both,
                                edit, linked_check, require, reserved)
from tools.fused.source import ARGS, VALUES

ROOT = "fused.dispatch"
MASKED = "code:u64,mask:u64,x:u64,y:u64,z:u64"
ARGS5 = "code,mask,x,y,z"


def replace(src, old, new, count=1):
    require(src.count(old) == count, f"unexpected occurrences of {old}")
    return src.replace(old, new)


def migrate(root, name, src):
    require(name in NAMES, "unknown dependency")
    # Keep the public four-argument dispatcher stable during the rolling update.
    root = replace(root, f"import {name}.main({ARGS})", f"import {name}.main({MASKED})")
    root = replace(root, f"    let result:u64 = call {name}.main code x y z",
                   f"    let mask:u64 = {MAX}\n    let result:u64 = call {name}.main code mask x y z")
    src = replace(src, f"export fn main({ARGS})", f"""export fn main({MASKED}) -> u64
  block entry({MASKED})
    let raw:u64 = call run code x y z
    let masked:u64 = u64.and raw mask
    return masked
end
fn run({ARGS})""")
    return root, src


def expose(root):
    for name in NAMES:
        require(f"import {name}.main({MASKED})" in root, "incomplete rollout")
    root = replace(root, f"    let mask:u64 = {MAX}\n", "", len(NAMES))
    root = replace(root, ARGS, MASKED, 2*len(NAMES)+2)
    return replace(root, VALUES, ARGS5, 2*len(NAMES))


def sources(stage):
    require(0 <= stage <= 11, "invalid migration stage")
    state = revision(100)
    for name in NAMES[:stage]:
        state[ROOT], state[name] = migrate(state[ROOT], name, state[name])
    if stage == 11:
        state[ROOT] = expose(state[ROOT])
    return state


def suite(stage, witnesses):
    if stage == 11:
        return [([code, mask, *args], value & mask)
                for (code, *args), value in witnesses
                for mask in (MAX, 0, 0x55AA55AA55AA55AA)] + [
                    ([code, 0, 0, 0, 0], MAX) for code in (100, MAX)]
    subset = witnesses if stage in (0, 10) else witnesses[:10]
    return subset + [([code, 0, 0, 0], MAX) for code in (100, MAX)]


def replay(tmp):
    witnesses = [cases[0] for cases in reserved()]
    state = sources(0)
    store = StructuredPackageStore03(tmp/"store")
    deps = {k:compile_both(tmp, state[k]) for k in NAMES}
    for artifact in deps.values():
        store.publish(artifact)
    reports, changes, versions = [], [], []
    for stage in range(12):
        if stage:
            desired = sources(stage)
            delta = {k:edit(state[k], v) for k,v in desired.items() if v != state[k]}
            updated = {**state, **{k:d.apply(state[k]) for k,d in delta.items()}}
            require(updated == desired, "bad migration")
            if stage <= 10:
                name = NAMES[stage-1]
                require(set(delta) == {ROOT, name}, "migration scope")
                artifact = compile_both(tmp, updated[name])
                store.publish(artifact)
                candidate = {**deps, name:artifact}
                linked_check(tmp, state[ROOT], candidate, [], "signature mismatch")
                linked_check(tmp, updated[ROOT], deps, [], "signature mismatch")
                deps = candidate
            else:
                require(set(delta) == {ROOT}, "unexpected dependency edit")
            state = updated
            changes.append(delta)
        result = linked_check(tmp, state[ROOT], deps, suite(stage, witnesses))
        reports.append(result)
        versions.append({k:v["artifact_sha256"] for k,v in deps.items()})
        print("accepted", stage, result["tests"], flush=True)
    for stage in reversed(range(11)):
        for name, change in changes[stage].items():
            state[name] = change.apply(state[name], undo=True)
        require(state == sources(stage), "source rollback drift")
        restored = {k:store.load(v) for k,v in versions[stage].items()}
        report = linked_check(tmp, state[ROOT], restored, suite(stage, witnesses))
        require(report == reports[stage], "rollback mismatch")
        print("restored", stage, flush=True)
    return reports


def export(stage, directory):
    modules = sources(stage)
    directory.mkdir()
    for name, source in modules.items():
        (directory / (name + ".ailig")).write_bytes(source.encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export", nargs=2, metavar=("STAGE", "DIRECTORY"))
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.export:
        stage, destination = args.export
        export(int(stage), Path(destination))
        raise SystemExit
    with tempfile.TemporaryDirectory() as tmp:
        reports = replay(Path(tmp))
    path = DATA/"migration.json"
    if args.write:
        path.write_text(json.dumps(reports, indent=2)+"\n")
    else:
        require(reports == json.loads(path.read_text()), "migration report drift")
