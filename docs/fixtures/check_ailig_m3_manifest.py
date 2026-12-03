"""Check the wire format and artifact identities of an M3 lowering manifest."""

import argparse
import hashlib
import json
from pathlib import Path
import re


INPUT_NAMES = {"cir", "target_abi", "toolchain", "lowering_plan", "source_map"}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate member: {key}")
        result[key] = value
    return result


def _check_digest(name, declared, artifact):
    if not isinstance(declared, str) or not re.fullmatch(r"[0-9a-f]{64}", declared):
        raise ValueError(f"invalid digest: {name}")
    if artifact is None or artifact.is_symlink() or not artifact.is_file():
        raise ValueError(f"missing or invalid artifact: {name}")
    with artifact.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != declared:
        raise ValueError(f"digest mismatch: {name}")


def check(raw, artifacts):
    if len(raw) > 4096:
        raise ValueError("manifest exceeds wire size")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(value, dict) or value.get("stage") not in ("planned", "emitted"):
        raise ValueError("invalid manifest stage")
    expected = {"schema", "target", "profile", "stage", "inputs"}
    if value["stage"] == "emitted":
        expected.add("object_sha256")
    if set(value) != expected:
        raise ValueError("invalid manifest members")
    if (value["schema"], value["target"], value["profile"]) != (
        "ailig.m3-lowering/0.1", "x86_64-unknown-none", "freestanding"
    ):
        raise ValueError("unsupported schema, target or profile")
    inputs = value["inputs"]
    if not isinstance(inputs, dict) or set(inputs) != INPUT_NAMES:
        raise ValueError("invalid input members")
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
    if raw != canonical:
        raise ValueError("manifest is not canonical")
    required = set(INPUT_NAMES)
    if inputs["source_map"] is None:
        required.remove("source_map")
    if value["stage"] == "emitted":
        required.add("object")
    if set(artifacts) != required:
        raise ValueError("artifact set does not match manifest")
    for name in sorted(required):
        declared = value["object_sha256"] if name == "object" else inputs[name]
        _check_digest(name, declared, artifacts[name])
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    for name in sorted(INPUT_NAMES | {"object"}):
        parser.add_argument("--" + name.replace("_", "-"), type=Path)
    args = vars(parser.parse_args())
    manifest = args.pop("manifest")
    try:
        with manifest.open("rb") as stream:
            raw = stream.read(4097)
        print(check(raw, {name: path for name, path in args.items() if path is not None}))
    except (OSError, ValueError, RecursionError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
