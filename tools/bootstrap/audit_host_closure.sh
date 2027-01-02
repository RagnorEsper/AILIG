#!/bin/sh
# Inspect reachable C code per entry, independently of the no-C link gate.
# GNU ld follows relocations, including address-taken callback references.
set -eu
export LC_ALL=C
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cc -DAILIG_NATIVE_TEMP -DAILIG_STANDALONE -ffreestanding -fno-stack-protector \
   -std=c11 -O2 -fno-inline -fno-ipa-icf -ffunction-sections -fdata-sections \
   -c tools/bootstrap/scopes.c -o "$work/host.o"
cd "$work"
for entry in layout_validate_tokens layout_process_cir layout_freestanding_source; do
    ld -r --gc-sections -u "$entry" host.o -o "$entry.o"
    nm --defined-only "$entry.o" > "$entry.symbols"
    awk '$2 ~ /^[tT]$/ {sub(/\..*$/,"",$3); print $3}' "$entry.symbols" | sort -u > "$entry.functions"
    grep -Fxq "$entry" "$entry.functions"
    printf '%s %s\n' "$entry" "$(wc -l < "$entry.functions")"
done
sort *.functions | uniq -c > counts
awk '$1==3 {print $2}' counts > shared
printf 'shared %s\n' "$(wc -l < shared)"
cat shared
