#!/bin/sh
# Link the M9 output with the host, then reproduce and compare every stage.
# Run from repository root with trusted prepared inputs and a fresh directory.
set -eu
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=0
umask 022
case "$#:${3-}" in
    2:) stage1_only=0 ;;
    3:--stage1-only) stage1_only=1 ;;
    *) exit 2 ;;
esac
case "$1" in /*) inputs=$1 ;; *) inputs=$PWD/$1 ;; esac
case "$2" in /*) root=$2 ;; *) root=$PWD/$2 ;; esac
mkdir "$root"
sh tools/bootstrap/snapshot_sources.sh "$root/source"
cd "$root/source"
test "$(cat "$inputs/package.sha256")" = a05e6f03120328b1a7595fcf3bff577662966e3a4b8a4b5e8173137072c0b439
# A self-consistent directory alone does not establish which M9 outputs were used.
cmp bootstrap/m9-inputs.sha256 "$inputs/SHA256SUMS" || {
    echo "input manifest differs from bootstrap/m9-inputs.sha256" >&2
    exit 2
}
(cd "$inputs" && sha256sum -c SHA256SUMS)
sha256sum -c "$inputs/sources.sha256"
host=tools/bootstrap
components="lexeme declaration value flow graph graphplans layoutplans controlplans decodeplans lifecycleplans module"
mkdir "$root/stage1" "$root/tmp"
export TMPDIR=$root/tmp
for name in $components; do
    cat "$inputs/$name.s" >> "$root/stage1/bootstrap.s"
done
cat "$inputs/graph_dispatch.s" >> "$root/stage1/bootstrap.s"
# The pinned M9 cannot emit an external reference. Build a temporary
# reader from the verified scalar components to translate the seventeen helpers.
mkdir "$root/stage1/tmp"
as --64 -o "$root/tmp/seed.o" - < "$root/stage1/bootstrap.s"
cc -DAILIG_SEED_STORAGE -DAILIG_NATIVE_TEMP -DAILIG_STANDALONE -ffreestanding -fno-stack-protector -nostdlib -std=c11 -Wall -Wextra -Werror -O2 -static -Wl,-z,noexecstack -Wl,--build-id=none \
   "$host/linux_host.S" "$host/scopes.c" "$root/tmp/seed.o" -o "$root/tmp/seed"
sh "$host/compile_storage.sh" "$root/tmp/seed" "$root/stage1"
as --64 -o "$root/stage1/bootstrap.o" - < "$root/stage1/bootstrap.s"
cc -DAILIG_NATIVE_TEMP -DAILIG_STANDALONE -ffreestanding -fno-stack-protector -nostdlib -std=c11 -Wall -Wextra -Werror -O2 -static -Wl,-z,noexecstack -Wl,--build-id=none \
   "$host/linux_host.S" "$host/scopes.c" "$root/stage1/bootstrap.o" -o "$root/stage1/reader"
sha256sum "$root/stage1/reader"
if [ "$stage1_only" = 1 ]; then
    echo "Hosted stage 1 only. No self-rebuild or no-C claim."
    exit 0
fi
sh "$host/rebuild.sh" "$root/stage1/reader" "$root/build"
for run in run1 run2; do
    for stage in stage2 stage3; do
        dir=$root/build/$run/$stage
        for name in $components; do
            cmp "$inputs/$name.json" "$dir/$name.json"
            cmp "$inputs/$name.s" "$dir/$name.s"
        done
        cmp "$inputs/graph_dispatch.s" "$dir/graph_dispatch.s"
        for item in slot_read.json slot_write.json slot_read.s slot_write.s cell_read.json cell_write.json cell_read.s cell_write.s cell8_read.json cell8_read.s cell8_write.json cell8_write.s cell32_read.json cell32_read.s cell32_write.json cell32_write.s cell_add.json cell_add.s cell_copy.json cell_copy.s cell_replace.json cell_replace.s cell_start.json cell_start.s cell_mark.json cell_mark.s word_read.json word_read.s word_read8.json word_read8.s span_read.json span_read.s span_write.json span_write.s bootstrap.s bootstrap.o reader; do
            cmp "$root/stage1/$item" "$dir/$item"
        done
    done
done
echo "PASS: M9 inputs and stages 1, 2, 3 identical in both runs"
