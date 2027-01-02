"""Compile canonical M10 sources with the hash-pinned Linux M9 distribution.

Run in a fresh Python process with -I -S. This adapter only defines the
external bootstrap symbol names. Parsing, validation and instruction
emission come from the unmodified M9 ZIP, not the checkout.
"""
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import zipfile

DIGEST = "a05e6f03120328b1a7595fcf3bff577662966e3a4b8a4b5e8173137072c0b439"
EXPORTS = {
    "lexeme": ("scan",), "declaration": ("body", "signature", "rules"),
    "value": ("main", "rules"), "flow": ("main", "rules"), "graph": ("core",), "graphplans": ("main",), "layoutplans": ("main",), "controlplans": ("main",), "decodeplans": ("main",), "lifecycleplans": ("main",), "module": ("main", "rules", "normalizebyte", "shafeed", "shapermute", "sharound", "shaschedule"),
}


def prepare(package, out):
    if not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit("use python -I -S tools/bootstrap/prepare_m9.py PACKAGE.zip NEW_DIR")
    data = package.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise SystemExit("M9 Linux ZIP digest mismatch")
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(io.BytesIO(data)) as bundle:
            bundle.extractall(tmp, [n for n in bundle.namelist() if n.startswith("ailig/")])
        sys.path.insert(0, tmp)
        from ailig.backends.x86_64_scalar_0_1 import _function_lines
        from ailig.canonical import canonical_bytes
        from ailig.g_structured_parser_0_3 import compile_g_structured_0_3

        out.mkdir()
        hashes = []
        for name, exports in EXPORTS.items():
            path = f"bootstrap/{name}.ailig"
            text = (root / path).read_text(encoding="utf-8")
            hashes.append(f"{hashlib.sha256(text.encode()).hexdigest()}  {path}\n")
            linked = compile_g_structured_0_3(text)[2]
            if not set(exports).issubset(linked["entrypoints"]):
                raise ValueError(f"missing M9 export in {name}")
            symbols = {fn["name"]: f".L{name}_{i}"
                       for i, fn in enumerate(linked["interface"]["functions"])}
            lines = [".text"]
            for body in linked["bodies"]:
                fn = body["function"]
                symbol = f"ailig_{name}_{fn}" if fn in exports else None
                if symbol:
                    lines.append(f".globl {symbol}")
                lines.extend(_function_lines(body, symbols, {}, export_symbol=symbol,
                                             terminal_traps=True))
            (out / f"{name}.s").write_bytes(("\n".join(lines) + "\n").encode())
            (out / f"{name}.json").write_bytes(canonical_bytes(linked))
        # The generated assembly bridge only binds stable selector IDs.
        dispatch_path = "tools/bootstrap/graph_dispatch.S"
        dispatch = (root / dispatch_path).read_bytes()
        hashes.append(f"{hashlib.sha256(dispatch).hexdigest()}  {dispatch_path}\n")
        (out / "graph_dispatch.s").write_bytes(dispatch)
        # These are compiled by the temporary reader, not the M9 package.
        for name in ("slot_read", "slot_write", "cell_read", "cell_write", "cell8_read", "cell8_write", "cell32_read", "cell32_write", "cell_add", "cell_copy", "cell_replace", "cell_start", "cell_mark", "word_read", "word_read8", "span_read", "span_write"):
            path = f"bootstrap/storage/{name}.ailig"
            hashes.append(f"{hashlib.sha256((root / path).read_bytes()).hexdigest()}  {path}\n")
        (out / "sources.sha256").write_bytes("".join(hashes).encode())
        (out / "package.sha256").write_bytes((DIGEST + "\n").encode())
        sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
                for p in sorted(out.iterdir())]
        (out / "SHA256SUMS").write_bytes("".join(sums).encode())


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
