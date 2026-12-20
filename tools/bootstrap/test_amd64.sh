#!/bin/sh
# Exercise the typed instruction selector and both sides of the SysV call.
set -eu
reader=$1
out=$3
mkdir "$out"
cat > "$out/test.ailig" <<'AILIG'
ailig 0.3
module bootstrap.module
profile pure
fn combine(a:u64,b:u64,c:u64,d:u64,e:u64,f:u64,g:u64,h:u64,i:u64) -> u64
  block entry(a:u64,b:u64,c:u64,d:u64,e:u64,f:u64,g:u64,h:u64,i:u64)
    let first:u64 = u64.add.checked a g
    let second:u64 = u64.mul.saturating first h
    let bits:u32 = u64.to-u32.checked i
    let shifted:u64 = u64.shr second bits
    let low:u64 = u64.rem shifted b
    let flag:bool = u64.lt low c
    let invert:bool = bool.not flag
    let valid:bool = bool.or flag invert
    branch valid then yes(low) else no(a)
  block yes(n:u64)
    return n
  block no(n:u64)
    return n
end
export fn main(a:u64,b:u64,c:u64) -> u64
  block entry(a:u64,b:u64,c:u64)
    let value:u64 = call combine a b c b b b c a c
    return value
end
AILIG
"$reader" --cir "$out/test.ailig" > "$out/test.json"
"$reader" --asm-cir "$out/test.json" > "$out/test.s"
"$reader" --asm "$out/test.ailig" > "$out/direct.s"
cmp "$out/test.s" "$out/direct.s"
as --64 --fatal-warnings -o "$out/test.o" "$out/test.s"
as --64 --fatal-warnings -o "$out/start.o" - <<'ASM'
.text
.globl _start
_start:
    mov $10, %edi
    mov $17, %esi
    mov $2, %edx
    call ailig_module_main
    cmp $13, %rax
    jne failed
    mov $-2, %rdi
    mov $16, %esi
    mov $1, %edx
    call ailig_module_main
    cmp $15, %rax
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
ld -static -z noexecstack -o "$out/program" "$out/start.o" "$out/test.o"
"$out/program"
echo "AMD64: 9 arguments, checked arithmetic, saturation and shifts passed"
