"""Native composition gate: a real blocker returns 1, tool errors do not."""
import argparse
import copy
from pathlib import Path
import subprocess

from ailig import g_memory_0_4
from ailig.backends.x86_64_scalar_0_1 import _assembly
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[2]


def run(reader, mode, data):
    r = subprocess.run([str(reader), mode], input=data, capture_output=True, timeout=30)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"{mode}: tool failure {r.returncode}: {r.stderr!r}")
    return r


def assembly(raw):
    return _assembly(raw, terminal_traps=True, entry_symbol="ailig_entry",
                     split_function=None, partition=None, provider_raw=None,
                     export_provider=False)[0]


def check(reader):
    source = ROOT / "bootstrap/storage/cell_add.ailig"
    data = source.read_bytes()
    raw = canonical_bytes(g_memory_0_4.compile(data.decode()))
    asm = assembly(raw)
    for mode, value, expected in (("--validate", data, b"ok\n"), ("--cir", data, raw),
                                   ("--check-cir", raw, b"ok\n"), ("--asm", data, asm),
                                   ("--asm-cir", raw, asm)):
        result = run(reader, mode, value)
        if result.returncode or result.stdout != expected:
            raise AssertionError(f"mixed positive {mode} failed")
    # An invalid operand must fail semantically, not merely because of stale hashes.
    invalid = copy.deepcopy(g_memory_0_4.compile(data.decode()))
    body = invalid["bodies"][0]
    op = body["blocks"][0]["operations"][1]
    op["inputs"][1]["source"] = "param:cell"
    op["inputs"][1]["type_sha256"] = body["blocks"][0]["parameters"][0]["type_sha256"]
    body["body_sha256"] = canonical_hash({k:v for k,v in body.items() if k!="body_sha256"})
    invalid["memory_module_sha256"] = canonical_hash({k:v for k,v in invalid.items() if k!="memory_module_sha256"})
    from ailig import memory_cir_0_4
    try:
        memory_cir_0_4.validate(invalid)
    except ValidationError:
        pass
    else:
        raise AssertionError("hosted oracle unexpectedly accepted a reference as scalar")
    if run(reader, "--check-cir", canonical_bytes(invalid)).returncode != 1:
        raise AssertionError("native accepted a re-signed mistyped mixed operand")
    print("PASS: mixed source/CIR/assembly and re-signed negative")

    blocked = False
    for source in sorted((ROOT / "tools/bootstrap/fixtures/gaps").glob("*.ailig")):
        data = source.read_bytes()
        raw = canonical_bytes(g_memory_0_4.compile(data.decode()))
        try:
            asm = assembly(raw)
        except ValueError as exc:
            print(f"{source.stem}: valid hosted CIR; development backend blocked: {exc}")
            asm = None
        verdicts = []
        for mode, value, expected in (("--validate", data, b"ok\n"), ("--cir", data, raw),
                                      ("--check-cir", raw, b"ok\n"), ("--asm", data, asm),
                                      ("--asm-cir", raw, asm)):
            result = run(reader, mode, value)
            verdicts.append(result.returncode == 0)
            if result.returncode == 0 and expected is not None and result.stdout != expected:
                raise AssertionError(f"{source.stem}: {mode} disagrees with oracle")
        print(f"{source.stem}: native {sum(verdicts)}/5 modes accepted")
        if not all(verdicts) or asm is None:
            blocked = True
    return int(blocked)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reader", type=Path)
    args = p.parse_args()
    raise SystemExit(check(args.reader.resolve()))
