"""Closed x86-64 platform intrinsics, deterministic model and ELF lowering."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from ailig.device_memory_0_4 import _fields, _uint
from ailig.validator import canonical_bytes, canonical_hash

TARGET = "x86_64-unknown-none+nx+clflush"
EFFECTS = ["memory", "memory.unsafe", "synchronization"]
SAVED = ("rbx", "rbp", "r12", "r13", "r14", "r15", "rsp")
GPRS = ("rax", "rcx", "rdx", "rsi", "rdi", "r8", "r9", "r10", "r11") + SAVED[:-1]


def catalog():
    table = {}

    def add(name, grant, args, result, code, terminal=False):
        signature = dict(name=name, capability=grant, inputs=args.split(), output=result)
        table[name] = signature, code + ("" if terminal else "\nret")

    for bits, suffix, src, dst in [(8,"b","sil","al"), (16,"w","si","ax"),
                                   (32,"l","esi","eax"), (64,"q","rsi","rax")]:
        typ = f"u{bits}"
        for space in ("mmio", "volatile"):
            fence = "mfence\n" if space == "mmio" else ""
            ptr = f"{space}{bits}"
            add(ptr+"_read", space, ptr, typ,
                f"xor %eax,%eax\n{fence}mov{suffix} (%rdi),%{dst}\n{fence}")
            add(ptr+"_write", space, ptr+" "+typ, "void",
                f"{fence}mov{suffix} %{src},(%rdi)\n{fence}")
        if bits < 64:
            add(f"in{bits}", "port", "", typ, f"xor %eax,%eax\nin{suffix} $0x80,%{dst}")
            add(f"out{bits}", "port", typ, "void", f"mov %edi,%eax\nout{suffix} %{dst},$0x80")
    add("publish", "dma", "descriptor bus64 u32 u32", "void",
        "mov %rsi,(%rdi)\nmov %edx,8(%rdi)\nmov %ecx,12(%rdi)\nmfence\nmovq $1,16(%rdi)\nmfence")
    add("status", "dma", "descriptor", "u64", "mov 16(%rdi),%rax\nlfence")
    add("flush", "cache", "line64", "void", "mfence\nclflush (%rdi)\nmfence")
    for mode, flags in (("none",0), ("r",1<<63|1), ("rw",1<<63|3), ("rx",1)):
        for user in ([False, True] if flags else [False]):
            code = "xor %eax,%eax"
            if flags:
                code = f"movabs ${flags | (4 if user else 0)},%rax\nor %rdx,%rax"
            add("pte_"+mode+("_user" if user else ""), "mmu",
                "leaf page" + (" frame" if flags else ""), "void",
                code+"\nmov %rax,(%rdi)\nmfence\ninvlpg (%rsi)")
    add("fault_address", "mmu", "", "u64", "mov %cr2,%rax")
    add("root", "mmu", "", "root", "mov %cr3,%rax")
    add("activate", "mmu", "root", "void", "mov %rdi,%cr3")
    add("mask", "irq", "", "u64", "pushfq\ncli\npop %rax")
    add("enable", "irq", "", "void", "sti")
    add("breakpoint", "trap", "", "void", "int3")
    save = [f"mov %{r},{8*i}(%rdi)" for i,r in enumerate(SAVED)]
    restore = [f"mov {8*i}(%rsi),%{r}" for i,r in enumerate(SAVED)]
    add("switch", "context", "old_context new_context", "void",
        "\n".join(save+["mov %cr3,%rax","mov %rax,56(%rdi)",
                         "mov 56(%rsi),%rax","mov %rax,%cr3"]+restore))
    # Interrupt gates entering from CPL3. Error code is already on stack for #PF.
    for vector in (3, 14, 32):
        pushes = ([] if vector == 14 else ["pushq $0"]) + [f"pushq ${vector}"]
        pushes += [f"push %{r}" for r in GPRS]
        add(f"entry{vector}", "trap", "gate"+str(vector), "handler",
            "\n".join(pushes+["cld","mov %rsp,%rdi","call *%gs:0","ud2"]), True)
    add("resume", "trap", "saved_frame", "never",
        "\n".join(["mov %rdi,%rsp"]+[f"pop %{r}" for r in reversed(GPRS)]+
                  ["add $16,%rsp","iretq"]), True)
    return table


def validate(program, grants):
    _fields(program, ("schema","target","profile","effects","intrinsics","steps"))
    items, steps = program["intrinsics"], program["steps"]
    table = catalog()
    if (program["schema"] != "ailig.platform/0.1" or program["target"] != TARGET
            or program["profile"] != "freestanding" or program["effects"] != EFFECTS
            or type(items) is not list or not 1 <= len(items) <= len(table)
            or type(steps) is not list or len(steps) > 4096):
        raise ValueError("invalid platform contract")
    chosen = {}
    for item in items:
        name = item.get("name") if type(item) is dict else None
        if (type(name) is not str or name not in table or name in chosen
                or item != table[name][0] or item["capability"] not in grants):
            raise ValueError("unavailable intrinsic or signature")
        chosen[name] = table[name][1]
    return chosen


def simulate(program, grants):
    chosen = validate(program, grants)
    active, serial, user, enabled = 0, 0, False, False
    frames, ports, trace = {}, {}, []
    pages, memory = [{}, {}], [{}, {}]
    regs = [dict(rax=0, rip=4096, rsp=32768) for _ in range(2)]
    for step in program["steps"]:
        _fields(step, ("op","arg"))
        op, arg = step["op"], _uint(step["arg"], 64)
        if type(op) is not str or op not in chosen:
            raise ValueError("undeclared intrinsic")
        event = dict(step)
        if op.startswith("pte_") and not user:
            vpn, frame = divmod(_uint(arg, 12), 16)
            if op == "pte_none":
                if frame or vpn not in pages[active]:
                    raise ValueError("invalid unmap")
                del pages[active][vpn]
            else:
                if any(v != vpn and entry[0] == frame for v, entry in pages[active].items()):
                    raise ValueError("aliased frame")
                pages[active][vpn] = frame, op
            event.update(invlpg=vpn*4096)
        elif op in ("volatile8_read", "volatile8_write"):
            address, byte = divmod(_uint(arg, 28), 256)
            vpn, offset = divmod(address, 4096)
            entry = pages[active].get(vpn)
            if not entry or (user and not entry[1].endswith("_user")):
                raise ValueError("inaccessible page")
            key = entry[0]*4096 + offset
            if op == "volatile8_write":
                if not entry[1].startswith("pte_rw"):
                    raise ValueError("read-only page")
                memory[active][key] = byte
            elif byte:
                raise ValueError("read takes no value")
            event["value"] = memory[active].get(key, 0)
        elif op == "enable" and not user and not arg:
            enabled = True
        elif op == "mask" and not user and not arg:
            event["flags"] = 2 | (512 if enabled else 0)
            enabled = False
        elif op == "switch" and not user and not enabled and arg in (0,1) and arg != active:
            active = arg
            event.update(cr3=(active+1)*4096, tlb="flushed")
        elif op == "resume" and not user and not enabled:
            if active in frames:
                token, saved, flags = frames.pop(active)
                if token != arg:
                    raise ValueError("foreign or stale frame")
                regs[active], enabled = saved, bool(flags & 512)
            elif arg == 0 and not regs[active].get("started"):
                regs[active].update(started=True)
                enabled = True
            else:
                raise ValueError("missing frame")
            user = True
        elif op in ("entry32","entry14","entry3") and user:
            if (op == "entry32" and not enabled) or (arg if op != "entry14" else arg >= 1 << 20):
                raise ValueError("invalid gate")
            serial += 1
            flags = 2 | (512 if enabled else 0)
            saved = regs[active].copy()
            frames[active] = serial, saved, flags
            event.update(token=serial, vector=int(op[5:]), error=4 if op=="entry14" else 0,
                         hardware=[saved["rip"],27,flags,saved["rsp"],35])
            if op == "entry14":
                event["cr2"] = arg
            enabled = user = False
        elif op.startswith("out") and not user:
            ports[int(op[3:])] = _uint(arg, int(op[3:]))
        elif op.startswith("in") and not user and not arg:
            event["value"] = ports.get(int(op[2:]),0)
        else:
            raise ValueError("illegal transition or emission-only intrinsic")
        trace.append(dict(event, context=active, user=user, enabled=enabled))
    return dict(parked=sorted(frames), program_sha256=canonical_hash(program), trace=trace, trace_sha256=canonical_hash(trace))


def emit(program, grants, output, assembler, digest):
    receipt = simulate(program, grants)
    lines = [".text"]
    for name, code in validate(program, grants).items():
        symbol = "ailig_"+name
        lines.extend([f".globl {symbol}", f".type {symbol},@function", symbol+":",
                      code, f".size {symbol},.-{symbol}"])
    lines.append('.section .note.GNU-stack,"",@progbits')
    tool = Path(assembler).resolve(strict=True)
    if hashlib.sha256(tool.read_bytes()).hexdigest() != digest:
        raise ValueError("assembler digest mismatch")
    output = Path(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        obj = Path(directory)/"platform.o"
        subprocess.run([str(tool),"--64","--fatal-warnings","-o",str(obj),"-"],
                       input="\n".join(lines)+"\n", text=True, check=True)
        data = obj.read_bytes()
        if data[:6] != b"\x7fELF\x02\x01" or data[16:20] != b"\x01\x00\x3e\x00":
            raise ValueError("wrong object format")
        receipt.update(elf_sha256=hashlib.sha256(data).hexdigest(), assembler_sha256=digest)
        os.replace(obj, output)
    return receipt


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("--grant", action="append", default=[])
    cli.add_argument("--emit", type=Path)
    cli.add_argument("--assembler")
    cli.add_argument("--sha256")
    args = cli.parse_args()
    with args.source.open("rb") as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576:
        cli.error("source too large")
    program = json.loads(raw)
    if raw != canonical_bytes(program):
        cli.error("canonical JSON required")
    if args.emit:
        if not args.assembler or not args.sha256 or args.emit.resolve() in (
                args.source.resolve(), Path(args.assembler).resolve()):
            cli.error("distinct output and pinned assembler required")
        result = emit(program, args.grant, args.emit, args.assembler, args.sha256)
    else:
        result = simulate(program, args.grant)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
