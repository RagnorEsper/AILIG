"""Native composition gate: a real blocker returns 1, tool errors do not.
--supported-only checks promoted cases without concealing regressions.
"""
import argparse
import copy
from pathlib import Path
import subprocess
import signal
import tempfile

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


def exercise_paths(reader):
    """Execute code emitted by the native reader, not the Python oracle."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name in ("borrowed_cfg", "borrowed_swap", "two_borrows", "borrowed_branch", "borrowed_join", "borrowed_repeat"):
            source = ROOT / f"tools/bootstrap/fixtures/gaps/{name}.ailig"
            result = run(reader, "--asm", source.read_bytes())
            if result.returncode:
                raise AssertionError(name)
            (root / f"{name}.s").write_bytes(result.stdout.replace(b"ailig_entry", name.encode()))
        (root / "test.c").write_text(r"""
#include <stdint.h>
extern uint64_t borrowed_cfg(uint64_t *,uint64_t);
extern uint64_t borrowed_swap(uint64_t *,uint64_t *);
extern uint64_t two_borrows(uint64_t *,uint64_t *);
extern uint64_t borrowed_branch(uint64_t *,uint64_t);
extern uint64_t borrowed_join(uint64_t *,uint64_t *);
extern uint64_t borrowed_repeat(uint64_t *,uint64_t);
int main(int argc,char **argv) {
    uint64_t a=UINT64_MAX,b=71;
    if (argc>1) {
        switch (*argv[1]) {
        case 'a': two_borrows(&a,&a); break;
        case 'b': borrowed_swap(&a,&a); break;
        case 'c': borrowed_cfg(0,1); break;
        case 'd': two_borrows(&a,(uint64_t *)((char *)&b+1)); break;
        case 'e': borrowed_join(&a,&a); break;
        }
        return 2;
    }
    if (borrowed_cfg(&a,2)!=1 || a!=1 || b!=71) return 1;
    if (borrowed_swap(&a,&b)!=1 || a!=1 || b!=1) return 2;
    b=UINT64_MAX;
    if (two_borrows(&a,&b)!=UINT64_MAX || a!=UINT64_MAX || b!=UINT64_MAX) return 3;
    if (borrowed_branch(&a,17)!=17 || a!=17 || borrowed_branch(&a,17)!=17 || a!=17) return 4;
    a=3; b=17;
    if (borrowed_join(&a,&b)!=3 || a!=3 || b!=3) return 5;
    a=UINT64_MAX; b=0;
    if (borrowed_join(&a,&b)!=0 || a!=0 || b!=0) return 6;
    a=UINT64_MAX;
    if (borrowed_repeat(&a,2)!=5 || a!=5) return 7;
    return 0;
}
""")
        subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", "-o", root / "test",
                        root / "test.c", *root.glob("*.s")], check=True)
        subprocess.run([root / "test"], check=True)
        for arg in "abcde":
            if subprocess.run([root / "test", arg], capture_output=True).returncode != -signal.SIGILL:
                raise AssertionError(f"borrowed path trap {arg} did not fire")
    print("PASS: native execution, wraparound, conditional branches, merged origins, fixed unrolled iteration and five terminal traps")


def check(reader, supported_only=False):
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
    supported = {"borrowed_cfg", "two_borrows", "cell_copy", "borrowed_swap", "borrowed_branch", "borrowed_join", "borrowed_repeat", "cell_replace"}
    fixtures = [*sorted((ROOT / "tools/bootstrap/fixtures/gaps").glob("*.ailig")),
                ROOT / "bootstrap/storage/cell_copy.ailig", ROOT / "bootstrap/storage/cell_replace.ailig"]
    for source in fixtures:
        if supported_only and source.stem not in supported:
            continue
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
            if source.stem in supported:
                raise AssertionError(f"supported composition regressed: {source.stem}")
            blocked = True
    source = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_join.ailig").read_text()
    for opcode in ("eq", "le", "gt", "ge"):
        text = source.replace("u64.lt", "u64."+opcode)
        raw = canonical_bytes(g_memory_0_4.compile(text))
        for mode, data, expected in (("--validate",text.encode(),b"ok\n"), ("--cir",text.encode(),raw),
                                      ("--check-cir",raw,b"ok\n"), ("--asm",text.encode(),assembly(raw)),
                                      ("--asm-cir",raw,assembly(raw))):
            result=run(reader,mode,data)
            if result.returncode or result.stdout!=expected:
                raise AssertionError(f"comparator {opcode} {mode}")
    print("PASS: all five unsigned comparators")
    # Backward lexical edges are legal, cycles and unreachable blocks are not.
    for kind in ("cycle", "unreachable", "duplicate_target", "mistyped_condition"):
        invalid = g_memory_0_4.compile(source)
        body = invalid["bodies"][0]
        blocks = {b["name"]:b for b in body["blocks"]}
        if kind == "cycle":
            blocks["pathb"]["terminator"]["target"] = "pathb"
        elif kind == "unreachable":
            blocks["entry"]["terminator"]["false_target"] = "merge"
        elif kind == "duplicate_target":
            blocks["entry"]["terminator"]["false_target"] = "patha"
        else:
            blocks["entry"]["terminator"]["condition"]["source"] = "l:value"
        body["body_sha256"] = canonical_hash({k:v for k,v in body.items() if k!="body_sha256"})
        invalid["memory_module_sha256"] = canonical_hash({k:v for k,v in invalid.items() if k!="memory_module_sha256"})
        try:
            memory_cir_0_4.validate(invalid)
        except ValidationError:
            pass
        else:
            raise AssertionError(f"hosted oracle accepted {kind}")
        for mode in ("--check-cir","--asm-cir"):
            if run(reader,mode,canonical_bytes(invalid)).returncode!=1:
                raise AssertionError(f"native accepted re-signed {kind}")
    print("PASS: acyclic contract, reachability, distinct branch targets and bool condition")
    # Check the explicit eight-block capacity with a genuine seven-edge chain.
    example = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_cfg.ailig").read_text()
    entry_jump = example[example.index("jump "):example.index("block work")]
    header = 'block {name} = [{"name":"cell","type":"ref"},{"name":"delta","type":"u64"}]\n'
    for extra in (6, 7):
        names = [f"path{i}" for i in range(extra)] + ["work"]
        chain = entry_jump.replace('"target":"work"', f'"target":"{names[0]}"')
        for name, target in zip(names, names[1:]):
            chain += header.replace("{name}", name) + entry_jump.replace('"target":"work"', f'"target":"{target}"')
        data = example.replace(entry_jump, chain).encode()
        raw = canonical_bytes(g_memory_0_4.compile(data.decode()))
        expected = 0 if extra == 6 else 1
        for mode, value in (("--validate",data), ("--cir",data), ("--check-cir",raw),
                            ("--asm",data), ("--asm-cir",raw)):
            result = run(reader, mode, value)
            if result.returncode != expected:
                raise AssertionError(f"borrowed path capacity ({extra+2}, {mode})")
            if expected == 0 and mode == "--cir" and result.stdout != raw:
                raise AssertionError("eight-block CIR differs")
            if expected == 0 and mode.startswith("--asm") and result.stdout != assembly(raw):
                raise AssertionError("eight-block assembly differs")
    print("PASS: eight-block chain and nine-block capacity rejection")

    # Duplicate a live reference on a CFG edge; re-sign all affected identities.
    valid = g_memory_0_4.compile((ROOT / "tools/bootstrap/fixtures/gaps/borrowed_swap.ailig").read_text())
    body = valid["bodies"][0]
    body["blocks"][0]["terminator"]["arguments"][1] = copy.deepcopy(
        body["blocks"][0]["terminator"]["arguments"][0])
    body["body_sha256"] = canonical_hash({k:v for k,v in body.items() if k!="body_sha256"})
    valid["memory_module_sha256"] = canonical_hash({k:v for k,v in valid.items() if k!="memory_module_sha256"})
    for mode in ("--check-cir", "--asm-cir"):
        if run(reader, mode, canonical_bytes(valid)).returncode != 1:
            raise AssertionError("duplicate unique reference accepted on edge")
    print("PASS: duplicate loan rejected with re-signed identities")
    exercise_paths(reader)
    return int(blocked)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reader", type=Path)
    p.add_argument("--supported-only", action="store_true", help="require all promoted composition cases")
    args = p.parse_args()
    raise SystemExit(check(args.reader.resolve(), args.supported_only))
