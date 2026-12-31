"""Experimental Linux/System V lowering for verified Flow 0.5 programs.

int ailig_flow(uint64_t *out, dispatch_fn dispatch, void *context)
dispatch(context, canonical_sha256_hex, sorted_import_index, uint64_t *out)
must perform approval, journaling and receipt validation outside generated code.
A nonzero dispatch status stops execution without publishing a result.
"""
import argparse
import json
from pathlib import Path

from ailig import g_flow_0_5, hosted_flow_0_4
from ailig.canonical import canonical_hash


def assembly(program):
    hosted_flow_0_4.validate(program)
    if program["schema"] != "ailig.flow/0.5":
        raise ValueError("expected Flow 0.5")
    imports = sorted(program["imports"])
    if any(item["kind"] not in ("read", "clock") for item in program["imports"].values()):
        raise ValueError("only read and clock imports supported")

    # r12 accumulator, r13 collection length, r14 live arena size.
    # Stack layout: collection, arena, effect result, caller's output pointer.
    lines = [
        ".section .rodata", f'.Ldigest: .asciz "{canonical_hash(program)}"',
        ".text", ".globl ailig_flow", ".type ailig_flow,@function", "ailig_flow:",
        "push %rbx", "push %r12", "push %r13", "push %r14", "push %r15",
        "sub $6160,%rsp", "mov %rdi,6152(%rsp)", "mov %rsi,%rbx", "mov %rdx,%r15",
        "xor %r12d,%r12d", "xor %r13d,%r13d", "xor %r14d,%r14d",
        "test %rdi,%rdi", "jz .Lerror",
    ]

    def emit(*ops):
        lines.extend(ops)

    def base(name, arg):
        if arg is not None:
            emit(f"movabs ${arg},%rax")
        if name == "const":
            emit("mov %rax,%r12")
        elif name in ("add", "sub"):
            emit(f"{name} %rax,%r12", "jc .Lerror")
        elif name == "mul":
            emit("mul %r12", "jc .Lerror", "mov %rax,%r12")
        elif name in ("min", "max"):
            condition = "a" if name == "min" else "b"
            emit("cmp %rax,%r12", f"cmov{condition} %rax,%r12")
        elif name == "push":
            emit("cmp $256,%r13", "jae .Lerror", "mov %r12,(%rsp,%r13,8)", "inc %r13")
        elif name == "pop":
            emit("test %r13,%r13", "jz .Lerror", "dec %r13", "mov (%rsp,%r13,8),%r12")
        elif name == "clear":
            emit("xor %r13d,%r13d")
        elif name == "length":
            emit("mov %r13,%r12")
        elif name == "get":
            emit("cmp %r13,%rax", "jae .Lerror", "mov (%rsp,%rax,8),%r12")
        elif name == "sum":
            emit("xor %r12d,%r12d", "mov %r13,%rcx", "jrcxz 2f", "1: dec %rcx",
                 "add (%rsp,%rcx,8),%r12", "jc .Lerror", "test %rcx,%rcx", "jnz 1b", "2:")
        elif name in ("alloc", "fill"):
            if name == "alloc":
                emit("test %r14,%r14", "jnz .Lerror", "mov %rax,%r14", "xor %eax,%eax")
            else:
                emit("test %r14,%r14", "jz .Lerror")
            emit("lea 2048(%rsp),%rdi", "mov %r14,%rcx", "rep stosb")
        elif name == "free":
            emit("test %r14,%r14", "jz .Lerror", "xor %r14d,%r14d")
        elif name in ("byte", "load_be", "load_le", "store_be", "store_le"):
            end = arg + (1 if name == "byte" else 8)
            emit(f"cmp ${end},%r14", "jb .Lerror")
            slot = f"{2048 + arg}(%rsp)"
            if name == "byte":
                emit(f"movzbq {slot},%r12")
            else:
                load = name.startswith("load")
                emit(f"mov {slot},%rax" if load else "mov %r12,%rax")
                if name.endswith("be"):
                    emit("bswap %rax")
                emit("mov %rax,%r12" if load else f"mov %rax,{slot}")
        else:
            raise ValueError("unsupported base operation")

    # Validation bounds the full expansion, including both branches, to 128.
    def block(body):
        for ins in body:
            op = ins["op"]
            if op == "base":
                base(ins["name"], ins["arg"])
            elif op == "call":
                block(program["functions"][ins["function"]])
            elif op == "repeat":
                for _ in range(ins["count"]):
                    block(ins["body"])
            elif op == "if_eq":
                label = len(lines)
                emit(f"movabs ${ins['value']},%rax", "cmp %rax,%r12", f"jne .Lelse{label}")
                block(ins["then"])
                emit(f"jmp .Lend{label}", f".Lelse{label}:")
                block(ins["else"])
                emit(f".Lend{label}:")
            elif op == "effect":
                index = imports.index(ins["import"])
                emit("test %rbx,%rbx", "jz .Ldenied", "mov %r15,%rdi",
                     "lea .Ldigest(%rip),%rsi", f"mov ${index},%edx",
                     "lea 6144(%rsp),%rcx", "movq $0,(%rcx)", "call *%rbx",
                     "test %eax,%eax", "jnz .Ldenied", "mov 6144(%rsp),%r12")
            else:
                raise ValueError("unsupported Flow operation")

    block(program["functions"]["main"])
    emit("mov 6152(%rsp),%rax", "mov %r12,(%rax)", "xor %eax,%eax", "jmp .Lexit",
         ".Ldenied: mov $2,%eax", "jmp .Lexit", ".Lerror: mov $1,%eax",
         ".Lexit: add $6160,%rsp", "pop %r15", "pop %r14", "pop %r13", "pop %r12",
         "pop %rbx", "ret", ".size ailig_flow,.-ailig_flow",
         '.section .note.GNU-stack,"",@progbits')
    return "\n".join(lines) + "\n"


