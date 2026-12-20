#!/bin/sh
# Link the M9 output with the host, then reproduce and compare every stage.
# Run from repository root with trusted prepared inputs and a fresh directory.
set -eu
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=0
umask 022
test "$#" = 2 || exit 2
case "$1" in /*) inputs=$1 ;; *) inputs=$PWD/$1 ;; esac
case "$2" in /*) root=$2 ;; *) root=$PWD/$2 ;; esac
mkdir "$root"
test "$(cat "$inputs/package.sha256")" = a05e6f03120328b1a7595fcf3bff577662966e3a4b8a4b5e8173137072c0b439
(cd "$inputs" && sha256sum -c SHA256SUMS)
sha256sum -c "$inputs/sources.sha256"
host=tools/bootstrap
components="lexeme declaration value flow graph module"
mkdir "$root/stage1" "$root/tmp"
export TMPDIR=$root/tmp
for name in $components; do
    cat "$inputs/$name.s" >> "$root/stage1/bootstrap.s"
done
as --64 -o "$root/stage1/bootstrap.o" - < "$root/stage1/bootstrap.s"
cc -std=c11 -Wall -Wextra -Werror -O2 -static -Wl,-z,noexecstack -Wl,--build-id=none \
   -DAILIG_NATIVE_HOST "$host/linux_host.S" "$host/storage.c" "$host/scopes.c" "$root/stage1/bootstrap.o" -o "$root/stage1/reader"
sha256sum "$root/stage1/reader"
sh "$host/rebuild.sh" "$root/stage1/reader" "$root/build"
for run in run1 run2; do
    for stage in stage2 stage3; do
        dir=$root/build/$run/$stage
        for name in $components; do
            cmp "$inputs/$name.json" "$dir/$name.json"
            cmp "$inputs/$name.s" "$dir/$name.s"
        done
        for item in bootstrap.s bootstrap.o reader; do
            cmp "$root/stage1/$item" "$dir/$item"
        done
    done
done
echo "PASS: M9 inputs and stages 1, 2, 3 identical in both runs"
