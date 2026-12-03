#!/usr/bin/env bash
set -euo pipefail

seconds="${1:-60}"
case "$seconds" in
  ''|*[!0-9]*) echo "duration must be an integer number of seconds" >&2; exit 2 ;;
esac
if [ "$seconds" -lt 1 ]; then
  echo "duration must be greater than zero" >&2
  exit 2
fi

cd "$(dirname "$0")/.."
cargo +nightly fuzz run ailig_json fuzz/corpus/ailig_json -- \
  -max_total_time="$seconds" \
  -print_final_stats=1
