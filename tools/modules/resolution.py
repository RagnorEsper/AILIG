"""Mutate the actual release graph and require Python/Rust solver parity."""
import json
import subprocess

from ailig.canonical import canonical_bytes
from ailig.structured_dependency_solver_0_4 import (
    build_structured_package_release_0_4 as release,
    solve_structured_package_lock_0_4 as solve,
)
from tools.novel.evaluate import BIN, equal, require


def check_graph(tmp, manifest, req, registry):
    def check(entries, error=None):
        path = tmp / "scenario.json"
        path.write_bytes(canonical_bytes(entries))
        result = subprocess.run([BIN, "solve-structured-package-lock-0.4", manifest,
                                 canonical_bytes(req), path], capture_output=True, timeout=30)
        try:
            lock = solve(manifest, req, entries)
        except ValueError as exc:
            require(error and error in str(exc) and result.returncode == 2
                    and error.encode() in result.stderr, (str(exc), result.stderr[:200]))
            return
        require(not error and result.returncode == 0 and equal(lock, json.loads(result.stdout)),
                "solver parity failure")
        return lock

    by_name = {r["name"]: r for r in registry}
    base = check(registry)
    require(base == check(list(reversed(registry))), "registry order changed lock")
    decoder = by_name["novel.scalar"]
    major = release(decoder["name"], "2.0.0", decoder["artifact_sha256"], [])
    require(check(registry + [major]) == base, "incompatible major selected")
    name = "uc.index0"
    index = by_name[name]
    deps = [dict(item, constraint="=2.0.0") if item["name"] == decoder["name"] else item
            for item in index["dependencies"]]
    conflict = release(name, "1.1.0", index["artifact_sha256"], deps)
    require(check(registry + [major, conflict]) == base, "solver failed to backtrack")
    remaining = [r for r in registry if r["name"] != name]
    check(remaining + [major, conflict], "dependency conflict")
    check([r for r in registry if r["name"] != "uc.data0p0"], "unavailable release")
    cycle = release(decoder["name"], "1.0.0", decoder["artifact_sha256"], req[:1])
    check([r for r in registry if r != decoder] + [cycle], "dependency cycle")
    check(registry + [index], "duplicate package release")
    return base
