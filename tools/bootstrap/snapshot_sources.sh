#!/bin/sh
# Capture the complete source closure used by the Linux bootstrap gate.
# Reject concurrent edits during copying; all later stages read this copy.
set -eu
export LC_ALL=C
case "$#:${2-}" in
    1:) mode=hosted ;;
    2:--no-c) mode=direct ;;
    *) exit 2 ;;
esac
case "$1" in /*) dest=$1 ;; *) dest=$PWD/$1 ;; esac
mkdir "$dest"
if [ "$mode" = direct ]; then
    set -- bootstrap/*.ailig bootstrap/storage/*.ailig tools/bootstrap/graph_dispatch.S \
        tools/bootstrap/linux_runtime.inc tools/bootstrap/compile_storage.sh \
        tools/bootstrap/rebuild.sh tools/bootstrap/snapshot_sources.sh tools/bootstrap/audit_host.sh
else
    set -- bootstrap/*.ailig bootstrap/storage/*.ailig bootstrap/m9-inputs.sha256 tools/bootstrap/*.sh \
        tools/bootstrap/*.h tools/bootstrap/*.inc tools/bootstrap/*.c \
        tools/bootstrap/*.S tools/bootstrap/*.py
fi
sha256sum "$@" > "$dest/source-inputs.sha256"
cp --parents -- "$@" "$dest"
sha256sum -c "$dest/source-inputs.sha256" >/dev/null
(cd "$dest" && sha256sum -c source-inputs.sha256 >/dev/null)
