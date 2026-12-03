#!/bin/sh
set -eu
export LC_ALL=C
fixtures=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM

check_object() {
    readelf -h "$1" > "$work/header"
    grep -Eq 'Class: +ELF64' "$work/header"
    grep -Eq 'Data: .*little endian' "$work/header"
    grep -Eq 'Type: +REL ' "$work/header"
    grep -Eq 'Machine: .*X86-64' "$work/header"
}

for name in scalar aggregate; do
    as --64 "$fixtures/ailig_m3_${name}_call.s" -o "$work/$name.o"
    check_object "$work/$name.o"
    ld -o "$work/$name" "$work/$name.o"
    "$work/$name"
done

readelf -Wr "$work/aggregate.o" > "$work/relocations"
awk '
    $3 ~ /^R_X86_64_/ {
        count++
        if ($3 != "R_X86_64_PC32") invalid = 1
    }
    END { exit(invalid || count != 5) }
' "$work/relocations"

expect_rejection() {
    sed "$1" "$fixtures/ailig_m3_scalar_call.s" > "$work/invalid.s"
    as --64 "$work/invalid.s" -o "$work/invalid.o"
    ld -o "$work/invalid" "$work/invalid.o"
    status=0
    "$work/invalid" || status=$?
    test "$status" -eq 1
}

expect_rejection 's/movq \$255, %rdx/movq $-1, %rdx/'
expect_rejection 's/subq \$16, %rsp/subq $24, %rsp/'
cat > "$work/undefined.s" <<'ASM'
.text
.globl entry
entry:
    call missing
    ret
ASM
cat > "$work/duplicate.s" <<'ASM'
.text
.globl entry
entry:
    ret
ASM
as --64 "$work/undefined.s" -o "$work/undefined.o"
as --64 "$work/duplicate.s" -o "$work/duplicate.o"
if ld -e entry -o "$work/invalid-link" "$work/undefined.o" 2> "$work/err"; then
    exit 1
fi
grep -q 'undefined reference' "$work/err"
if ld -e entry -o "$work/invalid-link" "$work/undefined.o" "$work/duplicate.o" 2> "$work/err"; then
    exit 1
fi
grep -q 'multiple definition' "$work/err"
cat > "$work/pc32.s" <<'ASM'
.text
.globl entry
entry:
    leaq target(%rip), %rax
    ret
.section .far,"a"
target:
    .byte 0
ASM
as --64 "$work/pc32.s" -o "$work/pc32.o"
ld -e entry --section-start=.far=0x80000000 -o "$work/pc32-near" "$work/pc32.o"
if ld -e entry --section-start=.far=0x100000000 -o "$work/pc32-far" "$work/pc32.o" 2> "$work/err"; then
    exit 1
fi
grep -q 'relocation truncated to fit: R_X86_64_PC32' "$work/err"
printf '%s\n' 'M3 ABI fixtures passed'
