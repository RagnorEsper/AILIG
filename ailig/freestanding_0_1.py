"""Build and inspect the AILIG M6 x86-64 laboratory image."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from ailig import platform_memory_0_4 as platform
from ailig.backends.x86_64_scalar_0_1 import emit

BASE = 0x20000000
DATA = BASE + 65536
STACK = 65536
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
START = """
.section .boot,"ax"
.globl _start
_start:
    cld
    lea stack_top(%rip),%rsp
    xor %ebp,%ebp
    lea bss_start(%rip),%rdi
    lea stack_top(%rip),%rcx
    sub %rdi,%rcx
    xor %eax,%eax
    rep stosb
    mov inputs(%rip),%rdi
    mov inputs+8(%rip),%rsi
    call ailig_entry
    lea mailbox(%rip),%rdi
    mov %rax,%rsi
    call ailig_mmio64_write
    call ailig_breakpoint
    ud2
.data
inputs: .quad 41,42
.bss
.balign 8
mailbox: .skip 8
.section .note.GNU-stack,"",@progbits
"""
SCRIPT = f"""
ENTRY(_start)
PHDRS {{ code PT_LOAD FLAGS(5); state PT_LOAD FLAGS(6); }}
SECTIONS {{
  . = {BASE};
  .text : {{ *(.boot) *(.text*) *(.rodata*) }} :code
  ASSERT(. <= {DATA}, "code limit")
  . = {DATA};
  .data : {{ *(.data*) }} :state
  .bss (NOLOAD) : {{
    bss_start = .; *(.bss*) . = ALIGN(16); . += {STACK}; stack_top = .;
  }} :state
  /DISCARD/ : {{ *(.note.GNU-stack) *(.comment) }}
}}
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect_image(data):
    if not 176 <= len(data) <= 262144:
        raise ValueError("image size")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    if (header[:6] != (b"\x7fELF\x02\x01\x01"+bytes(9), 2, 62, 1, BASE, 64)
            or header[7:12] != (0, 64, 56, 2, 64)
            or not 0 < header[13] < header[12] or header[6]+64*header[12] != len(data)):
        raise ValueError("expected static ELF64 x86-64 image")
    segments = []
    end = 176
    for i, (addr, flags) in enumerate([(BASE,5),(DATA,6)]):
        kind, perms, offset, va, pa, size, memory, align = struct.unpack_from(
            "<IIQQQQQQ", data, 64 + i*56)
        if ((kind,perms,va,pa,align) != (1,flags,addr,addr,4096)
                or offset % 4096 or offset < end or offset+size > header[6]
                or (i == 0 and not 0 < size == memory <= DATA-BASE)
                or (i == 1 and (size != 16 or memory != STACK+32
                                or data[offset:offset+16] != struct.pack("<QQ",41,42)))):
            raise ValueError("invalid LOAD permissions, range or initialization")
        end = offset+size
        segments.append(dict(address=addr, offset=offset, size=size, memory=memory, flags=flags))
    return dict(schema="ailig.image/0.1", entry=BASE, segments=segments, sha256=sha(data))


def run(args, **kwargs):
    return subprocess.check_output(args, env=ENV, timeout=30, stderr=subprocess.PIPE, **kwargs)


def build(source, abi, output, assembler_hash, linker_hash):
    assembler, linker = Path("/usr/bin/as"), Path("/usr/bin/ld")
    if output.resolve() in {p.resolve() for p in (source,abi,assembler,linker)}:
        raise ValueError("distinct output required")
    if sha(linker.read_bytes()) != linker_hash or sha(assembler.read_bytes()) != assembler_hash:
        raise ValueError("tool digest mismatch")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        w = Path(tmp).resolve()
        receipt = emit(source, abi, assembler, assembler_hash, w/"main.o", source=True,
                       laboratory_startup=True)
        catalog = platform.catalog()
        program = dict(schema="ailig.platform/0.1", target=platform.TARGET,
                       profile="freestanding", effects=platform.EFFECTS, steps=[],
                       intrinsics=[catalog[name][0] for name in ("mmio64_write","breakpoint")])
        device = platform.emit(program, {"mmio","trap"}, w/"device.o", assembler, assembler_hash)
        (w/"image.ld").write_text(SCRIPT,encoding="ascii")
        run([assembler,"--64","--fatal-warnings","-o","start.o","-"],cwd=w,input=START.encode())
        image = w/"image.elf"
        run([linker,"-static","--no-undefined","--fatal-warnings","--build-id=none",
             "-z","max-page-size=4096","-T","image.ld","-o","image.elf",
             "start.o","main.o","device.o"],cwd=w)
        report = inspect_image(image.read_bytes())
        if run(["/usr/bin/nm","-u",image]).strip() or b"R_X86" in run(["/usr/bin/readelf","-r",image]):
            raise ValueError("unresolved binding")
        report.update(source_sha256=receipt["source_sha256"], object_sha256=receipt["object_sha256"],
                      platform_sha256=device["elf_sha256"], assembler_sha256=assembler_hash,
                      linker_sha256=linker_hash, startup_sha256=sha(START.encode()),
                      script_sha256=sha(SCRIPT.encode()))
        os.replace(image,output)
        return report


