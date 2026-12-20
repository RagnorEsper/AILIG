"""Link a static test harness for the observed bootstrap transitions."""
from pathlib import Path
import subprocess
import tempfile


def check(directory, vectors, isolated):
    lines = [".text", ".globl _start", "_start:"]
    data = [".section .rodata", ".balign 8", "cases:"]
    # SysV preserves r12 across calls. Each fixed-size row contains the
    # function address, five arguments (zero-padded), and expected result.
    for (name, entry, args), expected in sorted(vectors.items()):
        if len(args) > 5:
            raise ValueError("unsupported bootstrap arity")
        row = [f"ailig_{name}_{entry}", *args, *([0]*(5-len(args))), expected]
        data.append(".quad " + ",".join(map(str, row)))
    if not vectors:
        raise ValueError("empty transition suite")
    data.append("cases_end:")
    lines.extend("""
    leaq cases(%rip), %r12
next_case:
    movq 8(%r12), %rdi
    movq 16(%r12), %rsi
    movq 24(%r12), %rdx
    movq 32(%r12), %rcx
    movq 40(%r12), %r8
    call *(%r12)
    cmpq 48(%r12), %rax
    jne failed
    addq $56, %r12
    leaq cases_end(%rip), %rax
    cmpq %rax, %r12
    jne next_case
    xorl %edi, %edi
    jmp finish
failed:
    movl $1, %edi
finish:
    movl $60, %eax
    syscall
""".splitlines())
    obj = directory / "check.o"
    subprocess.run(["as", "--64", "-o", obj, "-"],
                   input=("\n".join(lines + data)+"\n").encode(), check=True)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "check"
        subprocess.run(["ld", "-static", "--build-id=none", "-z", "noexecstack", "-o",
                        exe, obj, directory / "bootstrap.o"], check=True)
        command = ["unshare", "-Ur", "--", "chroot", tmp, "/check"] if isolated else [exe]
        subprocess.run(command, check=True, timeout=30, env={"PATH": "/usr/sbin:/usr/bin:/bin"})
        return exe.read_bytes()
