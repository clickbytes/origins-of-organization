"""Render saved labelled simulation fields without rerunning a solver."""

import argparse
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

QUANTITIES = ("substrate", "product", "uptake")
LABELS = ("old", "fresh")
SPECIES = {"substrate": "A substrate", "product": "P product", "uptake": "A uptake"}


def load_run(run_path):
    """Load only the persisted field archive and its two JSON descriptors."""
    root = Path(run_path)
    with (root / "scenario.json").open(encoding="utf-8") as stream:
        scenario = json.load(stream)
    with (root / "manifest.json").open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    with np.load(root / "fields.npz", allow_pickle=False) as archive:
        fields = {key: archive[key] for key in ("times_s", *QUANTITIES)}
    times = fields["times_s"]
    if times.ndim != 1 or not np.issubdtype(times.dtype, np.number):
        raise ValueError(f"{root}: times_s must be a one-dimensional numeric array")
    for key in QUANTITIES:
        values = fields[key]
        if values.shape[0] != len(times) or values.ndim not in (4, 5):
            raise ValueError(f"{root}: {key} must have shape (time, label, y, x) or (time, label, z, y, x)")
        if values.shape[1] != 2 or not np.issubdtype(values.dtype, np.number):
            raise ValueError(f"{root}: {key} must contain numeric old/fresh labels")
    if any(fields[key].shape != fields["substrate"].shape for key in QUANTITIES):
        raise ValueError(f"{root}: substrate, product and uptake shapes differ")
    if times.tolist() != scenario["observations_s"]:
        raise ValueError(f"{root}: scenario and field times differ")
    dx = float(manifest["dx_um"])
    if not np.isfinite(dx) or dx <= 0:
        raise ValueError(f"{root}: manifest dx_um must be finite and positive")
    return {"path": root, "manifest": manifest, "fields": fields, "dx": dx}


def physical_extent(shape, dx):
    """Bounds of cell edges for arrays stored y,x or z,y,x."""
    ny, nx = shape[-2:]
    return (0, nx * dx, 0, ny * dx)


def displayed_planes(values):
    """Return (view label, y,x plane) pairs for a time/label field."""
    if values.ndim == 2:
        return [("plane", values)]
    if values.ndim != 3:
        raise ValueError("field must be y,x or z,y,x")
    nz = values.shape[0]
    return [(f"mid-plane z index {nz // 2}", values[nz // 2]),
            ("depth mean", values.mean(axis=0))]


def common_scales(runs):
    """Compute one min/max pair per quantity across all runs, times and labels."""
    scales = {}
    for quantity in QUANTITIES:
        arrays = [run["fields"][quantity] for run in runs]
        if any(not np.isfinite(a).all() for a in arrays):
            raise ValueError(f"non-finite values in {quantity}")
        lo = min(float(np.min(a)) for a in arrays)
        hi = max(float(np.max(a)) for a in arrays)
        if lo == hi:
            pad = max(abs(lo) * 0.01, 1e-12)
            lo, hi = lo - pad, hi + pad
        scales[quantity] = (lo, hi)
    return scales


def _safe_name(value):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("_") or "run"


def render_runs(run_paths, out_dir):
    """Write one static PNG per run and saved time; return scales and paths."""
    runs = [load_run(path) for path in run_paths]
    if not runs:
        raise ValueError("at least one run is required")
    scales = common_scales(runs)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []

    for run_index, run in enumerate(runs):
        fields = run["fields"]
        shape = fields["substrate"].shape[2:]
        extent = physical_extent(shape, run["dx"])
        nrows = len(QUANTITIES) * (2 if len(shape) == 3 else 1)
        title = f"{run['manifest']['backend']} · {len(shape)}D · {run['path'].name}"
        for ti, time_s in enumerate(fields["times_s"]):
            fig, axes = plt.subplots(nrows, 2, figsize=(7.8, 2.8 * nrows),
                                     squeeze=False, layout="constrained")
            row = 0
            for quantity in QUANTITIES:
                old, fresh = fields[quantity][ti]
                for pair in zip(displayed_planes(old), displayed_planes(fresh)):
                    for ax, label, (view, plane) in zip(axes[row], LABELS, pair):
                        image = ax.imshow(plane, origin="lower", interpolation="nearest",
                                          extent=extent, vmin=scales[quantity][0],
                                          vmax=scales[quantity][1], cmap="viridis")
                        ax.set(xlabel="x (µm)", ylabel="y (µm)",
                               title=f"{SPECIES[quantity]} · {label} · {view}")
                    fig.colorbar(image, ax=axes[row].tolist(), label="µM", shrink=0.85)
                    row += 1
            stamp = str(float(time_s)).removesuffix(".0")
            fig.suptitle(f"{title} · t = {stamp} s")
            filename = f"{run_index}-{_safe_name(run['path'].name)}_t{ti:04d}_{stamp}s.png"
            dest = out / filename
            fig.savefig(dest, dpi=120)
            plt.close(fig)
            written.append(dest)
    return scales, written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", help="run directories containing fields.npz and JSON descriptors")
    parser.add_argument("--out", required=True, help="directory for static PNG snapshots")
    args = parser.parse_args(argv)
    scales, written = render_runs(args.runs, args.out)
    print(f"wrote {len(written)} images to {args.out}")
    for quantity, (lo, hi) in scales.items():
        print(f"{quantity}: shared scale [{lo:.8g}, {hi:.8g}] µM")


if __name__ == "__main__":
    main()
