#!/bin/sh
set -eu
export LC_ALL=C
fixtures=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
python "$fixtures/emit_ailig_m5_atomic_u64.py" "$work"
objdump -d "$work"/ailig_*.o > "$work/disassembly"
grep -Eq 'lock[[:space:]]+cmpxchg' "$work/disassembly"
grep -Eq 'lock[[:space:]]+xadd' "$work/disassembly"
grep -Eq '[[:space:]]xchg[[:space:]].*\(%rdi\)' "$work/disassembly"
grep -Eq '[[:space:]]mfence([[:space:]]|$)' "$work/disassembly"
cc -std=c11 -O2 -Wall -Wextra -Werror -pthread \
    -o "$work/atomic" "$fixtures/ailig_m5_atomic_u64.c" "$work"/ailig_*.o
(ulimit -c 0; timeout 20 "$work/atomic")
printf '%s\n' 'M5 x86-64 atomic u64 fixture passed'
