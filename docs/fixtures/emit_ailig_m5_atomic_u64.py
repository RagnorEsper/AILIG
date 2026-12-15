"""Exercise the installed CLI entry point with typed atomic CIR and negative cases."""
from hashlib import sha256
import json
from pathlib import Path
import re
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
        ("ailig_load_seq_cst", "load", "seq_cst", [cell], "u64"),
        ("ailig_store_seq_cst", "store", "seq_cst", [cell, "u64"], "unit"),
        ("ailig_exchange_seq_cst", "exchange", "seq_cst", [cell, "u64"], "u64"),
        ("ailig_compare_exchange_seq_cst", "compare-exchange", "seq_cst", [cell, "u64", "u64"], "u64"),
        ("ailig_fetch_sub_seq_cst", "fetch-sub", "seq_cst", [cell, "u64"], "u64"),
        ("ailig_fetch_and_seq_cst", "fetch-and", "seq_cst", [cell, "u64"], "u64"),
        ("ailig_fetch_or_seq_cst", "fetch-or", "seq_cst", [cell, "u64"], "u64"),
        ("ailig_fetch_xor_seq_cst", "fetch-xor", "seq_cst", [cell, "u64"], "u64"),
        ("ailig_load_relaxed", "load", "relaxed", [cell], "u64"),
        ("ailig_store_relaxed", "store", "relaxed", [cell, "u64"], "unit"),
        ("ailig_fetch_add_acq_rel", "fetch-add", "acq_rel", [cell, "u64"], "u64"),
        ("ailig_fence_release", "fence", "release", [], "unit"),
        ("ailig_fence_acquire", "fence", "acquire", [], "unit"),
        ("ailig_fence_acq_rel", "fence", "acq_rel", [], "unit"),
        ("ailig_fence_seq_cst", "fence", "seq_cst", [], "unit"),
    )
    source = work / "atomic.cir.json"
    frontend = work / "atomic.ailig"

    def invoke(path, name, output, *flags):
        return subprocess.run(
            [sys.executable, "-m", "ailig.backends.x86_64_scalar_0_1", path,
             "--target-abi", target, "--assembler", assembler, "--assembler-sha256", pin,
             "--entry-symbol", name, "--output", output, *flags],
            capture_output=True, check=False, timeout=15,
        )
    def emit(cir, name, output):
        raw = json.dumps(cir, separators=(",", ":"), sort_keys=True).encode("ascii")
        source.write_bytes(raw)
        return invoke(source, name, output), raw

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

        # Bind the instruction witness to this exact ABI symbol and object.
        disassembly = subprocess.check_output(
            ["objdump", "-d", "--disassemble=" + name, output], text=True, timeout=10)
        witnesses = {
            "load": [r"\bmov\s+\(%rdi\),%rax"],
            "store": [r"\bxchg\s+%rsi,\(%rdi\)" if order == "seq_cst" else r"\bmov\s+%rsi,\(%rdi\)"],
            "exchange": [r"\bxchg\s+%rax,\(%rdi\)"],
            "fetch-add": [r"lock\s+xadd"],
            "fetch-sub": [r"\bneg\s+%rax", r"lock\s+xadd"],
            "fence": [r"\bmfence\b"],
        }
        patterns = witnesses.get(opcode, [r"lock\s+cmpxchg"])
        if opcode == "load" and order == "seq_cst":
            patterns = [r"\bmfence\b", *patterns]
        if opcode in ("fetch-and", "fetch-or", "fetch-xor"):
            patterns = [rf"\b{opcode[6:]}\s+%rsi,%r11", *patterns, r"\bjne\b"]
        if f"<{name}>:" not in disassembly or not re.search(".*?".join(patterns), disassembly, re.S):
            raise RuntimeError(f"atomic instruction witness differs for {name}")

        original = output.read_bytes()
        text = (
            "ailig atomic 0.1\nprofile freestanding\n"
            f"signature ({', '.join(parameters)}) -> {result}\n"
            "effect synchronization\n# Preserve physical line numbers.\n"
            f"atomic {opcode} {order}\n"
        )
        frontend.write_bytes(text.encode("ascii"))
        compiled = invoke(frontend, name, output, "--source")
        compiled.check_returncode()
        evidence = json.loads(compiled.stdout)
        mapping = evidence["source_map"]
        if (output.read_bytes() != original or evidence["cir_sha256"] != receipt["cir_sha256"]
                or mapping["cir_sha256"] != receipt["cir_sha256"]
                or mapping["source_sha256"] != sha256(frontend.read_bytes()).hexdigest()
                or mapping["spans"][-1] != {"kind": "operation", "line": 6}):
            raise RuntimeError("atomic source and canonical CIR differ")

        frontend.write_bytes(text.replace(f"atomic {opcode} {order}", f"atomic {opcode} consume").encode("ascii"))
        rejected = invoke(frontend, name, output, "--source")
        if rejected.returncode == 0 or b"memory order" not in rejected.stderr or output.read_bytes() != original:
            raise RuntimeError("atomic source invalid memory order was not rejected")

        for patch, diagnostic in (
            ({"effects": []}, b"synchronization effect"),
            ({"order": "consume"}, b"memory order"),
            ({"order": []}, b"memory order"),
            ({"parameters": ["u64"]}, b"signature"),
            ({"address": 4096}, b"unexpected atomic CIR fields"),
        ):
            process, _ = emit({**cir, **patch}, name, output)
            if process.returncode == 0 or diagnostic not in process.stderr or output.read_bytes() != original:
                raise RuntimeError(f"atomic CIR invalid case mishandled: {patch!r}: {process.stderr!r}")


    operations = [
        {"opcode": "store", "order": "release", "value": "argument"},
        {"opcode": "fence", "order": "seq_cst"},
        {"opcode": "load", "order": "acquire"},
        {"opcode": "u64.add.wrapping", "value": "argument"},
        {"opcode": "store", "order": "release", "value": "previous"},
        {"opcode": "fetch-add", "order": "seq_cst", "value": "previous"},
    ]
    seq = {
        "schema": "ailig.atomic-u64-sequence-cir/0.1", "profile": "freestanding",
        "parameters": [cell, "u64"], "result": "u64",
        "effects": ["synchronization"], "operations": operations,
    }
    name = "ailig_atomic_sequence"
    output = work / f"{name}.o"
    process, _ = emit(seq, name, output)
    process.check_returncode()
    original = output.read_bytes()
    expected = json.loads(process.stdout)
    header = (
        "ailig atomic sequence 0.1\nprofile freestanding\n"
        "signature (atomic-cell-u64-wb, u64) -> u64\neffect synchronization\n"
    )
    source_ops = (
        "atomic store release argument\n# The following barrier must retain line 7.\n"
        "atomic fence seq_cst\natomic load acquire\nscalar u64.add.wrapping argument\n"
        "atomic store release previous\natomic fetch-add seq_cst previous\n"
    )
    frontend.write_text(header + source_ops, encoding="ascii")
    compiled = invoke(frontend, name, output, "--source")
    compiled.check_returncode()
    evidence = json.loads(compiled.stdout)
    if (output.read_bytes() != original or evidence["cir_sha256"] != expected["cir_sha256"]
            or [span["line"] for span in evidence["source_map"]["spans"] if span["kind"] == "operation"]
            != [5, 7, 8, 9, 10, 11]):
        raise RuntimeError("atomic sequence source and canonical CIR differ")

    for invalid_source, diagnostic in (
        ("atomic fetch-add seq_cst previous\n", b"available previous result"),
        ("scalar u64.add.wrapping argument\n", b"scalar operation requires a previous result"),
        ("atomic load acquire\nscalar u64.add.checked argument\n", b"invalid atomic sequence operation"),
        ("atomic load acquire\n" * 65, b"count exceeds"),
        ("atomic load\n", b"malformed atomic operation on line 5"),
    ):
        frontend.write_text(header + invalid_source, encoding="ascii")
        rejected = invoke(frontend, name, output, "--source")
        if rejected.returncode == 0 or diagnostic not in rejected.stderr or output.read_bytes() != original:
            raise RuntimeError("invalid atomic sequence source was mishandled")

    for invalid, diagnostic in (
        ([operations[-1]], b"available previous result"),
        (operations[:2], b"requires a u64 result"),
        ([{**operations[1], "value": "argument"}], b"unexpected atomic sequence operands"),
    ):
        process, _ = emit({**seq, "operations": invalid}, name, output)
        if process.returncode == 0 or diagnostic not in process.stderr or output.read_bytes() != original:
            raise RuntimeError(f"invalid atomic sequence was accepted: {invalid!r}")


    cas = {
        **seq,
        "operations": [
            {"opcode": "load", "order": "acquire"},
            {"opcode": "compare-exchange", "order": "seq_cst", "expected": "previous", "value": "argument"},
        ],
    }
    name = "ailig_cas_sequence"
    output = work / f"{name}.o"
    process, _ = emit(cas, name, output)
    process.check_returncode()
    original = output.read_bytes()
    frontend.write_text(
        header + "atomic load acquire\natomic compare-exchange seq_cst previous argument\n",
        encoding="ascii",
    )
    compiled = invoke(frontend, name, output, "--source")
    compiled.check_returncode()
    if output.read_bytes() != original or json.loads(compiled.stdout)["cir_sha256"] != json.loads(process.stdout)["cir_sha256"]:
        raise RuntimeError("compare-exchange sequence source and CIR differ")
    frontend.write_text(header + "atomic compare-exchange seq_cst previous argument\n", encoding="ascii")
    rejected = invoke(frontend, name, output, "--source")
    if rejected.returncode == 0 or b"available previous result" not in rejected.stderr or output.read_bytes() != original:
        raise RuntimeError("compare-exchange used an unavailable expected value")


    pair_ops = [
        {"opcode": "store", "order": "release", "value": "argument", "cell": 0},
        {"opcode": "load", "order": "acquire", "cell": 0},
        {"opcode": "store", "order": "release", "value": "previous", "cell": 1},
    ]
    pair = {**seq, "parameters": [cell, cell, "u64"], "operations": pair_ops}
    name = "ailig_publish_pair"
    output = work / f"{name}.o"
    process, _ = emit(pair, name, output)
    process.check_returncode()
    original = output.read_bytes()
    frontend.write_text(
        header.replace("(atomic-cell-u64-wb, u64)", "(atomic-cell-u64-wb, atomic-cell-u64-wb, u64)")
        + "atomic store release argument cell0\natomic load acquire cell0\n"
        + "atomic store release previous cell1\n",
        encoding="ascii",
    )
    compiled = invoke(frontend, name, output, "--source")
    compiled.check_returncode()
    if output.read_bytes() != original or json.loads(compiled.stdout)["cir_sha256"] != json.loads(process.stdout)["cir_sha256"]:
        raise RuntimeError("two-cell sequence source and CIR differ")

    for operation, diagnostic in (
        ({"opcode": "load", "order": "acquire"}, b"requires cell 0 or 1"),
        ({**pair_ops[1], "cell": 2}, b"requires cell 0 or 1"),
        ({**pair_ops[1], "cell": True}, b"requires cell 0 or 1"),
        ({"opcode": "fence", "order": "seq_cst", "cell": 0}, b"unexpected atomic sequence operands"),
    ):
        rejected, _ = emit({**pair, "operations": [operation]}, name, output)
        if rejected.returncode == 0 or diagnostic not in rejected.stderr or output.read_bytes() != original:
            raise RuntimeError("invalid two-cell selection was mishandled")


    guarded_name = "ailig_publish_pair_guarded"
    guarded = invoke(frontend, guarded_name, work / f"{guarded_name}.o", "--source", "--terminal-traps")
    guarded.check_returncode()
    if json.loads(guarded.stdout)["terminal_traps"] is not True:
        raise RuntimeError("guarded emission did not record terminal traps")


    name = "ailig_fetch_mask_sequence"
    output = work / f"{name}.o"
    mask_operations = [
        {"opcode": "fetch-or", "order": "seq_cst", "value": "argument"},
        {"opcode": "fetch-xor", "order": "seq_cst", "value": "previous"},
    ]
    native, _ = emit({**seq, "operations": mask_operations}, name, output)
    native.check_returncode()
    original = output.read_bytes()
    frontend.write_text(
        header + "atomic fetch-or seq_cst argument\natomic fetch-xor seq_cst previous\n",
        encoding="ascii",
    )
    compiled = invoke(frontend, name, output, "--source")
    compiled.check_returncode()
    if (output.read_bytes() != original
            or json.loads(compiled.stdout)["cir_sha256"] != json.loads(native.stdout)["cir_sha256"]):
        raise RuntimeError("atomic bitwise sequence source and CIR differ")


    by_opcode = {opcode: (parameters, result) for _, opcode, _, parameters, result in functions}
    for opcode, order in (("load", "release"), ("store", "acquire"),
                          ("fence", "relaxed"), ("compare-exchange", "acq_rel")):
        parameters, result = by_opcode[opcode]
        illegal = {
            "schema": "ailig.atomic-u64-cir/0.1", "profile": "freestanding",
            "opcode": opcode, "order": order, "parameters": parameters,
            "result": result, "effects": ["synchronization"],
        }
        process, _ = emit(illegal, name, output)
        if process.returncode == 0 or b"memory order" not in process.stderr or output.read_bytes() != original:
            raise RuntimeError(f"invalid order was accepted for {opcode}: {order}")


    cas_rule = {
        "schema": "ailig.atomic-u64-cir/0.1", "profile": "freestanding",
        "opcode": "compare-exchange", "order": "acq_rel", "failure_order": "acquire",
        "parameters": [cell, "u64", "u64"], "result": "u64", "effects": ["synchronization"],
    }
    name = "ailig_cas_acq_rel"
    output = work / f"{name}.o"
    result, _ = emit(cas_rule, name, output)
    result.check_returncode()
    original = output.read_bytes()
    frontend.write_text(
        "ailig atomic 0.1\nprofile freestanding\n"
        f"signature ({cell}, u64, u64) -> u64\neffect synchronization\n"
        "atomic compare-exchange acq_rel failure=acquire\n",
        encoding="ascii",
    )
    from_source = invoke(frontend, name, output, "--source")
    from_source.check_returncode()
    if (output.read_bytes() != original
            or json.loads(from_source.stdout)["cir_sha256"] != json.loads(result.stdout)["cir_sha256"]):
        raise RuntimeError("explicit compare-exchange orders differ between source and CIR")
    valid_pairs = {
        ("relaxed", "relaxed"), ("release", "relaxed"),
        ("acquire", "relaxed"), ("acquire", "acquire"),
        ("acq_rel", "relaxed"), ("acq_rel", "acquire"),
        ("seq_cst", "relaxed"), ("seq_cst", "acquire"), ("seq_cst", "seq_cst"),
    }
    orders = ("relaxed", "acquire", "release", "acq_rel", "seq_cst")
    for success in orders:
        for failure in orders:
            result, _ = emit({**cas_rule, "order": success, "failure_order": failure}, name, output)
            if (success, failure) in valid_pairs:
                result.check_returncode()
            elif result.returncode == 0 or b"failure memory order" not in result.stderr:
                raise RuntimeError(f"invalid compare-exchange order: {success}/{failure}")
            if output.read_bytes() != original:
                raise RuntimeError(f"unexpected compare-exchange object: {success}/{failure}")
    result, _ = emit({**cas_rule, "failure_order": []}, name, output)
    if result.returncode == 0 or b"failure memory order" not in result.stderr or output.read_bytes() != original:
        raise RuntimeError("invalid compare-exchange failure order accepted")

    name = "ailig_cas_sequence_acq_rel"
    output = work / f"{name}.o"
    frontend.write_text(
        header + "atomic load acquire\natomic compare-exchange acq_rel previous argument failure=acquire\n",
        encoding="ascii",
    )
    invoke(frontend, name, output, "--source").check_returncode()


if __name__ == "__main__":
    main()
