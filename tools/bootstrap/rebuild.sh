#!/bin/sh
# Rebuild the bootstrap recognizers and their static C host twice.
# Run from the repository root with a trusted stage-1 ELF and a fresh output path.
set -eu
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=0
umask 022
if [ "$#" -ne 2 ] || [ ! -f "$1" ] || [ ! -x "$1" ]; then
    echo "usage: sh tools/bootstrap/rebuild.sh STAGE1 NEW_DIRECTORY" >&2
    exit 2
fi
[ "$(uname -s)-$(uname -m)" = Linux-x86_64 ] || exit 2
case "$1" in /*) seed=$1 ;; *) seed=$PWD/$1 ;; esac
case "$2" in /*) out=$2 ;; *) out=$PWD/$2 ;; esac
mkdir "$out"
sh tools/bootstrap/snapshot_sources.sh "$out/source"
cd "$out/source"
host=tools/bootstrap
components="lexeme declaration value flow graph graphplans layoutplans controlplans decodeplans lifecycleplans module"
{
    sha256sum "$seed" "$host/compile_storage.sh" bootstrap/storage/slot_read.ailig bootstrap/storage/slot_write.ailig bootstrap/storage/cell_read.ailig bootstrap/storage/cell_write.ailig bootstrap/storage/cell8_read.ailig bootstrap/storage/cell8_write.ailig bootstrap/storage/cell32_read.ailig bootstrap/storage/cell32_write.ailig bootstrap/storage/cell_add.ailig bootstrap/storage/cell_copy.ailig bootstrap/storage/cell_replace.ailig bootstrap/storage/cell_start.ailig bootstrap/storage/cell_mark.ailig bootstrap/storage/word_read.ailig bootstrap/storage/word_read8.ailig bootstrap/storage/span_read.ailig bootstrap/storage/span_write.ailig
    sha256sum "$host"/rebuild.sh "$host"/linux_host.S "$host"/scopes.c "$host"/sha256.h \
        "$host"/graph_dispatch.S "$host"/selector_registry.py "$host"/storage_abi.h "$host"/runtime_abi.h "$host"/freestanding_formats.h "$host"/output.h "$host"/native_text.inc "$host"/cir.inc "$host"/check_cir.inc "$host"/amd64.inc "$host"/memory.inc "$host"/records.inc
    for name in $components; do sha256sum "bootstrap/$name.ailig"; done
    for tool in cc as ld; do
        sha256sum "$(command -v "$tool")"
        "$tool" --version | head -n 1
    done
} > "$out/inputs.txt"
# A failed execution or a tool error must not count as a rejected module.
check_reader() {
    reader=$1
    for component in $components; do
        test "$("$reader" --validate "bootstrap/$component.ailig")" = ok
    done
    if verdict=$("$reader" --validate <<'SOURCE'
ailig 0.3
module rejected
profile pure
export fn f(x:u64) -> u64
  block entry(x:u64)
    let z:u64 = call f x
    return z
end
SOURCE
    ); then
        echo "recursive module accepted by $reader" >&2
        exit 1
    else
        test "$?" -eq 1 && test "$verdict" = cycle || exit 1
    fi
    set -- $components
    printf '%s: %s valid modules, 1 cycle rejected\n' "$reader" "$#"
}
check_reader "$seed"
# Each child has its own shell state. Reap both, even when one fails.
# A failed child must never be hidden by a successful sibling.
pair() {
    "$1" 1 &
    first=$!
    "$1" 2 &
    second=$!
    status=0
    wait "$first" || status=$?
    wait "$second" || status=$?
    return "$status"
}

# Keep the largest generated tables in separate groups. New components
# automatically join group 2. Each output path has exactly one writer.
component_group() {
    for name in $components; do
        case "$name" in
            graphplans|lifecycleplans|module) group=1 ;;
            *) group=2 ;;
        esac
        [ "$group" = "$1" ] || continue
        src=bootstrap/$name.ailig
        if [ "$phase" = compile ]; then
            "$previous" --cir "$src" > "$dir/$name.json"
            "$previous" --asm-cir "$dir/$name.json" > "$dir/$name.s"
        else
            test "$("$dir/reader" --check-cir "$dir/$name.json")" = ok
            "$dir/reader" --asm "$src" > "$dir/tmp/$name.s"
            cmp "$dir/$name.s" "$dir/tmp/$name.s"
        fi
    done
}

build_chain() {
    run=$1
    previous=$seed
    mkdir "$out/run$run"
    for stage in 2 3; do
        dir=$out/run$run/stage$stage
        mkdir "$dir" "$dir/tmp"
        export TMPDIR=$dir/tmp
        phase=compile
        pair component_group
        # Preserve the original link order regardless of completion order.
        for name in $components; do
            cat "$dir/$name.s" >> "$dir/bootstrap.s"
        done
        cp "$host/graph_dispatch.S" "$dir/graph_dispatch.s"
        cat "$dir/graph_dispatch.s" >> "$dir/bootstrap.s"
        sh "$host/compile_storage.sh" "$previous" "$dir"
        as --64 -o "$dir/bootstrap.o" - < "$dir/bootstrap.s"
        cc -DAILIG_NATIVE_TEMP -DAILIG_STANDALONE -ffreestanding -fno-stack-protector -nostdlib -std=c11 -Wall -Wextra -Werror -O2 -static -Wl,-z,noexecstack -Wl,--build-id=none \
            "$host/linux_host.S" "$host/scopes.c" "$dir/bootstrap.o" -o "$dir/reader"
        check_reader "$dir/reader"
        phase=verify
        pair component_group
        (cd "$dir" && sha256sum *.json *.s bootstrap.o reader > SHA256SUMS)
        sha256sum "$dir/reader"
        previous=$dir/reader
    done
}

pair build_chain
# Compare only after both complete manifests have been published.
for dir in "$out/run1/stage3" "$out/run2/stage2" "$out/run2/stage3"; do
    cmp "$out/run1/stage2/SHA256SUMS" "$dir/SHA256SUMS"
    cmp "$out/run1/stage2/reader" "$dir/reader"
done
echo "PASS: two clean runs, stages 2 and 3 identical"
