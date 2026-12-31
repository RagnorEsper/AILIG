#!/bin/sh
# Inspect the AILIG-only object separately from the complete linked reader.
# Exit 1 indicates that the object cannot supply a compiler CLI without C.
set -eu
test "$#" = 2 || exit 2
obj=$1
out=$2
test -s "$obj" || exit 2
mkdir "$out" || exit 2
export LC_ALL=C
nm -g --defined-only "$obj" || exit 2
nm -u "$obj" || exit 2
# Include the actual Linux entry before checking which bridge is still needed.
cc -DAILIG_STANDALONE -c tools/bootstrap/linux_host.S -o "$out/linux_host.o" || exit 2
ld -r -z noexecstack -o "$out/combined.o" "$out/linux_host.o" "$obj" || exit 2
nm -u "$out/combined.o" || exit 2
if cc -nostdlib -static -Wl,--build-id=none -Wl,-z,noexecstack "$out/combined.o" -o "$out/reader" 2>"$out/link.log"; then
    test "$("$out/reader" --validate bootstrap/module.ailig)" = ok || exit 1
    echo "standalone validation passed"
else
    grep "undefined reference" "$out/link.log" || { cat "$out/link.log"; exit 2; }
    exit 1
fi
