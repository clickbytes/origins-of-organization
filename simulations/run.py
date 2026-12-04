"""Replay a labelled chamber scenario with one finite-volume backend."""
import argparse
import csv
import hashlib
import json
import math
import os
import platform
import subprocess
import tempfile
from importlib.metadata import version
from pathlib import Path

import numpy as np

from . import processes
from .scenario import validate

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("old", "fresh")
AMOL_PER_UM3_UM = 0.001


def revision():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    return {"commit": git("rev-parse", "HEAD"),
            "simulation_sources_dirty": bool(git("status", "--porcelain", "--", "simulations"))}


def simulate(scenario, backend, out, *, source_bytes=None):
    """Write one complete run. The API accepts the same JSON object as the CLI."""
    validate(scenario)
    if backend == "reference":
        from .reference import Transport
    elif backend == "fipy":
        from .fipy_backend import Transport
    else:
        raise ValueError(f"unsupported backend {backend!r}")
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"output must be a new or empty directory: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = source_bytes if source_bytes is not None else (json.dumps(scenario, indent=2) + "\n").encode()
    if json.loads(raw) != scenario:
        raise ValueError("source bytes do not match the scenario")
    # Publish only complete runs. Renaming over a concurrently completed run fails.
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "run"
        stage.mkdir()
        (stage / "scenario.json").write_bytes(raw)
        manifest = integrate(scenario, backend, Transport, stage)
        manifest["scenario_sha256"] = hashlib.sha256(raw).hexdigest()
        manifest.update(revision())
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
        os.replace(stage, out)
    return manifest


def integrate(s, backend, transport_class, out):
    g, tr = s["geometry"], s["transport"]
    dim = g["dimension"]
    counts_xyz = ([g["cells_per_axis"]] * dim if "cells_per_axis" in g
                  else g["cells_xyz"])
    shape = tuple(reversed(counts_xyz))
    lengths_xyz = ([g["side_um"]] * dim if dim == 2
                   else [g["side_um"], g["side_um"], g["depth_um"]])
    cell_sizes = tuple(length / count for length, count in
                       zip(reversed(lengths_xyz), reversed(counts_xyz)))
    dx = cell_sizes[-1]
    volume = g["side_um"] ** 2 * g["depth_um"]
    cell_volume = volume / math.prod(counts_xyz)
    cell_amount = cell_volume * AMOL_PER_UM3_UM
    velocity = tr["flow_um3_s"] / (g["side_um"] * g["depth_um"])
    diffusion = tr["diffusion_um2_s"]
    scheme = tr.get("advection_scheme", "upwind")
    engine = transport_class(shape, cell_sizes, g["depth_um"], velocity, diffusion, scheme)
    dt_limit = s["numerics"]["max_dt_s"]
    rate = abs(velocity) / dx
    for cell_count, cell_size in zip(shape, cell_sizes):
        if cell_count > 1:
            rate += 2 * diffusion / cell_size**2
    if rate:
        dt_limit = min(dt_limit, 0.95 / rate)
    if "uptake" in s["processes"]:
        uptake = s["processes"]["uptake"]
        if uptake["vmax_uM_s"]:
            dt_limit = min(dt_limit, 0.95 * uptake["km_uM"] / uptake["vmax_uM_s"])

    mobile = np.zeros((2, 2, *shape))
    initial_c = np.array([s["initial_uM"][label] for label in LABELS])
    for i, concentration in enumerate(initial_c):
        mobile[0, i].fill(concentration)
    retained = np.zeros_like(mobile[0])
    initial = initial_c * (volume * AMOL_PER_UM3_UM)
    inflow, outflow = np.zeros((2, 2)), np.zeros((2, 2))
    converted = np.zeros(2)
    cell_axes = tuple(range(1, dim + 1))
    fields = {name: [] for name in ("substrate", "product", "uptake")}
    observations = s["observations_s"]
    rows = []

    def inventory():
        return np.array([a.sum(axis=cell_axes) * cell_amount for a in (*mobile, retained)])

    def observe(t, stored):
        for i, label in enumerate(LABELS):
            rows.append(dict(time_s=t, label=label, initial_amol=initial[i],
                             in_amol=inflow[:, i].sum(), substrate_amol=stored[0, i],
                             product_amol=stored[1, i], uptake_amol=stored[2, i],
                             out_amol=outflow[:, i].sum(), out_substrate_amol=outflow[0, i],
                             out_product_amol=outflow[1, i], converted_amol=converted[i]))
        for name, a in zip(fields, (*mobile, retained)):
            fields[name].append(a.copy())

    observe(0, inventory())
    reference_dose = volume * AMOL_PER_UM3_UM  # uniform 1 µM reference
    max_rel = max_empty = 0.
    mixed = g["mode"] == "mixed" and not s["processes"]
    max_mixed_error = 0. if mixed else None
    exact = initial_c.copy()
    phase_idx = 0
    start = 0.
    intervals = []
    feed = np.zeros((2, 2))
    events = sorted(set(observations[1:]) | {p["until_s"] for p in s["inlet"]})
    for end in events:
        phase = s["inlet"][phase_idx]
        feed[0] = phase["old_uM"], phase["fresh_uM"]
        steps = math.ceil((end - start) / dt_limit)
        dt = (end - start) / steps
        intervals.append(dict(start_s=start, end_s=end, steps=steps, dt_s=dt))
        for step in range(1, steps + 1):
            entered, left = engine.step(mobile, feed, dt)
            inflow += entered
            outflow += left
            extent = processes.advance(mobile, retained, s["processes"], dt)
            if extent is not None:
                converted += extent.sum(axis=cell_axes) * cell_amount
            stored = inventory()
            supplied = initial + inflow.sum(axis=0)
            residual = abs(supplied - stored.sum(axis=0) - outflow.sum(axis=0))
            if not np.all(np.isfinite(residual)):
                raise ArithmeticError("nonfinite material balance")
            for i, available in enumerate(supplied):
                if available > 0:
                    max_rel = max(max_rel, float(residual[i] / available))
                else:
                    max_empty = max(max_empty, float(residual[i]))
            if mixed:
                expected = feed[0] + (exact - feed[0]) * math.exp(
                    -tr["flow_um3_s"] / volume * (step * dt))
                error = abs(mobile[0].reshape(2) - expected).max()
                max_mixed_error = max(max_mixed_error, float(error))
        if mixed:
            exact = expected
        if end in observations:
            observe(end, stored)
        if end == phase["until_s"]:
            phase_idx += 1
        start = end
    with (out / "ledger.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    np.savez_compressed(out / "fields.npz", times_s=np.array(observations), **fields)
    deps = ["numpy"]
    if backend == "fipy":
        deps.extend(("FiPy", "scipy"))
    return dict(format_version=1, backend=backend, python=platform.python_version(),
                dependencies={p: version(p) for p in deps}, shape=shape,
                advection_scheme=scheme,
                cells_xyz=counts_xyz, cell_sizes_um=cell_sizes, dx_um=dx,
                depth_um=g["depth_um"], volume_um3=volume, cell_volume_um3=cell_volume,
                reference_dose_amol=reference_dose, axes=("z,y,x" if dim == 3 else "y,x"),
                labels=LABELS, intervals=intervals, seed=None,
                update_order=["transport", "conversion", "uptake"],
                max_balance_relative=max_rel, max_empty_balance_amol=max_empty,
                max_mixed_error_uM=max_mixed_error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--backend", choices=("reference", "fipy"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = args.scenario.read_bytes()
        simulate(json.loads(raw), args.backend, args.out, source_bytes=raw)
    except (ValueError, OSError, ImportError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
