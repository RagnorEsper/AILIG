"""Compare verified M9 and five native readers on memory ABI requirements.

Run with -I -S, the M9 package and a completed from_m9.sh directory.
With --stage1-only, probe the first reader without claiming clean-chain coverage.
Exit 1 for a missing capability, 2 for a broken control or infrastructure.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

DIGEST = "a05e6f03120328b1a7595fcf3bff577662966e3a4b8a4b5e8173137072c0b439"


def audit(package, build, tmp, readers_only=False, stage1_only=False):
    if hashlib.sha256(package.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("unexpected M9 Linux package")
    with zipfile.ZipFile(package) as z:
        z.extractall(tmp, [n for n in z.namelist() if n.startswith(("ailig/", "examples/"))])
    sys.path.insert(0, str(tmp))
    from ailig import g_memory_0_4
    from ailig.backends.x86_64_scalar_0_1 import _assembly, canonical_bytes

    readers = [build / "stage1/reader"] + [
        build / "build" / run / stage / "reader"
        for run in ("run1", "run2") for stage in ("stage2", "stage3")]
    if stage1_only:
        readers = readers[:1]
        print("Stage 1 only. Reproduction not checked.")
    fixtures = Path(__file__).resolve().parent / "fixtures"
    storage = sorted((fixtures.parents[2] / "bootstrap/storage").glob("*.ailig"))
    if not storage:
        raise ValueError("missing storage sources")
    control = tmp / "examples/m4_stack_u64.ailig"
    native_missing = m9_missing = False
    for src in [control, *(fixtures / (name + ".ailig") for name in
                            ("borrowed_cell", "indexed_buffer", "local_buffer")),
                *storage]:
        source = src.read_bytes()
        raw = canonical_bytes(g_memory_0_4.compile(source.decode("utf-8")))
        print(src.stem, "M9 CIR", hashlib.sha256(raw).hexdigest())
        try:
            asm = _assembly(raw, terminal_traps=True, entry_symbol="ailig_entry",
                            split_function=None, partition=None, provider_raw=None,
                            export_provider=False)[0]
        except ValueError as exc:
            if src == control:
                raise
            print("M9 emitter rejected:", exc)
            m9_missing = True
            asm = None
        else:
            subprocess.run(["as", "--64", "-o", tmp / "probe.o", "-"], input=asm, check=True)
            print("M9 assembled", len(asm))
        expected_asm = asm
        for mode, data in (("--validate", source), ("--cir", source), ("--check-cir", raw),
                           ("--asm", source), ("--asm-cir", raw)):
            accepted = 0
            for reader in readers:
                run = subprocess.run([reader, mode], input=data, capture_output=True, timeout=15)
                if run.returncode == 1 and src != control:
                    native_missing = True
                    continue
                run.check_returncode()
                if mode.startswith("--asm"):
                    if not run.stdout or (expected_asm is not None and run.stdout != expected_asm):
                        raise ValueError(f"{reader} {mode}: incorrect assembly")
                    expected_asm = run.stdout
                    subprocess.run(["as", "--64", "-o", tmp / "native.o", "-"],
                                   input=run.stdout, check=True)
                elif run.stdout != (raw if mode == "--cir" else b"ok\n"):
                    raise ValueError(f"{reader} {mode}: unexpected verdict")
                accepted += 1
            print(mode, f"{accepted}/{len(readers)}")
    print("M9 emission:", "incomplete" if m9_missing else "passed")
    print("Native readers:", "incomplete" if native_missing else "passed")
    return int(native_missing or (m9_missing and not readers_only))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("build", type=Path)
    parser.add_argument("--readers-only", action="store_true")
    parser.add_argument("--stage1-only", action="store_true")
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.flags.no_site:
        parser.error("use python -I -S")
    try:
        with tempfile.TemporaryDirectory() as directory:
            sys.exit(audit(args.package, args.build.resolve(), Path(directory),
                           args.readers_only, args.stage1_only))
    except Exception as exc:
        print("audit failed:", exc, file=sys.stderr)
        sys.exit(2)
