#!/bin/sh
# Append the seventeen memory functions in fixed order after the eleven pure components.
set -eu
reader=$1
dir=$2
for name in slot_read slot_write cell_read cell_write cell8_read cell8_write cell32_read cell32_write cell_add cell_copy cell_replace cell_start cell_mark word_read word_read8 span_read span_write; do
    src=bootstrap/storage/$name.ailig
    "$reader" --cir "$src" > "$dir/$name.json"
    "$reader" --asm-cir "$dir/$name.json" > "$dir/$name.s"
    "$reader" --asm "$src" > "$dir/tmp/$name.s"
    cmp "$dir/tmp/$name.s" "$dir/$name.s"
    # The freestanding emitter uses the same external symbol for every unit.
    sed "s/ailig_entry/ailig_$name/g" "$dir/$name.s" >> "$dir/bootstrap.s"
done
