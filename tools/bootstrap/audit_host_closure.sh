#!/bin/sh
# Inspect reachable C code per entry, independently of the no-C link gate.
# GNU ld follows relocations, including address-taken callback references.
set -eu
export LC_ALL=C
case "${1-}" in
    "") detail=0 ;;
    --detail) detail=1 ;;
    *) exit 2 ;;
esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cc -DAILIG_NATIVE_TEMP -DAILIG_STANDALONE -ffreestanding -fno-stack-protector \
   -std=c11 -O2 -fno-inline -fno-ipa-icf -ffunction-sections -fdata-sections \
   -c tools/bootstrap/scopes.c -o "$work/host.o"
if [ "$detail" = 1 ]; then
    # Intersect active plan initializer names with retained C functions.
    cc -E -P -DAILIG_NATIVE_TEMP -DAILIG_STANDALONE -ffreestanding \
        -std=c11 tools/bootstrap/scopes.c > "$work/active.c"
    grep -oE '[.]step[[:space:]]*=[[:space:]]*[[:alnum:]_]+' "$work/active.c" \
        | sed 's/.*=[[:space:]]*//' | sort -u > "$work/steps"
fi
cd "$work"
nm -g --defined-only host.o > exports
roots=0
for entry in layout_validate_tokens layout_process_cir layout_freestanding_source; do
    if ! grep -q " T $entry$" exports; then
        echo "$entry absent in C"
        continue
    fi
    roots=$((roots+1))
    ld -r --gc-sections -u "$entry" host.o -o "$entry.o"
    nm --defined-only "$entry.o" > "$entry.symbols"
    awk '$2 ~ /^[tT]$/ {sub(/\..*$/,"",$3); print $3}' "$entry.symbols" | sort -u > "$entry.functions"
    grep -Fxq "$entry" "$entry.functions"
    printf '%s %s\n' "$entry" "$(wc -l < "$entry.functions")"
done
if [ "$roots" = 0 ]; then echo "shared 0"; exit 0; fi
sort *.functions | uniq -c > counts
awk -v n="$roots" '$1==n {print $2}' counts > shared
printf 'shared %s\n' "$(wc -l < shared)"
cat shared
if [ "$detail" = 1 ]; then
    echo "retained C functions: $(wc -l < counts)"
    for file in *.functions shared; do
        comm -12 "$file" steps > "$file.callbacks"
        printf '%s: %s C step callbacks\n' "$file" "$(wc -l < "$file.callbacks")"
        cat "$file.callbacks"
    done
    echo "reach count across $roots C entries"
    cat counts
fi
