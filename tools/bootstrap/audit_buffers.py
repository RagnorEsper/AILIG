"""Compare verified M9 and five native readers on memory ABI requirements.

Run with -I -S, the M9 package and a completed from_m9.sh directory.
Exit 1 for a missing capability, 2 for a broken control or infrastructure.
"""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

DIGEST = "a05e6f03120328b1a7595fcf3bff577662966e3a4b8a4b5e8173137072c0b439"


def audit(package, build, tmp, readers_only=False):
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
    fixtures = Path(__file__).resolve().parent / "fixtures"
    control = tmp / "examples/m4_stack_u64.ailig"
    native_missing = m9_missing = False
    for src in [control, *(fixtures / (name + ".ailig") for name in
                            ("borrowed_cell", "indexed_buffer", "local_buffer")),
                *(fixtures.parents[2] / "bootstrap/storage" / (name + ".ailig") for name in
                  ("cell8_read", "cell8_write", "cell32_read", "cell32_write", "cell_add", "cell_copy", "cell_replace", "cell_start", "cell_mark", "word_read", "word_read8", "span_read", "span_write"))]:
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
                    if not run.stdout or (asm is not None and run.stdout != asm):
                        raise ValueError(f"{reader} {mode}: incorrect assembly")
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
    readers_only = sys.argv[3:] == ["--readers-only"]
    if not sys.flags.isolated or not sys.flags.no_site or (len(sys.argv) != 3 and not readers_only):
        print("use python -I -S tools/bootstrap/audit_buffers.py PACKAGE.zip BUILD [--readers-only]", file=sys.stderr)
        sys.exit(2)
    try:
        with tempfile.TemporaryDirectory() as directory:
            sys.exit(audit(Path(sys.argv[1]), Path(sys.argv[2]).resolve(), Path(directory), readers_only))
    except Exception as exc:
        print("audit failed:", exc, file=sys.stderr)
        sys.exit(2)
