#!/bin/sh
# Linux x86-64 only. Execute only trusted reader output for the project fixture.
set -eu
reader=$1
inputs=$2
out=$3
mkdir "$out"
src=$inputs/m4_stack_u64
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
    mov $7, %edi
    mov $42, %esi
    call ailig_entry
    cmp $42, %rax
    jne failed
    mov $1, %edi
    mov $-1, %rsi
    call ailig_entry
    cmp $-1, %rax
    jne failed
    mov $13, %edi
    xor %esi, %esi
    call ailig_entry
    test %rax, %rax
    jne failed
    xor %edi, %edi
    jmp finish
failed:
    mov $1, %edi
finish:
    mov $60, %eax
    syscall
.section .note.GNU-stack,"",@progbits
ASM
ld -static -o "$out/program" "$out/start.o" "$out/module.o"
"$out/program"
echo "M4: identical CIR and assembly, 3 executions passed"
