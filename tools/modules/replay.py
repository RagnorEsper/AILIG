"""Exercise the locked two-instruction machine on both implementations."""
import argparse
import json
import tempfile
from hashlib import sha256
from pathlib import Path

from ailig.canonical import canonical_bytes
from ailig.g_structured_link_outcome_0_3 import link_g_structured_packages_outcome_0_3
from ailig.memory_json_0_4 import equal
from ailig.structured_multi_project_0_3 import (
    build_locked_structured_project_0_3 as link,
    run_locked_structured_project_tests_0_3 as run_tests,
)
from ailig.structured_package_store_0_3 import StructuredPackageStore03, build_structured_package_lock_0_3
from ailig.structured_project_0_3 import build_structured_project_manifest_0_3
from tools.bench import pilot
from tools.bench.corpus import vectors
from tools.novel.evaluate import compile_both, native, require
from tools.novel.vectors import oracle

DATA = pilot.ROOT / "docs/modules"
NOVEL = DATA.parent / "novel"
FILES = [pilot.HERE / (task + ".ailig") for task in pilot.TASKS] + [
    DATA.parent / "chain/alu.ailig", NOVEL / "retry/G1.ailig", NOVEL / "first/G2.ailig",
    NOVEL / "first/G3.ailig", NOVEL / "first/G5.ailig", DATA / "stack.ailig"]
STACK = "machine.stack"


def migrate(stack, root):
    return (stack.replace("action:u64,state:u64,value:u64", "action:u64,capacity:u64,state:u64,value:u64")
            .replace("    let capacity:u64 = 7\n", ""),
            root.replace("machine.stack.main(a:u64,b:u64,c:u64)", "machine.stack.main(a:u64,b:u64,c:u64,d:u64)")
            .replace("call machine.stack.main a state b", "call machine.stack.main a c state b"))


def cases(updated):
    # ALU code 95 returns the previous state unmodified.
    for op, entries in enumerate(vectors().values()):
        for case in entries[:2]:
            word = int.from_bytes(bytes.fromhex(case["data_hex"]), "little")
            yield [word,0,0,95,0,0,op,4,case["initial"]], case["expected"]
    for op, name, args in [(5,"G1",[99,4,18]), (6,"G2",[8,11]), (7,"G3",[12,2,9,4]),
                           (8,"G5",[3,0xAC82E2]), (8,"G5",[1,255])]:
        state, *rest = args if op != 8 else args[::-1]
        yield [*rest, *([0]*(3-len(rest))),95,0,0,op,4,state], oracle(name,args)
    yield [0,42,7,0,9,7,9,9,1], 0x12A09
    yield [0,42,1,0,9,1,9,9,1], 0 if updated else 0x12A09
    yield [0,7,7,2,0,7,9,9,1], 0x10707
    yield [3,0,7,4,0,7,9,9,0x10203], 2
    yield [1,0,7,4,0,7,9,9,0x1090A], 9
    for state in (0, 1, 2, 255, 512, 2**64-1):
        yield [1,0,7,95,0,0,9,4,state], 0
    yield [0,255,7,95,0,0,9,4,1<<56], 0
    yield [0,1,8,95,0,0,9,4,1], 0 if updated else 257
    yield [0,0,0,95,0,0,10,4,0], 2**64-1


def config(root, deps, updated):
    ref = deps[STACK]
    typ = next(t["type_sha256"] for t in ref["linked"]["interface"]["types"]
               if t["type"].get("name") == "u64")
    tests = [dict(name=f"case{i:03}", arguments=[dict(type_sha256=typ, value=v) for v in args],
                  expected=dict(status="succeeded", value=value))
             for i,(args,value) in enumerate(cases(updated))]
    manifest = build_structured_project_manifest_0_3("pipeline","pipeline.ailig",
        sha256(root.encode()).hexdigest(),"main",ref["limits"],tests)
    lock = build_structured_package_lock_0_3(manifest["manifest_sha256"], [
        dict(name=k,artifact_sha256=v["artifact_sha256"]) for k,v in sorted(deps.items())])
    return manifest, lock


def check(tmp, root, deps, updated, reject=None, probe=False):
    manifest, lock = config(root,deps,updated)
    return compare(tmp, root, deps, manifest, lock, reject, probe)


