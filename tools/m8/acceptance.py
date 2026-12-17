"""Independent stdlib-only acceptance check for an installed M8 toolchain."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def audit(prefix):
    prefix = prefix.resolve()
    binary = prefix / "bin" / ("ailig-graph.exe" if os.name == "nt" else "ailig-graph")
    manifest = json.loads((prefix / "manifest.json").read_bytes())
    smoke = json.loads(subprocess.check_output(
        [sys.executable, "-I", prefix / "bundle.py", "smoke", prefix], timeout=180))
    if (smoke["status"] != "passed" or smoke["diagnostics"] != "passed"
            or len(smoke["repair_reports"]) != 7):
        raise ValueError("incomplete installed evidence")

    def run(command, deny=False, **fields):
        data = json.dumps(dict(command=command, **fields)).encode()
        result = subprocess.run([binary], input=data, capture_output=True, timeout=30)
        if deny:
            if result.returncode != 1 or result.stdout or not result.stderr:
                raise ValueError(f"{command} did not fail closed")
            return
        result.check_returncode()
        return json.loads(result.stdout)

    source = (prefix / "examples/soft_float_structured.ailig").read_text(encoding="utf-8")
    snap = run("snapshot", source=source, source_name="module.ailig")
    node = next(n for n in snap["nodes"] if n["function"] == "double")
    key = node["node_id"]
    patch = run("patch", snapshot=snap, replacements={key: node["statement"].replace(".add ", ".mul ")})
    edit = dict(snapshot=snap, patch=patch, allowed_node_ids=[key])
    result = run("apply", **edit)
    if result["receipt"]["changed_node_ids"] != [key] or ".mul " not in result["snapshot"]["source"]:
        raise ValueError("edit not applied")
    run("apply", deny=True, **dict(edit, allowed_node_ids=["0"*64]))
    run("apply", deny=True, **dict(edit, snapshot=result["snapshot"]))

    rev = snap["snapshot_sha256"]
    plan = dict(names={"double": "twice"}, allowed=["double"])
    renamed = run("rename", snapshot=snap, expected_revision=rev, **plan)
    history = dict(original=snap, current=renamed["snapshot"], receipts=[renamed["receipt"]], plan=[plan])
    if run("rollback_renames", **history) != snap:
        raise ValueError("rollback mismatch")
    run("rollback_renames", deny=True, **dict(history, current=snap))
    flags = dict(snapshot=snap, expected_revision=rev, changes={"double": True}, allowed={"double": True})
    report = run("edit_exports", **flags)
    if report["receipt"]["current"] != ["choose", "double"] or run("verify_exports", report=report, **flags) != report:
        raise ValueError("interface mismatch")
    run("edit_exports", deny=True, **dict(flags, allowed={"double": False}))

    def module(name, extra):
        text = f"""ailig 0.3
module {name}
profile pure
export fn main(v:u64) -> u64
  block entry(v:u64)
    return v
end
""" + extra
        return run("snapshot", source=text, source_name=name + ".ailig")

    left = module("left", """fn twice(v:u64) -> u64
  block entry(v:u64)
    let sum:u64 = u64.add.checked v v
    return sum
end
""")
    right = module("right", "")
    base = digest(dict(left=left["snapshot_sha256"], right=right["snapshot_sha256"]))
    move = dict(snapshots=[left, right], expected_revision=base, source="left", destination="right",
                names=["twice"], allowed=[["left", "right", "twice"]])
    moved = run("move_private", **move)
    old = left["nodes"][0]["node_id"]
    new = moved["snapshots"][1]["nodes"][0]["node_id"]
    if (old == new or moved["receipt"]["nodes"] != {old: new}
            or run("verify_move", report=moved, **move) != moved):
        raise ValueError("move identity mismatch")
    run("move_private", deny=True, **dict(move, allowed=[]))
    return dict(revision=manifest["source_revision"], target=manifest["target"],
                repairs=smoke["repair_reports"], projection=smoke["projection_sha256"],
                edit=result["receipt"]["receipt_sha256"], rename=renamed["receipt"]["receipt_sha256"],
                exports=report["receipt"]["receipt_sha256"], move=moved["receipt"]["receipt_sha256"],
                diagnostics=smoke["diagnostics"], rollback="passed", negative_checks=5)


def verify(result, record):
    if record["milestone"] != "M8" or record["implementation_sha"] != result["revision"]:
        raise ValueError("wrong milestone or source revision")
    if digest(record["installed"]) != digest(result):
        raise ValueError("installed M8 evidence differs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("prefix", type=Path)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    path = args.prefix.resolve()
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as temp:
        try:
            os.chdir(temp)
            result = audit(path)
        finally:
            os.chdir(original)
    if args.check:
        verify(result, json.loads(args.check.read_bytes()))
    print(json.dumps(result, indent=2, sort_keys=True))
