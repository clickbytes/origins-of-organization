#!/usr/bin/env python3
"""Post-lock coordinate sensitivity; never replaces the original forecast."""
from __future__ import annotations

import csv
from pathlib import Path

from .surface_exchange import AGES, TIMES, fit_beta, read_curve, write_csv


def mae(beta, test):
    return sum(abs(-beta*t-test[t]) for t in TIMES)/len(TIMES)


def main():
    calibration = read_curve(Path("data/frantz_fig4_calibration.csv"), AGES)
    test = read_curve(Path("data/frantz_fig4_heldout_24h.csv"), (24.0,))[24.0]
    with Path("data/frantz_fig4_coordinate_audit.csv").open(newline="") as stream:
        anchors = list(csv.DictReader(stream))
    pixels = {}
    for row in anchors:
        age, time = float(row["age_h"]), float(row["time_h"])
        x, y = float(row["x_px"]), float(row["y_px"])
        inferred_time = (x-387)/79.3
        if abs(inferred_time-time) > .05 or (age, time) in pixels:
            raise ValueError("coordinate anchor outside its labelled time or duplicated")
        pixels[age, time] = (x, y)
    if set(pixels) != {(age, time) for age in (6.0, 12.0, 24.0) for time in (1.0, 2.0, 3.0)}:
        raise ValueError("nine specified anchors required")
    mapped = {(age, time): (100-y)/255 for (age, time), (x, y) in pixels.items()}
    corrected = {age: dict(curve) for age, curve in calibration.items()}
    corrected[12.0][1.0] = mapped[12.0, 1.0]
    restricted = {age: {time: mapped[age, time] for time in (1.0, 2.0, 3.0)}
                  for age in (6.0, 12.0)}
    low, high = [], []
    for age in (6.0, 12.0):
        for time in (1.0, 2.0, 3.0):
            x, y = pixels[age, time]
            t = (x-387)/79.3
            magnitude = (y-100)/255
            low.append((t-3/79.3, magnitude-3/255))
            high.append((t+3/79.3, magnitude+3/255))
    beta_lo = sum(t*v for t, v in low)/sum(t*t for t, _ in high)
    beta_hi = sum(t*v for t, v in high)/sum(t*t for t, _ in low)
    candidates = [beta_lo, beta_hi] + [-test[t]/t for t in TIMES if beta_lo <= -test[t]/t <= beta_hi]
    best_restricted_mae = min(mae(beta, test) for beta in candidates)
    original_beta = fit_beta(calibration)
    rows = [
        dict(case="original_locked_inputs", beta_log_units_h=original_beta,
             model_mae_log=mae(original_beta, test), reference_mae_log=sum(abs(calibration[12.0][t]-test[t]) for t in TIMES)/4,
             note="Original score, not refitted"),
        dict(case="only_12h_1h_marker_corrected", beta_log_units_h=fit_beta(corrected),
             model_mae_log=mae(fit_beta(corrected), test), reference_mae_log=sum(abs(corrected[12.0][t]-test[t]) for t in TIMES)/4,
             note="Post-lock one-marker coordinate substitution"),
        dict(case="raw_6h_12h_centers_1to3h", beta_log_units_h=fit_beta(restricted),
             model_mae_log=mae(fit_beta(restricted), test), reference_mae_log="",
             note="Post-lock alternate calibration, excludes square and overlapping 0.5 h traces"),
        dict(case="raw_centers_plus_minus_3px_best_possible", beta_log_units_h=f"{beta_lo:.9f}..{beta_hi:.9f}",
             model_mae_log=best_restricted_mae, reference_mae_log="",
             note="Conservative coordinate interval within restricted alternate calibration")]
    out = Path("analysis/results/surface-sensitivity.csv")
    write_csv(out, rows)
    print(f"wrote {out}; beta range {beta_lo:.9f}..{beta_hi:.9f}; best restricted MAE {best_restricted_mae:.9f}")


if __name__ == "__main__":
    main()