def compare(tmp, root, deps, manifest, lock, reject=None, probe=False):
    args = []
    for name, data in [("manifest.json",canonical_bytes(manifest)),("pipeline.ailig",root.encode()),
                       ("lock.json",canonical_bytes(lock))]:
        args.append(tmp/name)
        args[-1].write_bytes(data)
    rust = native("build-locked-structured-project-0.3", *args, tmp/"store")
    try:
        build = link(manifest,root,lock,deps)
    except ValueError as exc:
        require(reject and reject in str(exc) and rust.returncode == 2
                and reject.encode() in rust.stderr, (str(exc),rust.stderr[:240]))
        if reject == "undeclared package call":
            outcome = link_g_structured_packages_outcome_0_3(root, lock, deps)
            cli = native("link-structured-packages-outcome-0.3", args[1], args[2], tmp/"store")
            require(outcome["failure"]["code"] == "undeclared_call" and cli.returncode == 0
                    and equal(outcome, json.loads(cli.stdout)), "different import diagnostics")
        return
    require(not reject and rust.returncode == 0 and equal(build,json.loads(rust.stdout)),rust.stderr[:240])
    if probe:
        return
    (tmp/"linked.json").write_bytes(rust.stdout)
    result = native("test-locked-structured-project-0.3",tmp/"linked.json",args[0])
    require(result.returncode == 0,result.stderr[:240])
    report = run_tests(build,manifest)
    require(equal(report,json.loads(result.stdout)), "report mismatch")
    require(report["passed"],[r["name"] for r in report["results"] if not r["passed"]])
    bodies = build["link"]["linked"]["bodies"]
    return dict(build=build["build_sha256"],lock=lock["lock_sha256"],tests=len(report["results"]),
                report=report["report_sha256"],functions=len(bodies),
                operations=sum(len(b["operations"]) for f in bodies for b in f["blocks"]))


def replay(tmp, candidate):
    store = StructuredPackageStore03(tmp/"store")
    root = (DATA/"pipeline.ailig").read_text()
    deps = {}
    for path in FILES:
        src = path.read_text()
        package = src.splitlines()[1].split()[1]
        deps[package] = compile_both(tmp,src)
        store.publish(deps[package])
    before = check(tmp,root,deps,False)
    diagnostic = "undeclared package call" if candidate else None
    private = root.replace("call bench.expr.main a state", "call bench.expr.number a")
    missing = root.replace("import bench.expr.main(a:u64,b:u64) -> u64\n", "")
    indirect = root.replace("let result:u64 = call bench.expr.main a state",
                            "let index:u32 = 0\n    let result:u64 = call.table bench.expr.number index a")
    for bad in (private, missing, indirect):
        require(bad != root, "missing probe")
        check(tmp,bad,deps,False,diagnostic,probe=True)
    if candidate:
        # Private table targets remain valid inside their owning package.
        vm = (pilot.HERE/"vm.ailig").read_text().replace(
            "let state1:u64 = call step op0 state",
            "let index:u32 = 0\n    let state1:u64 = call.table step index op0 state")
        variant = compile_both(tmp, vm)
        store.publish(variant)
        table_root = root.replace("let result:u64 = call bench.vm.main a state",
                                  "let index:u32 = 0\n    let result:u64 = call.table bench.vm.main index a state")
        require(table_root != root and variant != deps["bench.vm"], "missing table controls")
        check(tmp, table_root, {**deps, "bench.vm": variant}, False)
        mixed = table_root.replace("call.table bench.vm.main index", "call.table bench.vm.main,bench.vm.step index")
        check(tmp, mixed, deps, False, diagnostic, probe=True)
    stack, consumer = migrate((DATA/"stack.ailig").read_text(),root)
    changed = {**deps, STACK:compile_both(tmp,stack)}
    store.publish(changed[STACK])
    check(tmp,root,changed,False,"signature mismatch")
    check(tmp,consumer,deps,True,"signature mismatch")
    after = check(tmp,consumer,changed,True)
    require(before != after, "migration ineffective")
    restored = {name: store.load(dep["artifact_sha256"]) for name,dep in deps.items()}
    require(check(tmp,root,restored,False) == before, "rollback mismatch")
    return dict(before=before,after=after,modules=len(deps)+1,
                lines=sum(len(p.read_text().splitlines()) for p in FILES)+len(root.splitlines()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        result = replay(Path(directory), not args.baseline)
    if args.output:
        args.output.write_bytes(canonical_bytes(result) + b"\n")
    else:
        require(equal(result, json.loads((DATA / "report.json").read_bytes())), "evidence drift")
    print(result)
