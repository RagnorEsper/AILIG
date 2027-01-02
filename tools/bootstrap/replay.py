"""Rebuild native recognizers twice. This is a hosted, partial bootstrap."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
import tempfile

from tools.bootstrap.native import COMPONENTS, ROOT, build, recognizer
from tools.bootstrap.static import check
from tools.bootstrap.storage import link


def checksum(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replay(isolated=False):
    baseline = None
    runs = []
    vectors = {}
    static_binary = None
    for run in range(2):
        stages = []
        with tempfile.TemporaryDirectory() as tmp:
            reader = None
            for stage in range(1, 4):
                directory = Path(tmp) / str(stage)
                directory.mkdir()
                lib, report = build(directory, reader=reader)
                reader = directory / "reader"
                link(directory, reader)
                report["reader"] = checksum(reader)
                current = (lib.read_bytes(), report)
                if baseline is None:
                    baseline = current
                if current != baseline:
                    raise ValueError(f"build {run+1}, stage {stage}: input, CIR, assembly or ELF mismatch")
                previous = recognizer(lib, vectors if static_binary is None else None)
                for name in COMPONENTS:
                    raw = (ROOT / "bootstrap" / f"{name}.ailig").read_bytes()
                    if previous.validate(raw) != "ok":
                        raise ValueError(f"stage {stage} rejected {name}")
                # Recording uses the independent Python coordinator. Exercise the
                # native coordinator ABI explicitly in the static transition set.
                for state, event, expected in ((2, 6, 34), (34, 15, 4), (2, 7, 35),
                                               (35, 14, 4), (4, 6, 36), (36, 15, 5),
                                               (34, 14, (1 << 64) - 1)):
                    if previous.step(state, event, 8) != expected:
                        raise ValueError(f"stage {stage}: invalid module cursor transition")
                for depth, index, limit, expected in (
                    (0, 0, 1, 5), (1, 0, 1, 6), (1, 1, 1, 7),
                    (0, 1, 1, 8), (1, 2, 1, (1 << 64) - 1),
                ):
                    if previous.graph.step(3, depth, index, limit) != expected:
                        raise ValueError(f"stage {stage}: invalid graph cursor transition")
                for index, keyword, width, expected in (
                    (0, b"block", 4, 1), (1, b"let", 6, 2), (2, b"return", 2, 0),
                    (2, b"jump", 4, (1 << 64) - 2), (1, b"return", 2, (1 << 64) - 1),
                ):
                    word = int.from_bytes(keyword, "little")
                    if previous.graph.body.step(32, index, 3, width, word) != expected:
                        raise ValueError(f"stage {stage}: invalid instruction cursor transition")
                for event, dotted, state, expected in (
                    (1, 0, 18, 2), (1, 1, 178, 6), (1, 0, (1 << 48) | 2, 7),
                    (10, 0, (2 << 48) | 2, 12), (10, 0, 9, 9),
                ):
                    if previous.graph.body.step(33, event, dotted, state, 0) != expected:
                        raise ValueError(f"stage {stage}: invalid token dispatch")
                if (previous.step(7, int.from_bytes(b"--asm", "little"), 0) != 4
                        or previous.graph.flow.step(32, 1, 8, 0) != 3
                        or previous.graph.body.step(34, 256, 10, 13, 0) != 13):
                    raise ValueError(f"stage {stage}: invalid command, flow or operation")
                for op, first, second, live, expected in (
                    (1, 1, 0, 0, 2), (2, 2, 1, 1, 3), (3, 2, 0, 1, 1),
                    (4, 2, 0, 1, 3), (5, 1, 0, 0, 1), (3, 4, 0, 1, (1 << 64) - 1),
                ):
                    if previous.graph.body.step(35, op, first, second, live) != expected:
                        raise ValueError(f"stage {stage}: invalid memory transition")
                if previous.graph.body.step(36, 8, 8, 3, 0) != 8:
                    raise ValueError(f"stage {stage}: invalid record alignment")
                for action, first, second, expected in (
                    (15, 256, 1, 512), (23, 1 << 26, 1, (1 << 64) - 1),
                    (31, 0, 1, 256), (39, (4 << 32) | 3, 7, 7),
                ):
                    if previous.step(action, first, second) != expected:
                        raise ValueError(f"stage {stage}: invalid buffer plan")
                for byte, prior, expected in ((35, 0, 2), (10, 2, 5), (256, 4, 6)):
                    if previous.step(55, byte, prior) != expected:
                        raise ValueError(f"stage {stage}: invalid physical line transition")
                for packed, size, expected in (
                    (0, 1, 9), (1, 1, 8), (5 << 8, 0, 3), (99, 0, 4),
                    ((3 << 16) | (1 << 8), 3, 26), (3 << 8, 0, (1 << 64) - 1),
                ):
                    if previous.step(63, packed, size) != expected:
                        raise ValueError(f"stage {stage}: invalid lexical cursor")
                location = 7 | 1048576 << 8 | 36 << 29 | 99 << 50
                for descriptor, index, text in (
                    (0, 0, b"ok\n"), (location, 1, b"1048576"),
                    (location, 3, b"36"), (location, 6, b"99"), (location, 8, b""),
                ):
                    if previous.step(71, descriptor, index) != int.from_bytes(text, "little"):
                        raise ValueError(f"stage {stage}: invalid diagnostic")
                if (previous.step(135, 125, 3) != 0 or previous.step(143, 97, 95) != 1
                        or previous.step(111, int.from_bytes(b"false", "little"), 32) != 6
                        or previous.step(119, 34, 128) != 0 or previous.step(127, 48, 19) != 1
                        or previous.step(95, 1, 9) != 6 or previous.step(95, 3, 67108865) != (1 << 64) - 1
                        or previous.step(79, 2, 0) != 6 or previous.step(87, 1, 9) != 32
                        or previous.graph.body.step(37, int.from_bytes(b"u64", "little"),
                                                    int.from_bytes(b"checked", "little"),
                                                    int.from_bytes(b"add", "little"), 333) != 5393):
                    raise ValueError(f"stage {stage}: invalid route, frame or instruction")
                binary = check(directory, vectors, isolated)
                if static_binary is not None and binary != static_binary:
                    raise ValueError("static test binaries differ")
                static_binary = binary
                stages.append(report["sha256"])
        runs.append(stages)
    dependencies = {name: checksum(shutil.which(name)) for name in ("as", "ld", "cc")}
    dependencies["python"] = checksum(sys.executable)
    host = {str(p.relative_to(ROOT)): checksum(p) for p in [
        ROOT / "ailig/g_structured_parser_0_3.py", ROOT / "ailig/backends/x86_64_scalar_0_1.py",
        *(ROOT / "tools/bootstrap" / f"{name}.py" for name in ("driver", "native", "lower", "static", "replay", "storage", "scopes")),
        ROOT / "tools/bootstrap/compile_storage.sh", ROOT / "tools/bootstrap/linux_host.S", ROOT / "tools/bootstrap/linux_runtime.inc",
        ROOT / "tools/bootstrap/runtime_abi.h", ROOT / "tools/bootstrap/scopes.c",
        ROOT / "tools/bootstrap/storage_abi.h", ROOT / "tools/bootstrap/freestanding_formats.h", ROOT / "tools/bootstrap/output.h", ROOT / "tools/bootstrap/native_text.inc", ROOT / "tools/bootstrap/cir.inc", ROOT / "tools/bootstrap/check_cir.inc", ROOT / "tools/bootstrap/cir_validation_text.h", ROOT / "tools/bootstrap/sha256.h",
        ROOT / "tools/bootstrap/amd64.inc", ROOT / "tools/bootstrap/amd64_formats.h", ROOT / "tools/bootstrap/memory.inc", ROOT / "tools/bootstrap/records.inc"
    ]}
    return {"scopes_sha256": baseline[1]["scopes"], "reader_sha256": baseline[1]["reader"], "host_sources": host, "scope": "hosted recognizers only", "python": platform.python_version(),
            "static": {"sha256": hashlib.sha256(static_binary).hexdigest(),
                       "vectors": len(vectors), "isolated": isolated},
            "machine": platform.machine(), "tools": dependencies,
            "inputs": baseline[1]["sources"], "cir": baseline[1]["cir"],
            "assembly": baseline[1]["assembly"], "runs": runs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated", action="store_true", help="run the static test alone in a chroot")
    print(json.dumps(replay(parser.parse_args().isolated), indent=2, sort_keys=True))
