#!/bin/sh
# Check complete bytes, channels and exit status, including the final LF.
set -eu
reader=$1
out=$3
mkdir "$out"
check() {
    status=0
    "$reader" "$1" > "$out/stdout" 2> "$out/stderr" || status=$?
    test "$status" = "$2"
    printf '%s\n' "$4" > "$out/expected"
    cmp "$out/expected" "$out/$3"
    if [ "$3" = stderr ]; then test ! -s "$out/stdout"; else test ! -s "$out/stderr"; fi
}
check --validate 0 stdout ok < bootstrap/module.ailig
check --validate 1 stderr 'line 4 byte 36 scanner 99' <<'SOURCE'
ailig 0.3
module demo
profile pure
1a
SOURCE
check --check-cir 1 stdout invalid <<'SOURCE'
{}
SOURCE
check --asm-cir 1 stderr 'invalid CIR or unsupported bootstrap ABI/operation' <<'SOURCE'
{}
SOURCE
check --asm 1 stderr 'invalid freestanding source' <<'SOURCE'
ailig 0.4
bad
SOURCE
check --validate 1 stdout unreachable <<'SOURCE'
ailig 0.3
module demo
profile pure
export fn f(x:u64) -> u64
block entry(x:u64)
return x
block other(y:u64)
return y
end
SOURCE
check --cir 1 stderr cycle <<'SOURCE'
ailig 0.3
module demo
profile pure
export fn f(x:u64) -> u64
block entry(x:u64)
jump entry(x)
end
SOURCE
head -c 1048577 /dev/zero | check --validate 2 stderr 'source exceeds 1 MiB'
echo "Diagnostics: 8 messages, channels and exit codes passed"
