"""Build and exercise a generated Unicode property index with transitive releases."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile
import unicodedata as ud

from ailig.canonical import canonical_bytes, canonical_hash
from ailig.structured_dependency_solver_0_4 import build_structured_package_release_0_4 as release
from ailig.structured_resolved_project_0_4 import (
    build_resolved_structured_project_0_4 as build,
    run_resolved_structured_project_tests_0_4 as execute,
)
from tools.modules.replay import (
    DATA, NOVEL, StructuredPackageStore03, build_structured_project_manifest_0_3,
    compile_both, equal, require,
)
from tools.modules.intervals import verify
from tools.modules.resolution import check_graph
from tools.novel.evaluate import BIN

FIELDS = (ud.category, ud.bidirectional, ud.combining, str.isnumeric)
SPAN = 512
DECODER = "novel.scalar"


def tree(name, cuts, values):
    lines = ["ailig 0.3", f"module {name}", "profile pure", "export fn main(x:u64) -> u64"]

    def emit(label, lo, hi):
        lines.append(f"  block {label}(x:u64)")
        if lo == hi:
            lines.extend([f"    let result:u64 = {values[lo]}", "    return result"])
            return
        mid = (lo + hi)//2
        lines.extend([f"    let bound:u64 = {cuts[mid]}", "    let less:bool = u64.lt x bound",
                      f"    branch less then low{mid}(x) else high{mid}(x)"])
        emit(f"low{mid}", lo, mid)
        emit(f"high{mid}", mid+1, hi)

    emit("entry", 0, len(cuts))
    return "\n".join(lines + ["end", ""])


def project():
    require(ud.unidata_version == "15.0.0", "requires Python 3.12")
    packages = {DECODER: (NOVEL / "first/G5.ailig").read_text()}
    groups, labels, routes, samples = {}, [], [], []
    for field, fn in enumerate(FIELDS):
        starts, values = [], []
        for point in range(0x110000):
            value = fn(chr(point))
            if not values or value != values[-1]:
                starts.append(point)
                values.append(value)
        names = sorted(set(values))
        labels.append(names if field < 2 else [])
        codes = [names.index(v) if field < 2 else int(v) for v in values]
        key = f"uc.index{field}"
        pages = []
        for offset in range(0, len(values), SPAN):
            page = f"uc.data{field}p{len(pages)}"
            pages.append(page)
            packages[page] = tree(page, starts[offset+1:offset+SPAN], codes[offset:offset+SPAN])
        groups[key] = sorted([DECODER, *pages])
        packages[key] = tree(key, starts[SPAN::SPAN], list(range(len(pages))))
        routes.extend([f"  block field{field}(field:u64,x:u64)",
                       f"    let tag:u64 = {field}", "    let hit:bool = u64.eq field tag",
                       f"    branch hit then select{field}(x) else " +
                       (f"field{field+1}(field,x)" if field < 3 else "invalid(x)"),
                       f"  block select{field}(x:u64)", f"    let page:u64 = call {key}.main x",
                       "    let index:u32 = u64.to-u32.checked page",
                       "    let result:u64 = call.table " + ",".join(p+".main" for p in pages) + " index x",
                       "    return result"])
        for point in [0x41, 0x301, 0x1d7ce, *starts[SPAN::SPAN]]:
            raw = chr(point).encode()
            value = fn(chr(point))
            samples.append(([field, len(raw), int.from_bytes(raw, "little")],
                            names.index(value) if field < 2 else int(value)))
    samples.extend([([0,1,255],2**64-1), ([4,1,65],2**64-1)])
    root = ["ailig 0.3", "module uc.lookup", "profile pure",
            "import novel.scalar.main(length:u64,word:u64) -> u64"]
    root.extend(f"import {n}.main(x:u64) -> u64" for n in sorted(packages) if n != DECODER)
    root.extend(["export fn main(field:u64,length:u64,word:u64) -> u64",
                 "  block entry(field:u64,length:u64,word:u64)",
                 "    let x:u64 = call novel.scalar.main length word", "    let endvalue:u64 = 1114112",
                 "    let valid:bool = u64.lt x endvalue",
                 "    branch valid then field0(field,x) else invalid(x)", *routes,
                 "  block invalid(x:u64)", "    let error:u64 = 18446744073709551615",
                 "    return error", "end"])
    return packages, groups, "\n".join(root)+"\n", labels, samples


def requirements(names):
    return [dict(name=n, constraint="^1.0.0") for n in sorted(names)]


def cli(*args):
    result = subprocess.run([BIN,*args], capture_output=True, timeout=480)
    require(result.returncode == 0, result.stderr[:300])
    return json.loads(result.stdout)


def run(tmp):
    packages, groups, root, labels, samples = project()
    store = StructuredPackageStore03(tmp/"store")
    releases = []
    for name, source in packages.items():
        artifact = compile_both(tmp, source)
        identity = store.publish(artifact)
        releases.append(release(name, "1.0.0", identity, requirements(groups.get(name, []))))
        if name == DECODER:
            limits = artifact["limits"]
            typ = next(t["type_sha256"] for t in artifact["linked"]["interface"]["types"]
                       if t["type"].get("name") == "u64")
        print(name, len(source.splitlines()), flush=True)
    tests = [dict(name=f"case{i:03}",arguments=[dict(type_sha256=typ,value=v) for v in args],
                  expected=dict(status="succeeded",value=answer))
             for i,(args,answer) in enumerate(samples)]
    manifest = build_structured_project_manifest_0_3("lookup","lookup.ailig",
        sha256(root.encode()).hexdigest(),"main",limits,tests)
    req = requirements(groups)
    for key, data in [("manifest",manifest),("req",req),("registry",releases)]:
        (tmp/key).write_bytes(canonical_bytes(data))
    (tmp/"lookup.ailig").write_text(root)
    lock = check_graph(tmp, manifest["manifest_sha256"], req, releases)
    actual = cli("build-resolved-structured-project-0.4",tmp/"manifest",tmp/"lookup.ailig",
                 tmp/"req",tmp/"registry",tmp/"store")
    print("Rust build ready",flush=True)
    built = build(manifest,root,req,releases,store)
    require(equal(actual,built),"build mismatch")
    require(equal(lock, built["lock"]), "standalone and build locks differ")
    del actual
    require({p["name"] for p in built["lock"]["packages"]} == set(packages),"resolution drift")
    (tmp/"project").write_bytes(canonical_bytes(built))
    tested = cli("test-resolved-structured-project-0.4",tmp/"project",tmp/"manifest")
    print("Rust tests",tested["passed"],flush=True)
    report = execute(built,manifest)
    require(report["passed"] and equal(report,tested), "test mismatch")
    bodies = built["build"]["link"]["linked"]["bodies"]
    return dict(lines=sum(len(s.splitlines()) for s in [root,*packages.values()]),
                sources=canonical_hash(dict(packages,root=root)),unicode=ud.unidata_version,
                categories=labels[0],bidi=labels[1],modules=len(packages)+1,direct=len(req),
                transitive=len(packages)-len(req),functions=len(bodies),tests=len(tests),
                property_checks=verify(bodies, FIELDS, labels),
                blocks=sum(len(f["blocks"]) for f in bodies),
                operations=sum(len(b["operations"]) for f in bodies for b in f["blocks"]),
                lock=built["lock"]["lock_sha256"],build=built["resolved_build_sha256"],
                report=report["resolved_report_sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--sources", type=Path, help="export sources to a new directory and exit")
    args = parser.parse_args()
    if args.sources:
        sources, _, lookup, _, _ = project()
        args.sources.mkdir()
        for name, text in {**sources, "lookup": lookup}.items():
            (args.sources / (name + ".ailig")).write_bytes(text.encode())
        raise SystemExit(0)
    with tempfile.TemporaryDirectory() as directory:
        result = run(Path(directory))
    if args.output:
        args.output.write_bytes(canonical_bytes(result)+b"\n")
    else:
        require(equal(result,json.loads((DATA/"unicode50.json").read_bytes())),"evidence drift")
    print(result)
