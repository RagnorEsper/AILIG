#!/bin/sh
# Link a raw token reader without the CRT, libc or the compiler's C bridge.
set -eu
obj=$1
reference=$2
out=$3
mkdir "$out"
as --64 --defsym .Ltokens=1 --defsym .Lstandalone=1 tools/bootstrap/linux_runtime.inc -o "$out/entry.o"
ld -static -z noexecstack -o "$out/tokens" "$out/entry.o" "$obj"
nm -u "$out/tokens" > "$out/imports"
test ! -s "$out/imports"
sha256sum "$out/tokens"
printf '  # comment\r\nailig 0.3\nmodule test\nprofile pure\n' > "$out/comments"
printf 'ailig 0.3\n@\n' > "$out/error"
printf '  \t\n' > "$out/blank"
printf 'ailig 0.3\nmodule test' > "$out/eof"
count=0
for file in bootstrap/*.ailig "$out/comments" "$out/error" "$out/blank" "$out/eof"; do
    expected=0
    "$reference" "$file" > "$out/ref" 2> "$out/err" || expected=$?
    test "$expected" -lt 2
    actual=0
    "$out/tokens" - < "$file" > "$out/raw" 2> "$out/diagnostic" || actual=$?
    test "$actual" = "$expected"
    cmp "$out/ref" "$out/raw"
    cmp "$out/err" "$out/diagnostic"
    count=$((count+1))
done
status=0
"$out/tokens" --validate bootstrap/module.ailig || status=$?
test "$status" = 2
echo "Tokens: $count matching streams and statuses, no imports"
