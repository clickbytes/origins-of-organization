#!/usr/bin/env bash
# Replay the conditional fresh-A challenge in a clean pinned environment.
set -euo pipefail
if [[ $# -ne 1 ]]; then
  echo 'usage: bash simulations/surface-exchange/replay-fresh.sh NEW_OUTPUT_DIR' >&2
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
"$temp_dir/venv/bin/python" -m unittest simulations.test_surface tests.test_fresh_challenge tests.test_fresh_challenge_fit -v
mkdir -- "$out_dir"
"$temp_dir/venv/bin/python" -m analysis.fresh_challenge controls \
  --protocol data/fresh_challenge/synthetic-protocol.json --out "$out_dir/controls"
"$temp_dir/venv/bin/python" -m analysis.fresh_challenge design \
  --protocol data/fresh_challenge/synthetic-protocol.json --pilot "$out_dir/controls" --out "$out_dir/design"
