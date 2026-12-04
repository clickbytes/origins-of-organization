"""Compare anisotropic pulse-wash meshes against a continuum reference.

Run from the repository root with
``python3 simulations/pulse-wash/resolution.py analysis/results/resolution-pilot``.
NumPy, SciPy, and FiPy are required. The output directory must be new.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from simulations.run import simulate  # noqa: E402


OUTPUT = Path(sys.argv[1])
OUTPUT.mkdir(parents=True, exist_ok=False)
SCENARIO_PATH = ROOT / "simulations/pulse-wash/scenario.json"
SCENARIO_BYTES = SCENARIO_PATH.read_bytes()
BASE = json.loads(SCENARIO_BYTES)
TIMES = BASE["observations_s"]
N_BINS = 32

with (ROOT / "analysis/results/continuum-pulse-wash.csv").open() as stream:
    continuum_rows = list(csv.DictReader(stream))
exact = np.array(
    [[float(row["old_uM"]), float(row["fresh_uM"])] for row in continuum_rows]
).reshape(len(TIMES), N_BINS, 2)


solutions = {}


def run_case(dimension: int, nx: int, scheme: str, backend: str,
             requested_dt_s: float = 0.01) -> dict:
    scenario = json.loads(SCENARIO_BYTES)
    geometry = scenario["geometry"]
    geometry.pop("cells_per_axis")
    geometry["dimension"] = dimension
    counts_xyz = [nx, 8] if dimension == 2 else [nx, 8, 8]
    geometry["cells_xyz"] = counts_xyz
    scenario["transport"]["advection_scheme"] = scheme
    scenario["numerics"]["max_dt_s"] = requested_dt_s
    scenario_bytes = (json.dumps(scenario, indent=2) + "\n").encode()

    if nx % N_BINS:
        raise ValueError("axial grid must divide evenly into the 32 observation bins")
    with TemporaryDirectory() as temporary:
        out = Path(temporary) / "run"
        start = perf_counter()
        manifest = simulate(scenario, backend, out, source_bytes=scenario_bytes)
        elapsed = perf_counter() - start
        with np.load(out / "fields.npz") as archive:
            substrate = archive["substrate"]
        transverse_axes = tuple(range(2, substrate.ndim - 1))
        axial = substrate.mean(axis=transverse_axes) if transverse_axes else substrate
        bins = axial.reshape(len(TIMES), 2, N_BINS, nx // N_BINS).mean(axis=-1)
        observed = bins.transpose(0, 2, 1)
        solution_key = (dimension, nx, scheme, backend, requested_dt_s)
        solutions[solution_key] = observed
        error = float(np.abs(observed - exact).max())
        minimum = float(substrate.min())
        assert manifest["max_balance_relative"] < 1e-10
        assert minimum >= -1e-10
        return {
            "backend": backend,
            "dimension": dimension,
            "cells_xyz": ",".join(map(str, counts_xyz)),
            "axial_cells": nx,
            "total_cells": int(np.prod(counts_xyz)),
            "scheme": scheme,
            "requested_dt_s": requested_dt_s,
            "scenario_sha256": hashlib.sha256(scenario_bytes).hexdigest(),
            "max_dt_s": max(interval["dt_s"] for interval in manifest["intervals"]),
            "max_error_uM": error,
            "max_backend_difference_uM": None,
            "max_difference_to_dt005_uM": None,
            "max_difference_to_dt0025_uM": None,
            "max_difference_to_coarser_nx_uM": None,
            "minimum_uM": minimum,
            "max_balance_relative": manifest["max_balance_relative"],
            "wall_s": elapsed,
        }


rows = []
for nx in (32, 64, 128):
    schemes = ("upwind",) if nx == 32 else ("upwind", "centered")
    for scheme in schemes:
        for backend in ("reference", "fipy"):
            rows.append(run_case(2, nx, scheme, backend))
for scheme in ("upwind", "centered"):
    for backend in ("reference", "fipy"):
        rows.append(run_case(3, 128, scheme, backend))
for dimension in (2, 3):
    for backend in ("reference", "fipy"):
        rows.append(run_case(dimension, 128, "centered", backend, 0.005))
        rows.append(run_case(dimension, 128, "centered", backend, 0.0025))

paired = {}
for row in rows:
    key = (row["dimension"], row["axial_cells"], row["scheme"], row["requested_dt_s"])
    paired.setdefault(key, []).append(row["max_error_uM"])
for key, errors in paired.items():
    assert len(errors) == 2 and abs(errors[0] - errors[1]) < 1e-10, (key, errors)
    dimension, nx, scheme, requested_dt = key
    reference = solutions[(dimension, nx, scheme, "reference", requested_dt)]
    fipy = solutions[(dimension, nx, scheme, "fipy", requested_dt)]
    backend_difference = float(np.abs(reference - fipy).max())
    assert backend_difference < 1e-10, (key, backend_difference)
    for row in rows:
        if (row["dimension"], row["axial_cells"], row["scheme"], row["requested_dt_s"]) != key:
            continue
        backend = row["backend"]
        row["max_backend_difference_uM"] = backend_difference
        current = solutions[(dimension, nx, scheme, backend, requested_dt)]
        for dt, column in ((0.005, "max_difference_to_dt005_uM"),
                            (0.0025, "max_difference_to_dt0025_uM")):
            refined = solutions.get((dimension, nx, scheme, backend, dt))
            if refined is not None:
                row[column] = float(np.abs(current - refined).max())
        if dimension == 2 and requested_dt == 0.01 and nx == 128 and scheme == "centered":
            coarser = solutions[(dimension, 64, scheme, backend, 0.01)]
            row["max_difference_to_coarser_nx_uM"] = float(np.abs(current - coarser).max())

with (OUTPUT / "comparison.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)

manifest = {
    "commit": __import__("subprocess").check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip(),
    "scenario_sha256": hashlib.sha256(SCENARIO_BYTES).hexdigest(),
    "continuum_sha256": hashlib.sha256(
        (ROOT / "analysis/results/continuum-pulse-wash.csv").read_bytes()
    ).hexdigest(),
    "metric": "maximum absolute difference in old/fresh concentrations averaged over 32 axial bins and six observation times",
    "feed_dose_amol": 1.0,
    "step_request_s": 0.01,
    "continuum_method": "finite-bin Laplace transfer solution, Talbot inversion at degrees 56 and 80",
    "rows": len(rows),
}
(OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, indent=2))