# External Linux fixture only. Never link this code into the guest.
LOADER = r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <signal.h>
#include <sys/mman.h>
#include <unistd.h>
#include <ucontext.h>
static char alternate[65536];
static void received(int signo, siginfo_t *info, void *ctx) {
    uintptr_t sp=((ucontext_t*)ctx)->uc_mcontext.gregs[REG_RSP];
    volatile uint64_t *data=(volatile uint64_t*)STATE;
    if (signo!=SIGTRAP || sp!=STATE+65568-8) _exit(3);
    if (data[2]!=84) _exit(9);
    if (data[3]) _exit(10);
    if (write(1,"84\n",3)!=3) _exit(4);
    _exit(0);
}
int main(void) {
    stack_t s={.ss_sp=alternate,.ss_size=sizeof alternate};
    struct sigaction a={.sa_sigaction=received,.sa_flags=SA_SIGINFO|SA_ONSTACK};
    sigemptyset(&a.sa_mask);
    if (sigaltstack(&s,0) || sigaction(SIGTRAP,&a,0)) return 2;
    for(int i=0;i<2;i++) {
        size_t n=i?65568:65536;
        void *v=(void*)(uintptr_t)(i?STATE:ENTRY);
        if (mmap(v,n,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED_NOREPLACE,-1,0)!=v) return 5;
        if(fread(v,1,n,stdin)!=n) return 6;
        if(!i && mprotect(v,n,PROT_READ|PROT_EXEC)) return 7;
    }
    ((void(*)(void))ENTRY)();
    return 8;
}
"""


def smoke(source, abi):
    # Accept only the repository fixture for native execution.
    expected = "20413b007d00de42af9acc6e2d9e5f67db40d8fe387a425833223910d7509b39"
    with tempfile.TemporaryDirectory() as tmp:
        w = Path(tmp)
        fixture = w/"m5_atomic_flow.ailig"
        with source.open("rb") as stream:
            fixture.write_bytes(stream.read(1048577))
        if sha(fixture.read_bytes()) != expected:
            raise ValueError("unrecognized execution fixture")
        pins = [sha(Path("/usr/bin",name).read_bytes()) for name in ("as","ld")]
        image = w/"image.elf"
        first = build(fixture,abi,image,*pins)
        if first != build(fixture,abi,image,*pins):
            raise ValueError("non-reproducible image")
        data = image.read_bytes()
        segments = inspect_image(data)["segments"]
        payload = b""
        for segment, length, pad in zip(segments, (65536,65568), (b"\x00",b"\xa5")):
            offset = segment["offset"]
            payload += data[offset:offset+segment["size"]].ljust(length,pad)
        run(["/usr/bin/cc","-x","c","-","-o",w/"loader",f"-DENTRY={BASE}",f"-DSTATE={DATA}"],
            input=LOADER.encode())
        if run([w/"loader"],input=payload) != b"84\n":
            raise ValueError("missing trap or mailbox output")
        return dict(first, status="passed", mailbox=84, trap=3)


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_subparsers(dest="mode",required=True)
    modes.add_parser("inspect").add_argument("image",type=Path)
    for mode in ("build","smoke"):
        cmd = modes.add_parser(mode)
        cmd.add_argument("source",type=Path)
        cmd.add_argument("--abi",required=True,type=Path)
        if mode == "build":
            cmd.add_argument("--output",required=True,type=Path)
            cmd.add_argument("--assembler-sha256",required=True)
            cmd.add_argument("--linker-sha256",required=True)
    args = parser.parse_args()
    try:
        if args.mode == "inspect":
            with args.image.open("rb") as f:
                result = inspect_image(f.read(262145))
        elif args.mode == "build":
            result = build(args.source,args.abi,args.output,args.assembler_sha256,args.linker_sha256)
        else:
            result = smoke(args.source,args.abi)
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        print(json.dumps(dict(status="error",stage=args.mode,reason=str(exc))),file=sys.stderr)
        return 1
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
