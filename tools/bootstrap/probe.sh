#!/bin/sh
# Compare the bootstrap reader against reference fixtures prepared by probe_inputs.py.
# A missing feature returns 1. Infrastructure errors return 2.
set -eu
reader=$1
inputs=$2
out=$3
test -x "$reader" && test -d "$inputs" || exit 2
mkdir "$out" || exit 2
missing=0
for name in m4_stack_u64 m9_record_copy; do
    as --64 --fatal-warnings -o "$out/$name.o" "$inputs/$name.s" || exit 2
    echo "$name reference assembled"
    for mode in --validate --cir --check-cir --asm --asm-cir; do
        case "$mode" in
            --check-cir|--asm-cir) src=$inputs/$name.json ;;
            *) src=$inputs/$name.ailig ;;
        esac
        test -s "$src" || exit 2
        file=$out/$name$mode
        if "$reader" "$mode" "$src" > "$file" 2>"$file.err"; then
            case "$mode" in
                --validate|--check-cir) test "$(cat "$file")" = ok || exit 2 ;;
                --cir) cmp "$file" "$inputs/$name.json" || missing=1 ;;
                --asm|--asm-cir) test -s "$file" && as --64 --fatal-warnings -o "$file.o" "$file" || exit 2 ;;
            esac
            echo "$name $mode accepted"
        else
            rc=$?
            test "$rc" = 1 || exit 2
            echo "$name $mode rejected"
            missing=1
        fi
    done
done
exit "$missing"