def replay_assembly(program, receipt):
    """Embed only verified results. Replay never opens files or reads a clock."""
    verified = hosted_flow_0_4.replay(program, receipt)
    if verified["status"] != "succeeded":
        raise ValueError("expected a successful receipt")
    text = assembly(program)
    imports = sorted(program["imports"])
    events = verified["events"]
    lines = [
        ".text", ".globl ailig_replay", ".type ailig_replay,@function", "ailig_replay:",
        "sub $24,%rsp", "mov %rdi,16(%rsp)", "movq $0,(%rsp)",
        "test %rdi,%rdi", "jz .Linvalid", "mov %rsp,%rdx", "lea .Lconsume(%rip),%rsi",
        "lea 8(%rsp),%rdi", "call ailig_flow", "test %eax,%eax", "jnz .Linvalid",
        f"cmpq ${len(events)},(%rsp)", "jne .Linvalid",
        f"movabs ${verified['value']},%rax", "cmp 8(%rsp),%rax", "jne .Linvalid",
        "mov 16(%rsp),%rdx", "mov %rax,(%rdx)", "xor %eax,%eax", "jmp .Lfinish",
        ".Linvalid: mov $1,%eax", ".Lfinish: add $24,%rsp", "ret",
        ".size ailig_replay,.-ailig_replay", ".Lconsume:", "mov (%rdi),%rax",
        f"cmp ${len(events)},%rax", "jae .Lmismatch", "shl $4,%rax",
        "lea .Levents(%rip),%r8", "add %rax,%r8", "cmp %edx,(%r8)", "jne .Lmismatch",
        "mov 8(%r8),%rax", "mov %rax,(%rcx)", "incq (%rdi)", "xor %eax,%eax", "ret",
        ".Lmismatch: mov $1,%eax", "ret", ".section .rodata", ".p2align 3", ".Levents:",
    ]
    for event in events:
        index = imports.index(event["import"])
        value = int(event["receipt"]["kernel_outcome"]["receipt"]["result"]["value"])
        lines.append(f".quad {index},{value}")
    return text + "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--bindings", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    bindings = json.loads(args.bindings.read_bytes()) if args.bindings else {}
    program = g_flow_0_5.compile(args.source.read_text("ascii"), bindings)
    if args.receipt:
        print(replay_assembly(program, json.loads(args.receipt.read_bytes())), end="")
    else:
        print(assembly(program), end="")
