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
        for name in ("borrowed_cfg", "borrowed_swap", "two_borrows", "borrowed_branch", "borrowed_join", "borrowed_repeat", "borrowed_call", "borrowed_chain", "borrowed_load", "borrowed_return", "borrowed_select", "borrowed_distinct", "borrowed_const", "borrowed_scratch", "borrowed_owned", "borrowed_owned_call", "borrowed_owned_branch"):
            source = ROOT / f"tools/bootstrap/fixtures/gaps/{name}.ailig"
            result = run(reader, "--asm", source.read_bytes())
            if result.returncode:
                raise AssertionError(name)
            (root / f"{name}.s").write_bytes(result.stdout.replace(b"ailig_entry", name.encode()))
        for name in ("cell_start", "cell_mark"):
            result = run(reader, "--asm", (ROOT / f"bootstrap/storage/{name}.ailig").read_bytes())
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
extern uint64_t borrowed_call(uint64_t *,uint64_t);
extern uint64_t borrowed_chain(uint64_t *,uint64_t *);
extern uint64_t borrowed_load(uint64_t *,uint64_t);
extern uint64_t cell_start(uint64_t *,uint64_t *,uint64_t);
extern uint64_t cell_mark(uint64_t *,uint64_t *,uint64_t);
extern uint64_t borrowed_return(uint64_t *,uint64_t);
extern uint64_t borrowed_select(uint64_t *,uint64_t *,uint64_t);
extern uint64_t borrowed_distinct(uint64_t *,uint64_t *);
extern uint64_t borrowed_const(uint64_t *,uint64_t);
extern uint64_t borrowed_scratch(uint64_t *,uint64_t *,uint64_t);
extern uint64_t borrowed_owned(uint64_t *,uint64_t);
extern uint64_t borrowed_owned_call(uint64_t *,uint64_t);
extern uint64_t borrowed_owned_branch(uint64_t *,uint64_t);
int main(int argc,char **argv) {
    uint64_t a=UINT64_MAX,b=71;
    if (argc>1) {
        switch (*argv[1]) {
        case 'a': two_borrows(&a,&a); break;
        case 'b': borrowed_swap(&a,&a); break;
        case 'c': borrowed_cfg(0,1); break;
        case 'd': two_borrows(&a,(uint64_t *)((char *)&b+1)); break;
        case 'e': borrowed_join(&a,&a); break;
        case 'f': borrowed_chain(&a,&a); break;
        case 'g': cell_start(&a,&a,1); break;
        case 'h': cell_start(&a,0,1); break;
        case 'i': cell_mark(&a,&a,1); break;
        case 'j': borrowed_select(&a,&a,1); break;
        case 'k': borrowed_return(0,1); break;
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
    a=UINT64_MAX; b=2;
    if (borrowed_call(&a,2)!=1 || a!=1) return 8;
    if (borrowed_chain(&a,&b)!=3 || a!=3 || b!=2) return 9;
    if (borrowed_load(&a,0)!=3 || a!=3) return 10;
    if (cell_start(&a,&b,UINT64_MAX)!=UINT64_MAX || a!=UINT64_MAX || b!=UINT64_MAX) return 11;
    a=19; b=23;
    if (borrowed_return(&a,7)!=19 || a!=19) return 12;
    if (borrowed_distinct(&a,&b)!=42 || a!=19 || b!=23) return 13;
    if (borrowed_select(&a,&b,0)!=23 || a!=19 || b!=0) return 14;
    if (borrowed_select(&a,&b,7)!=19 || a!=7 || b!=0) return 15;
    if (borrowed_const(&b,0)!=UINT64_MAX || b!=0) return 16;
    b=UINT64_MAX;
    if (cell_mark(&a,&b,7)!=UINT64_MAX || a!=7 || b!=UINT64_MAX) return 17;
    if (cell_mark(&a,&b,8)!=0 || a!=8 || b!=0) return 18;
    if (cell_mark(&a,&b,8)!=0 || a!=8 || b!=0) return 19;
    if (borrowed_scratch(&a,&b,51)!=51 || a!=51 || b!=51) return 20;
    if (borrowed_owned(&a,UINT64_MAX)!=UINT64_MAX || a!=UINT64_MAX) return 21;
    if (borrowed_owned_call(&a,0)!=0 || a!=0) return 22;
    if (borrowed_owned_branch(&a,19)!=19 || a!=19) return 23;
    if (borrowed_owned_branch(&a,2)!=19 || a!=19) return 24;
    return 0;
}
""")
        subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", "-o", root / "test",
                        root / "test.c", *root.glob("*.s")], check=True)
        subprocess.run([root / "test"], check=True)
        for arg in "abcdefghijk":
            if subprocess.run([root / "test", arg], capture_output=True).returncode != -signal.SIGILL:
                raise AssertionError(f"borrowed path trap {arg} did not fire")
    print("PASS: native execution, wraparound, conditional branches, merged origins, fixed unrolled iteration, nested reference returns, conditional counting and eleven terminal traps")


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
    supported = {"borrowed_heap", "borrowed_heap_multi", "borrowed_heap_branch", "byte_span", "borrowed_cfg", "two_borrows", "cell_copy", "borrowed_swap", "borrowed_branch", "borrowed_join", "borrowed_repeat", "cell_replace", "borrowed_call", "borrowed_chain", "borrowed_load", "cell_start", "borrowed_return", "borrowed_select", "borrowed_distinct", "borrowed_const", "borrowed_scratch", "cell_mark", "borrowed_owned", "borrowed_owned_call", "borrowed_owned_branch"}
    fixtures = [*sorted((ROOT / "tools/bootstrap/fixtures/gaps").glob("*.ailig")),
                ROOT / "bootstrap/storage/cell_copy.ailig", ROOT / "bootstrap/storage/cell_replace.ailig", ROOT / "bootstrap/storage/cell_start.ailig", ROOT / "bootstrap/storage/cell_mark.ailig"]
    for source in fixtures:
        # Cycles are deliberately invalid under the frozen memory schema.
        if source.stem == "borrowed_cycle":
            data = source.read_bytes()
            try:
                g_memory_0_4.compile(data.decode())
            except ValidationError as exc:
                if "block graph must be acyclic" not in str(exc):
                    raise
            else:
                raise AssertionError("cyclic fixture accepted by reference")
            for mode in ("--validate", "--cir", "--asm"):
                rejected = run(reader, mode, data)
                if rejected.returncode != 1 or (mode != "--validate" and rejected.stdout):
                    raise AssertionError(f"cyclic fixture not rejected cleanly: {mode}")
            print("PASS: borrowed_cycle rejected by reference and three source modes")
            continue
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
    # Check the dynamic graph beyond the former mask boundary and real frame bound.
    example = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_cfg.ailig").read_text()
    entry_jump = example[example.index("jump "):example.index("block work")]
    header = 'block {name} = [{"name":"cell","type":"ref"},{"name":"delta","type":"u64"}]\n'
    for extra in (6, 7, 29, 30, 62, 126, 251, 252, 254):
        names = [f"path{i:03d}" for i in range(extra)] + ["work"]
        chain = entry_jump.replace('"target":"work"', f'"target":"{names[0]}"')
        for name, target in zip(names, names[1:]):
            chain += header.replace("{name}", name) + entry_jump.replace('"target":"work"', f'"target":"{target}"')
        data = example.replace(entry_jump, chain).encode()
        compiled = g_memory_0_4.compile(data.decode())
        raw = canonical_bytes(compiled)
        expected = 0 if sum(len(b["parameters"])+len(b["operations"]) for b in compiled["bodies"][0]["blocks"]) <= 510 else 1
        for mode, value in (("--validate",data), ("--cir",data), ("--check-cir",raw),
                            ("--asm",data), ("--asm-cir",raw)):
            result = run(reader, mode, value)
            if result.returncode != expected:
                raise AssertionError(f"borrowed path capacity ({extra+2}, {mode})")
            if expected == 0 and mode == "--cir" and result.stdout != raw:
                raise AssertionError("borrowed path CIR differs")
            if expected == 0 and mode.startswith("--asm") and result.stdout != assembly(raw):
                raise AssertionError("borrowed path assembly differs")
        if expected:
            try:
                assembly(raw)
            except ValueError:
                pass
            else:
                raise AssertionError("reference backend accepted oversized frame")
    print("PASS: 8/9/31/32/64/128-block chains and exact frame-bound rejection")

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
    # Calls are canonical, and a caller cannot duplicate a loan in a callee.
    call_source = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_chain.ailig").read_text()
    for kind in ("unknown", "recursive", "duplicate", "wrongtype", "move"):
        invalid = g_memory_0_4.compile(call_source)
        by_name = {b["function"]: b for b in invalid["bodies"]}
        op = by_name["main"]["blocks"][0]["operations"][0]
        if kind == "unknown":
            op["callee"] = "missing"
        elif kind == "recursive":
            by_name["relay"]["blocks"][0]["operations"][1]["callee"] = "main"
            # Match the recursive target signature so the graph, not merely types, rejects it.
            recursive = by_name["relay"]["blocks"][0]["operations"][1]
            recursive["inputs"][1] = copy.deepcopy(op["inputs"][1])
        elif kind == "duplicate":
            op["inputs"][1]["source"] = op["inputs"][0]["source"]
        elif kind == "wrongtype":
            op["inputs"][1]["type_sha256"] = next(t["type_sha256"] for t in invalid["interface"]["types"]
                                                   if t["type"] == {"kind":"primitive","name":"u64"})
        else:
            op["ownership"] = "move"
        for body in invalid["bodies"]:
            body["body_sha256"] = canonical_hash({k:v for k,v in body.items() if k!="body_sha256"})
        invalid["memory_module_sha256"] = canonical_hash({k:v for k,v in invalid.items() if k!="memory_module_sha256"})
        raw = canonical_bytes(invalid)
        for mode in ("--check-cir", "--asm-cir"):
            if run(reader, mode, raw).returncode != 1:
                raise AssertionError(f"native accepted re-signed call {kind}")
        # The bounded native borrow-only ABI is deliberately narrower than hosted CIR.
        try:
            assembly(raw)
        except (ValueError, ValidationError):
            pass
        else:
            raise AssertionError(f"reference backend accepted call {kind}")
    print("PASS: re-signed unknown, recursive, duplicate-loan, mistyped and move calls rejected")
    # Every function participates in a genuine dependency chain, not
    # merely a larger set of unused private declarations.
    prologue=call_source[:call_source.index("fn helper = ")]
    helper=call_source[call_source.index("fn helper = "):call_source.index("fn main = ")]
    template=call_source[call_source.index("fn write = "):]
    for count in (5, 31, 32, 63, 64, 65):
        pieces=[prologue+helper.replace("fn helper = ", "fn f000 = ", 1)]
        for i in range(1,count-1):
            pieces.append(template.replace("fn write = ",f"fn f{i:03d} = ",1)
                          .replace('"callee":"helper"',f'"callee":"f{i-1:03d}"'))
        pieces.append(template.replace("fn write = ","fn main = ",1)
                      .replace('"export":false','"export":true',1)
                      .replace('"callee":"helper"',f'"callee":"f{count-2:03d}"'))
        data="".join(pieces).encode()
        if count == 65:
            try:
                g_memory_0_4.compile(data.decode())
            except ValidationError:
                pass
            else:
                raise AssertionError("schema unexpectedly admitted 65 declarations")
            for mode in ("--validate","--cir","--asm"):
                if run(reader,mode,data).returncode!=1:
                    raise AssertionError("native accepted 65 declarations beyond schema")
            continue
        raw = canonical_bytes(g_memory_0_4.compile(data.decode()))
        expected = 0
        for mode, value in (("--validate",data), ("--cir",data), ("--check-cir",raw),
                            ("--asm",data), ("--asm-cir",raw)):
            result=run(reader,mode,value)
            if result.returncode!=expected:
                raise AssertionError(f"function capacity {count} ({mode})")
            if expected==0 and mode=="--cir" and result.stdout!=raw:
                raise AssertionError(f"function capacity {count} CIR differs")
            if expected==0 and mode.startswith("--asm") and result.stdout!=assembly(raw):
                raise AssertionError(f"function capacity {count} assembly differs")
    print("PASS: 5/31/32/63/64-function dependency chains; schema rejects 65")

    # Distinct SSA values can still be aliases through a reference-returning callee.
    distinct = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_distinct.ailig").read_text()
    definite = distinct.replace('"arg0001","source":"param:right","type":"ref"}],"ownership":"borrow"}\nreturn',
                                '"arg0001","source":"param:left","type":"ref"}],"ownership":"borrow"}\nreturn')
    if definite == distinct:
        raise AssertionError("definite alias mutation did not apply")
    select = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_select.ailig").read_text()
    extra = ('let alias:ref = call.memory {"callee":"relay","effects":["memory"],"inputs":'
             '[{"name":"arg0000","source":"view:value","type":"ref"},'
             '{"name":"arg0001","source":"param:left","type":"ref"},'
             '{"name":"arg0002","source":"param:value","type":"u64"}],"ownership":"borrow"}\n')
    possible = select.replace('let old:u64 = ref.load',extra+'let old:u64 = ref.load',1)
    # Both inputs to a new block refer to the same actual loan despite differing SSA names.
    start = distinct.index('let result:u64 = call.memory')
    end = distinct.index('fn sum',start)
    edge = ('jump {"arguments":[{"source":"param:left","type":"ref"},'
            '{"source":"view:value","type":"ref"}],"target":"work"}\nendblock\n'
            'block work = [{"name":"left","type":"ref"},{"name":"right","type":"ref"}]\n'
            'let result:u64 = ref.load {"effects":["memory"],"inputs":[{"name":"reference",'
            '"source":"param:right","type":"ref"}]}\n'
            'return {"value":{"source":"result:value","type":"u64"}}\nendblock\nend\n')
    aliased_edge = distinct[:start]+edge+distinct[end:]
    for kind, source in (("definite call",definite), ("possible call",possible), ("edge",aliased_edge)):
        data=source.encode()
        raw=canonical_bytes(g_memory_0_4.compile(source))
        for mode,value in (("--validate",data),("--cir",data),("--check-cir",raw),("--asm",data),("--asm-cir",raw)):
            if run(reader,mode,value).returncode!=1:
                raise AssertionError(f"accepted returned-loan alias: {kind} {mode}")
        try:
            assembly(raw)
        except ValueError:
            pass
        else:
            raise AssertionError(f"reference backend accepted returned-loan alias: {kind}")
    print("PASS: definite/possible returned-loan aliases and aliased edge rejected despite canonical hashes")
    # The hosted format permits these canonical lifetime violations; the
    # freestanding backend must reject the complete module before emission.
    owned = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_owned.ailig").read_text()
    call = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_owned_call.ailig").read_text()
    release = next(line for line in call.splitlines(True) if line.startswith("let released:"))
    load = next(line for line in call.splitlines(True) if line.startswith("let result:"))
    alloc = next(line for line in call.splitlines(True) if line.startswith("let owned:"))
    escape = call.replace('let old:u64 = ref.load', alloc+'let old:u64 = ref.load',1).replace(
        'return {"value":{"source":"param:cell","type":"ref"}}',
        'return {"value":{"source":"owned:value","type":"ref"}}',1)
    lost = owned.replace(',{"source":"owned:value","type":"ref"}],"target":"work"', '],"target":"work"').replace(
        ',{"name":"owned","type":"ref"}]', ']').replace('param:owned','param:cell')
    lost = "\n".join(line for line in lost.splitlines() if not line.startswith("let released:"))+"\n"
    branch = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_owned_branch.ailig").read_text()
    pos = branch.index("jump ", branch.index("block pathb"))
    mismatch = branch[:pos]+release.replace("owned:value","param:owned")+alloc+branch[pos:].replace(
        '"source":"param:owned","type":"ref"}],"target":"work"',
        '"source":"owned:value","type":"ref"}],"target":"work"',1)
    violations = {
        "live owner at return": call.replace(release, ""),
        "use after free via call alias": call.replace(release, "").replace(load,release+load),
        "free alias": call.replace(release,release.replace("owned:value","view:value")),
        "double free": call.replace(release,release+release.replace("released:","again:")),
        "free borrowed input": call.replace(release,release.replace("owned:value","param:cell")),
        "lost owner on edge": lost,
        "incompatible owners at join": mismatch,
        "escaping local": escape,
    }
    for kind, source in violations.items():
        try:
            raw = canonical_bytes(g_memory_0_4.compile(source))
        except ValidationError as exc:
            raise AssertionError(f"lifetime mutation must remain canonical: {kind}") from exc
        for mode,value in (("--validate",source.encode()),("--cir",source.encode()),("--check-cir",raw),
                           ("--asm",source.encode()),("--asm-cir",raw)):
            if run(reader,mode,value).returncode!=1:
                raise AssertionError(f"accepted lifetime violation: {kind} {mode}")
        try:
            assembly(raw)
        except ValueError:
            pass
        else:
            raise AssertionError(f"reference backend accepted lifetime violation: {kind}")
    # Five distinct static cells fit the provenance ABI. Six do not.
    for count in (5,6):
        extra = "".join(alloc.replace("owned:",f"owned{i}:")+
                        release.replace("released:",f"released{i}:").replace("owned:value",f"owned{i}:value")
                        for i in range(count-1))
        source = call.replace(alloc,extra+alloc)
        raw = canonical_bytes(g_memory_0_4.compile(source))
        expected = 0 if count==5 else 1
        for mode,data in (("--validate",source.encode()),("--cir",source.encode()),("--check-cir",raw),
                          ("--asm",source.encode()),("--asm-cir",raw)):
            result=run(reader,mode,data)
            if result.returncode!=expected:
                raise AssertionError(f"ownership capacity {count} {mode}")
            if expected==0 and mode.startswith("--asm") and result.stdout!=assembly(raw):
                raise AssertionError("five-cell assembly differs")
        if expected:
            try:
                assembly(raw)
            except ValueError:
                pass
            else:
                raise AssertionError("reference backend accepted six cells")
    print("PASS: owned stack lifetime, eight canonical violations, five-cell capacity")
    exercise_paths(reader)
    return int(blocked)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reader", type=Path)
    p.add_argument("--supported-only", action="store_true", help="require all promoted composition cases")
    args = p.parse_args()
    raise SystemExit(check(args.reader.resolve(), args.supported_only))
