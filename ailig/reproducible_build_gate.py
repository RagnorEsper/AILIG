"""Fail-closed reproducible-build gate for the AILIG Rust validator binaries."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "validator-rs" / "Cargo.toml"
BINARIES = ("ailig-validator", "ailig")
WINDOWS_REPRO_LINK_ARG = "-C link-arg=/Brepro"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _binary_path(target_dir: Path, name: str) -> Path:
    suffix = ".exe" if os.name == "nt" else ""
    return target_dir / "release" / f"{name}{suffix}"


def _tool_version(command: str) -> str:
    completed = subprocess.run(
        [command, "--version"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.strip()


def _deterministic_environment(base: Mapping[str, str], *, windows: bool) -> dict[str, str]:
    environment = dict(base)
    environment["CARGO_INCREMENTAL"] = "0"
    environment["SOURCE_DATE_EPOCH"] = "1"
    if windows:
        rustflags = environment.get("RUSTFLAGS", "").strip()
        if WINDOWS_REPRO_LINK_ARG not in rustflags:
            rustflags = " ".join(part for part in (rustflags, WINDOWS_REPRO_LINK_ARG) if part)
        environment["RUSTFLAGS"] = rustflags
    return environment


def _build(target_dir: Path) -> dict[str, str]:
    environment = _deterministic_environment(os.environ, windows=os.name == "nt")
    subprocess.run(
        [
            "cargo",
            "build",
            "--locked",
            "--release",
            "--bins",
            "--manifest-path",
            str(MANIFEST),
            "--target-dir",
            str(target_dir),
        ],
        check=True,
        env=environment,
    )
    hashes = {}
    for name in BINARIES:
        binary = _binary_path(target_dir, name)
        if not binary.is_file():
            raise FileNotFoundError(f"expected build output is missing: {binary.name}")
        hashes[name] = _sha256(binary)
    return hashes


def build_report(first: dict[str, str], second: dict[str, str]) -> dict[str, Any]:
    if set(first) != set(BINARIES) or set(second) != set(BINARIES):
        raise ValueError("build evidence must contain exactly the canonical AILIG binaries")
    mismatches = [
        {"binary": name, "first_sha256": first[name], "second_sha256": second[name]}
        for name in BINARIES
        if first[name] != second[name]
    ]
    return {
        "schema": "ailig.reproducible-build-gate/0.1",
        "platform": platform.system().lower(),
        "binaries": {
            name: {"first_sha256": first[name], "second_sha256": second[name]}
            for name in BINARIES
        },
        "mismatches": mismatches,
        "passed": not mismatches,
    }


def run_reproducible_build_gate() -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="ailig-repro-a-") as first_root, tempfile.TemporaryDirectory(
        prefix="ailig-repro-b-"
    ) as second_root:
        first = _build(Path(first_root))
        second = _build(Path(second_root))
    report = build_report(first, second)
    report["rustc"] = _tool_version("rustc")
    report["cargo"] = _tool_version("cargo")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify reproducible AILIG Rust builds")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        report = run_reproducible_build_gate()
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(json.dumps({"error": str(error), "passed": False}, sort_keys=True), file=sys.stderr)
        return 2
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
