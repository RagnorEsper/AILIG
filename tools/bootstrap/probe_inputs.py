"""Prepare optional M10 reference inputs outside the isolated rebuild."""
from pathlib import Path
import sys

from ailig import g_memory_0_4, g_profile_0_4
from ailig.backends.x86_64_scalar_0_1 import _assembly, canonical_bytes


def prepare(directory):
    directory.mkdir()
    examples = Path(__file__).resolve().parents[2] / "ailig" / "examples"
    for name in ("m4_stack_u64", "m9_record_copy"):
        text = (examples / (name + ".ailig")).read_text(encoding="utf-8")
        memory = name == "m4_stack_u64"
        module = g_memory_0_4.compile(text) if memory else g_profile_0_4.compile(text)[2]
        cir = canonical_bytes(module)
        assembly, _ = _assembly(cir, terminal_traps=not memory, entry_symbol="ailig_entry",
                                split_function=None, partition=None, provider_raw=None,
                                export_provider=False)
        (directory / (name + ".ailig")).write_bytes(text.encode())
        (directory / (name + ".json")).write_bytes(cir)
        (directory / (name + ".s")).write_bytes(assembly)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
