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
        fields = {key: archive[key].copy() for key in ("times_s", *QUANTITIES)}
    times = fields["times_s"]
    if times.ndim != 1 or not np.issubdtype(times.dtype, np.number):
        raise ValueError(f"{root}: times_s must be a one-dimensional numeric array")
    for key in QUANTITIES:
        values = fields[key]
        if values.shape[0] != len(times) or values.ndim not in (4, 5):
            raise ValueError(f"{root}: {key} must have shape (time, label, y, x) or (time, label, z, y, x)")
        if values.shape[1] != 2 or not np.issubdtype(values.dtype, np.number):
            raise ValueError(f"{root}: {key} must contain numeric old/fresh labels")
    spatial_shapes = {fields[key].shape[2:] for key in QUANTITIES}
    if len(spatial_shapes) != 1:
        raise ValueError(f"{root}: substrate, product and uptake spatial shapes differ")
    if any(fields[key].shape != fields["substrate"].shape for key in QUANTITIES):
        raise ValueError(f"{root}: substrate, product and uptake shapes differ")
    scenario_dx(scenario, manifest)
    return {"path": root, "scenario": scenario, "manifest": manifest, "fields": fields}


def scenario_dx(scenario, manifest=None):
    """Return the uniform cell width in µm from the run manifest."""
    value = manifest.get("dx_um") if manifest is not None else None
    if value is None:
        raise ValueError("manifest.json must specify dx_um")
    dx = float(value)
    if not np.isfinite(dx) or dx <= 0:
        raise ValueError("manifest dx_um must be finite and positive")
    return dx


def physical_axes(spatial_shape, scenario, manifest=None):
    """Cell-center x/y coordinates in µm for arrays stored y,x or z,y,x."""
    dx = scenario_dx(scenario, manifest)
    ny, nx = spatial_shape[-2:]
    return (np.arange(nx, dtype=float) + 0.5) * dx, (np.arange(ny, dtype=float) + 0.5) * dx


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
        lo = min(float(np.nanmin(a)) for a in arrays)
        hi = max(float(np.nanmax(a)) for a in arrays)
        if not np.isfinite(lo) or not np.isfinite(hi):
            raise ValueError(f"non-finite values in {quantity}")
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

    for run in runs:
        fields = run["fields"]
        shape = fields["substrate"].shape[2:]
        x, y = physical_axes(shape, run["scenario"], run["manifest"])
        is_3d = len(shape) == 3
        nrows = len(QUANTITIES) * (2 if is_3d else 1)
        for ti, time_s in enumerate(fields["times_s"]):
            fig, axes = plt.subplots(nrows, 2, figsize=(9.2, 2.45 * nrows),
                                     squeeze=False, layout="constrained")
            row = 0
            for quantity in QUANTITIES:
                values = fields[quantity][ti]
                if is_3d:
                    views = (displayed_planes(values[0]), displayed_planes(values[1]))
                    view_names = [name for name, _ in views[0]]
                    for vi, view_name in enumerate(view_names):
                        for label_index, label in enumerate(LABELS):
                            plane = views[label_index][vi][1]
                            ax = axes[row + vi, label_index]
                            image = ax.imshow(plane, origin="lower", interpolation="nearest",
                                              extent=(0, len(x) * scenario_dx(run["scenario"], run["manifest"]),
                                                      0, len(y) * scenario_dx(run["scenario"], run["manifest"])),
                                              vmin=scales[quantity][0], vmax=scales[quantity][1],
                                              cmap="viridis", aspect="auto")
                            ax.set(xlabel="x (µm)", ylabel="y (µm)",
                                   title=f"{SPECIES[quantity]} · {label} · {view_name}")
                        fig.colorbar(image, ax=axes[row + vi, :].tolist(),
                                     label=f"{quantity} concentration (µM)", shrink=0.85)
                    row += 2
                else:
                    for label_index, label in enumerate(LABELS):
                        plane = values[label_index]
                        ax = axes[row, label_index]
                        image = ax.imshow(plane, origin="lower", interpolation="nearest",
                                          extent=(0, len(x) * scenario_dx(run["scenario"], run["manifest"]),
                                                  0, len(y) * scenario_dx(run["scenario"], run["manifest"])),
                                          vmin=scales[quantity][0], vmax=scales[quantity][1],
                                          cmap="viridis", aspect="auto")
                        ax.set(xlabel="x (µm)", ylabel="y (µm)",
                               title=f"{SPECIES[quantity]} · {label}")
                    fig.colorbar(image, ax=axes[row, :].tolist(),
                                 label=f"{quantity} concentration (µM)", shrink=0.85)
                    row += 1
            run_name = run["manifest"].get("run_id", run["manifest"].get("name", run["path"].name))
            fig.suptitle(f"{run_name} · t = {format(float(time_s), '.17g')} s")
            filename = f"{_safe_name(str(run_name))}_t{ti:04d}_{_safe_name(format(float(time_s), '.17g'))}s.png"
            dest = out / filename
            fig.savefig(dest, dpi=160)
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
