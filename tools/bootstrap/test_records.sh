#!/bin/sh
# Linux x86-64 only. Execute only trusted reader output for the project fixture.
set -eu
reader=$1
inputs=$2
out=$3
mkdir "$out"
src=$inputs/m9_record_copy
test "$("$reader" --validate "$src.ailig")" = ok
"$reader" --cir "$src.ailig" > "$out/module.json"
cmp "$src.json" "$out/module.json"
test "$("$reader" --check-cir "$out/module.json")" = ok
"$reader" --asm "$src.ailig" > "$out/source.s"
"$reader" --asm-cir "$out/module.json" > "$out/cir.s"
cmp "$src.s" "$out/source.s"
cmp "$out/source.s" "$out/cir.s"
as --64 --fatal-warnings -o "$out/module.o" "$out/source.s"
as --64 --fatal-warnings -o "$out/start.o" - <<'ASM'
.text
.globl _start
_start:
    lea output(%rip), %rdi
    lea input(%rip), %rsi
    call ailig_entry
    cmpq $0x56abcd, output(%rip)
    jne failed
    movabs $0x8123456789abcdef, %rax
    cmp %rax, output+8(%rip)
    jne failed
    cmpq $-1, output+16(%rip)
    jne failed
    cmpq $0x56, input(%rip)
    jne failed
    cmp %rax, input+8(%rip)
    jne failed
    cmpq $0xabcd, input+16(%rip)
    jne failed
    xor %edi, %edi
    jmp finish
failed:
    mov $1, %edi
finish:
    mov $60, %eax
    syscall
.data
.balign 8
input:
    .quad 0x56, 0x8123456789abcdef, 0xabcd
output:
    .quad -1, -1, -1
.section .note.GNU-stack,"",@progbits
ASM
ld -static -o "$out/program" "$out/start.o" "$out/module.o"
"$out/program"
echo "M9: identical CIR and assembly, field copy and padding passed"
