"""Generate an AILIG decision tree for single-character Python identifiers."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unicodedata

from ailig.canonical import canonical_bytes, canonical_hash
from tools.modules.replay import (
    DATA, NOVEL, StructuredPackageStore03, build_structured_package_lock_0_3,
    build_structured_project_manifest_0_3, compare, compile_both, require,
)


def boundaries():
    require(unicodedata.unidata_version == "15.0.0", "use CPython 3.12 with Unicode 15.0")
    return [i for i in range(1, 0x110000) if chr(i).isidentifier() != chr(i-1).isidentifier()]


def tree(name, points, start):
    lines = ["ailig 0.3", f"module {name}", "profile pure", "export fn main(x:u64) -> u64"]

    def emit(label, cuts, value):
        lines.append(f"  block {label}(x:u64)")
        if not cuts:
            lines.extend([f"    let result:u64 = {value}", "    return result"])
            return
        mid = len(cuts)//2
        bound = cuts[mid]
        lines.extend([f"    let bound:u64 = {bound}", "    let less:bool = u64.lt x bound",
                      f"    branch less then low{bound}(x) else high{bound}(x)"])
        emit(f"low{bound}", cuts[:mid], value)
        emit(f"high{bound}", cuts[mid+1:], value ^ ((mid+1) % 2))

    emit("entry", points, start)
    return "\n".join(lines + ["end", ""])


def project():
    cuts = boundaries()
    packages = {"novel.scalar": (NOVEL / "first/G5.ailig").read_text()}
    root = ["ailig 0.3", "module unicode.identifier", "profile pure",
            "import novel.scalar.main(length:u64,word:u64) -> u64"]
    routes = []
    for i in range(0, len(cuts)+1, 128):
        name = f"unicode.part{i//128}"
        packages[name] = tree(name, cuts[i:i+127], i % 2)
        root.append(f"import {name}.main(x:u64) -> u64")
        label = f"route{i}"
        routes.append(f"  block {label}(x:u64)")
        if i+127 < len(cuts):
            routes.extend([f"    let bound:u64 = {cuts[i+127]}",
                           "    let less:bool = u64.lt x bound",
                           f"    branch less then use{i}(x) else route{i+128}(x)",
                           f"  block use{i}(x:u64)"])
        routes.extend([f"    let answer:u64 = call {name}.main x", "    return answer"])
    root.extend(["export fn main(length:u64,word:u64) -> u64",
                 "  block entry(length:u64,word:u64)",
                 "    let scalar:u64 = call novel.scalar.main length word",
                 "    jump route0(scalar)", *routes, "end"])
    return packages, "\n".join(root)+"\n"


def run(tmp):
    packages, root = project()
    store = StructuredPackageStore03(tmp/"store")
    deps = {}
    for name, source in packages.items():
        artifact = compile_both(tmp, source)
        store.publish(artifact)
        deps[name] = artifact
        print(name, len(source.splitlines()), flush=True)
    decoder = deps["novel.scalar"]
    typ = next(t["type_sha256"] for t in decoder["linked"]["interface"]["types"]
               if t["type"].get("name") == "u64")
    cuts = boundaries()
    samples = [0, 95, 0x10ffff] + [cuts[i]+d for i in range(127,len(cuts),128) for d in (-1,0)]
    inputs = [(chr(x).encode(), int(chr(x).isidentifier())) for x in samples]
    inputs += [(b"\xff",0),(b"\xc0\xaf",0),(b"\xed\xa0\x80",0)]
    tests = [dict(name=f"input{i:03}", arguments=[dict(type_sha256=typ, value=v)
             for v in (len(data), int.from_bytes(data, "little"))],
             expected=dict(status="succeeded",value=value)) for i,(data,value) in enumerate(inputs)]
    manifest = build_structured_project_manifest_0_3("identifier","pipeline.ailig",
        sha256(root.encode()).hexdigest(),"main",decoder["limits"],tests)
    lock = build_structured_package_lock_0_3(manifest["manifest_sha256"], [
        dict(name=k,artifact_sha256=v["artifact_sha256"]) for k,v in sorted(deps.items())])
    result = compare(tmp,root,deps,manifest,lock)
    return dict(result, modules=len(deps)+1, unicode=unicodedata.unidata_version,
                sources=canonical_hash(dict(packages,root=root)), boundaries=len(cuts),
                lines=sum(len(s.splitlines()) for s in [root,*packages.values()]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        report = run(Path(directory))
    if args.output:
        args.output.write_bytes(canonical_bytes(report)+b"\n")
    else:
        require(report == json.loads((DATA / "scale.json").read_bytes()), "scale drift")
    print(report)
