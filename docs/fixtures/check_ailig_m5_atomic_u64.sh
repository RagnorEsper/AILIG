#!/bin/sh
set -eu
export LC_ALL=C
fixtures=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
as --64 -o "$work/atomic.o" "$fixtures/ailig_m5_atomic_u64.s"
objdump -d "$work/atomic.o" > "$work/disassembly"
grep -Eq 'lock[[:space:]]+xadd' "$work/disassembly"
grep -Eq '[[:space:]]mfence([[:space:]]|$)' "$work/disassembly"
cc -std=c11 -O2 -Wall -Wextra -Werror -pthread \
    -o "$work/atomic" "$fixtures/ailig_m5_atomic_u64.c" "$work/atomic.o"
timeout 20 "$work/atomic"
printf '%s\n' 'M5 x86-64 atomic u64 fixture passed'
