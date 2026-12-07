"""Exercise the installed CLI entry point with typed atomic CIR and negative cases."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys


def main():
    work = Path(sys.argv[1])
    target = Path(__file__).with_name("ailig_m3_target_abi_0_1.json")
    assembler = Path(shutil.which("as")).resolve()
    pin = sha256(assembler.read_bytes()).hexdigest()
    cell = "atomic-cell-u64-wb"
    functions = (
        ("ailig_load_acquire", "load", "acquire", [cell], "u64"),
        ("ailig_store_release", "store", "release", [cell, "u64"], "unit"),
        ("ailig_fetch_add_seq_cst", "fetch-add", "seq_cst", [cell, "u64"], "u64"),
        ("ailig_fence_seq_cst", "fence", "seq_cst", [], "unit"),
    )
    source = work / "atomic.cir.json"

    def emit(cir, name, output):
        raw = json.dumps(cir, separators=(",", ":"), sort_keys=True).encode("ascii")
        source.write_bytes(raw)
        process = subprocess.run(
            [sys.executable, "-m", "ailig.backends.x86_64_scalar_0_1", source,
             "--target-abi", target, "--assembler", assembler, "--assembler-sha256", pin,
             "--entry-symbol", name, "--output", output],
            capture_output=True, check=False, timeout=15,
        )
        return process, raw

    for name, opcode, order, parameters, result in functions:
        cir = {
            "schema": "ailig.atomic-u64-cir/0.1", "profile": "freestanding",
            "opcode": opcode, "order": order, "parameters": parameters,
            "result": result, "effects": ["synchronization"],
        }
        output = work / f"{name}.o"
        process, raw = emit(cir, name, output)
        process.check_returncode()
        receipt = json.loads(process.stdout)
        if receipt["entry_symbol"] != name or receipt["cir_sha256"] != sha256(raw).hexdigest():
            raise RuntimeError("atomic emission receipt differs")

        original = output.read_bytes()
        for patch, diagnostic in (
            ({"effects": []}, b"synchronization effect"),
            ({"order": "relaxed"}, b"memory order"),
            ({"order": []}, b"memory order"),
            ({"parameters": ["u64"]}, b"signature"),
            ({"address": 4096}, b"unexpected atomic CIR fields"),
        ):
            process, _ = emit({**cir, **patch}, name, output)
            if process.returncode == 0 or diagnostic not in process.stderr or output.read_bytes() != original:
                raise RuntimeError(f"atomic CIR invalid case mishandled: {patch!r}: {process.stderr!r}")


if __name__ == "__main__":
    main()
