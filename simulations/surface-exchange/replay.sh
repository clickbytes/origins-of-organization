#!/usr/bin/env bash
# One-command clean replay of the locked Frantz exchange comparison.
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "usage: bash simulations/surface-exchange/replay.sh NEW_OUTPUT_DIR" >&2
  exit 2
fi
out_dir=$(realpath -m -- "$1")
if [[ -e "$out_dir" ]]; then
  echo "output directory already exists: $out_dir" >&2
  exit 2
fi
repo_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$repo_dir"
temp_dir=$(mktemp -d)
trap 'rm -rf "$temp_dir"' EXIT
python3 -m venv "$temp_dir/venv"
"$temp_dir/venv/bin/python" -m pip install --disable-pip-version-check --quiet numpy==2.2.4
"$temp_dir/venv/bin/python" -m unittest simulations.test_surface
"$temp_dir/venv/bin/python" -m analysis.surface_exchange replay \
  --locked analysis/results/surface-forecast/forecast.json \
  --test data/frantz_fig4_heldout_24h.csv \
  --out "$out_dir"
