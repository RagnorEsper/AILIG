#!/bin/sh
# Feed zero-filled files through stdin. At the exact limit, malformed
# input must reach the parser (1). One extra byte is a resource error (2).
set -eu
reader=$1
check_limit() {
    bytes=$1
    mode=$2
    expected=$3
    status=0
    result=$(head -c "$bytes" /dev/zero | "$reader" "$mode" 2>/dev/null) || status=$?
    test "$status" = "$expected"
    if [ "$expected" = 2 ]; then test -z "$result"; fi
    if [ "$mode" = --check-cir ] && [ "$expected" = 1 ]; then test "$result" = invalid; fi
}
check_limit 1048576 --validate 1
check_limit 1048577 --validate 2
check_limit 67108864 --check-cir 1
check_limit 67108865 --check-cir 2
echo "Buffers: source and CIR limits and overflow passed"
