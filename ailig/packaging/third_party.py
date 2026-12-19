"""Collect target-filtered Cargo license declarations and upstream notices."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from ailig.toolchain_bundle_0_4 import TARGETS


def collect(metadata, target):
    if target not in TARGETS:
        raise ValueError(f"unsupported target: {target}")
    packages = {item["id"]: item for item in metadata["packages"]}
    nodes = {item["id"]: item for item in metadata["resolve"]["nodes"]}
    root = metadata["resolve"]["root"]
    if packages[root]["name"] != "ailig-validator":
        raise ValueError("expected ailig-validator as Cargo root")
    pending = [root]
    seen = {root}
    while pending:
        for edge in nodes[pending.pop()]["deps"]:
            dep = edge["pkg"]
            if dep not in seen and any(kind["kind"] is None for kind in edge["dep_kinds"]):
                seen.add(dep)
                pending.append(dep)

    records, texts = [], {}
    for package in sorted(
        (packages[key] for key in seen - {root}),
        key=lambda p: (p["name"], p["version"], p["source"] or ""),
    ):
        name, version = package["name"], package["version"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or not re.fullmatch(r"[0-9A-Za-z.+-]+", version):
            raise ValueError("unexpected Cargo package name or version")
        directory = Path(package["manifest_path"]).resolve().parent
        candidates = {
            p for p in directory.iterdir()
            if p.is_file() and re.match(r"^(LICENSE|LICENCE|COPYING|NOTICE|COPYRIGHT)(?:$|[._-])", p.name, re.I)
        }
        if package.get("license_file"):
            candidates.add(directory / package["license_file"])
        entries = []
        for path in sorted(candidates):
            resolved = path.resolve(strict=True)
            if not resolved.is_relative_to(directory) or not resolved.is_file():
                raise ValueError(f"license path escapes Cargo package: {name}")
            member = f"licenses/{name}-{version}/{resolved.relative_to(directory).as_posix()}"
            content = resolved.read_bytes()
            if member in texts and texts[member] != content:
                raise ValueError(f"conflicting upstream notice: {member}")
            texts[member] = content
            entries.append({"path": member, "sha256": hashlib.sha256(content).hexdigest()})
        records.append({
            "name": name, "version": version, "source": package["source"],
            "license_expression": package["license"],
            "texts": sorted({item["path"]: item for item in entries}.values(), key=lambda item: item["path"]),
            "review_required": not (package["license"] or package["license_file"]) or not entries,
        })
    report = {
        "schema": "ailig.cargo-third-party/0.1",
        "target": target,
        "scope": "Cargo normal dependency graph with default features, filtered by target",
        "runtime_review": "Cargo scope only; consult native runtime.json and Rust notices for distribution review",
        "packages": records,
    }
    return report, texts


def inventory(repository, target):
    manifest = repository / "ailig/validator-rs/Cargo.toml"
    raw = subprocess.check_output([
        "cargo", "metadata", "--format-version", "1", "--locked",
        "--manifest-path", str(manifest), "--filter-platform", target,
    ], timeout=300)
    return collect(json.loads(raw), target)


def payload(report, texts):
    return {
        **texts,
        "metadata/third-party-cargo.json": (
            json.dumps(report, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=TARGETS)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report, texts = inventory(Path.cwd(), args.target)
    args.output.mkdir()
    for member, data in payload(report, texts).items():
        path = args.output / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


if __name__ == "__main__":
    main()
