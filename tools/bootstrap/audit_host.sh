#!/bin/sh
# Audit a trusted stage's bootstrap.o before linking the hosted reader.
# 0: direct link and smoke checks passed, 1: dependencies remain,
# 2: invalid evidence, tool failure or broken reader. No cc or libc fallback.
set -eu
export LC_ALL=C
test "$#" = 2 || exit 2
obj=$1
out=$2
test -s "$obj" || exit 2
mkdir "$out" || exit 2
# Checking just nm -u on the final ELF also passes when scopes.c was
# already linked into the input. Reproduce the object from stage assembly
# and use that independent object, never the caller's object, for the link.
asm=$(dirname "$obj")/bootstrap.s
test -s "$asm" || { echo "missing stage assembly: $asm" >&2; exit 2; }
as --64 -o "$out/stage.o" - < "$asm" || exit 2
cmp "$obj" "$out/stage.o" || { echo "object differs from stage assembly" >&2; exit 2; }
as --64 --defsym .Lstandalone=1 -o "$out/linux_host.o" tools/bootstrap/linux_runtime.inc || exit 2
ld -r -z noexecstack -o "$out/combined.o" "$out/linux_host.o" "$out/stage.o" || exit 2
nm -u "$out/combined.o" > "$out/imports" || exit 2
cat "$out/imports" || exit 2
if ! ld -static --build-id=none -z noexecstack "$out/combined.o" -o "$out/reader" 2>"$out/link.log"; then
    cat "$out/link.log" >&2
    test -s "$out/imports" && grep -q 'undefined reference' "$out/link.log" || exit 2
    exit 1
fi
# Also disallow unresolved weak symbols and an incomplete token-only CLI.
test ! -s "$out/imports" || exit 1
nm -u "$out/reader" > "$out/reader.imports" || exit 2
test ! -s "$out/reader.imports" || exit 1
for unit in lexeme storage/cell_mark; do
    src=bootstrap/$unit.ailig
    verdict=$("$out/reader" --validate "$src") || exit 2
    test "$verdict" = ok || exit 2
    "$out/reader" --cir "$src" > "$out/module.json" || exit 2
    test -s "$out/module.json" || exit 2
    verdict=$("$out/reader" --check-cir "$out/module.json") || exit 2
    test "$verdict" = ok || exit 2
    "$out/reader" --asm "$src" > "$out/source.s" || exit 2
    "$out/reader" --asm-cir "$out/module.json" > "$out/cir.s" || exit 2
    test -s "$out/source.s" && cmp "$out/source.s" "$out/cir.s" || exit 2
done
echo "direct link and source/CIR smoke checks passed"
