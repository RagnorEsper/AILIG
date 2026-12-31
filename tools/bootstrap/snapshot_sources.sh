#!/bin/sh
# Capture the complete source closure used by the Linux bootstrap gate.
# Reject concurrent edits during copying; all later stages read this copy.
set -eu
export LC_ALL=C
test "$#" = 1 || exit 2
case "$1" in /*) dest=$1 ;; *) dest=$PWD/$1 ;; esac
mkdir "$dest"
set -- bootstrap/*.ailig bootstrap/storage/*.ailig tools/bootstrap/*.sh \
    tools/bootstrap/*.h tools/bootstrap/*.inc tools/bootstrap/*.c \
    tools/bootstrap/*.S tools/bootstrap/*.py
sha256sum "$@" > "$dest/source-inputs.sha256"
cp --parents -- "$@" "$dest"
sha256sum -c "$dest/source-inputs.sha256" >/dev/null
(cd "$dest" && sha256sum -c source-inputs.sha256 >/dev/null)
