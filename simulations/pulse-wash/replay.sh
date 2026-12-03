#!/usr/bin/env bash
# From the repository root, replay into a new directory.
set -euo pipefail
out=${1:?usage: bash simulations/pulse-wash/replay.sh NEW_OUTPUT_DIR}
mkdir -- "$out"
python3 -m venv "$out/venv"
py="$out/venv/bin/python"
"$py" -m pip install -r simulations/pulse-wash/requirements.txt
export FIPY_SOLVERS=scipy OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg
"$py" -m unittest discover -s simulations -t .
"$py" -m simulations.verify --out "$out/comparison" --against analysis/results/pulse-wash.csv
"$py" -m simulations.snapshots "$out"/comparison/coupled-spatial-?d-n08-dt0p050-* --out "$out/images"
