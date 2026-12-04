#!/usr/bin/env python3
"""Lock and replay the Frantz Fig. 4 old-label exchange forecast.

Lock reads calibration only. Replay scores a previously committed lock against a
separate age-24 curve and never refits its forecast.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from simulations.surface import ideal_replacement

AGES = (0.5, 6.0, 12.0)
TIMES = (0.5, 1.0, 2.0, 3.0)
DIGIT_Y = 0.04
DIGIT_T_H = 0.05
METHOD = "Frantz Fig4 four-time ideal replacement v1"
SOURCE_PDF_SHA256 = "ff0217183b5c7bb21aa446b2e80914ef9e57afc236d9b734fd7ebfdf7059a6c8"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_curve(path, expected_ages):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or set(rows[0]) != {"age_h", "time_h", "log_ratio"}:
        raise ValueError(f"{path}: expected age_h,time_h,log_ratio")
    curves = {age: {} for age in expected_ages}
    for row in rows:
        age, time, value = (float(row[k]) for k in ("age_h", "time_h", "log_ratio"))
        if age not in curves or time not in TIMES or time in curves[age] or not math.isfinite(value):
            raise ValueError(f"{path}: unexpected or repeated age/time/value")
        curves[age][time] = value
    if any(set(curve) != set(TIMES) for curve in curves.values()):
        raise ValueError(f"{path}: each required age needs exactly four fixed times")
    return curves


def fit_beta(curves):
    points = [(time, value) for curve in curves.values() for time, value in curve.items()]
    return max(0.0, -sum(t*y for t, y in points) / sum(t*t for t, _ in points))


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def lock(calibration, out, *, quiet=False):
    curves = read_curve(calibration, AGES)
    beta = fit_beta(curves)
    by_age = {str(age): fit_beta({age: curves[age]}) for age in AGES}
    halfwidth = DIGIT_Y + max(by_age.values()) * DIGIT_T_H
    rows = []
    for time in TIMES:
        values = [-rate*time for rate in by_age.values()]
        rows.append(dict(time_h=time, model_log=-beta*time,
                         envelope_low=min(values)-halfwidth,
                         envelope_high=max(values)+halfwidth,
                         reference_12h_log=curves[12.0][time]))
    # Base 10 is solely an explicit convention for the conditional amount ledger.
    # All fitting and scoring stays in the source's unspecified plotted log units.
    conditional_koff_s = beta*math.log(10)/3600
    ledger = ideal_replacement([t*3600 for t in (0.0, *TIMES)], conditional_koff_s, 1.0)
    out.mkdir(parents=True, exist_ok=False)
    write_csv(out / "forecast.csv", rows)
    write_csv(out / "conditional_ledger.csv", ledger)
    manifest = dict(method=METHOD, calibration_file=str(calibration),
                    calibration_sha256=sha(calibration), ages_h=AGES, times_h=TIMES,
                    beta_log_units_h=beta, beta_by_age_log_units_h=by_age,
                    digitization_log_bound=DIGIT_Y, digitization_time_bound_h=DIGIT_T_H,
                    effective_log_digitization_bound=halfwidth,
                    envelope_extra_log=halfwidth, numerical_error_log=0.0,
                    score_threshold_log=max(0.05, 2*halfwidth),
                    source_pdf_sha256=SOURCE_PDF_SHA256,
                    source_doi="10.1021/ma00087a025",
                    log_base="unspecified in source; base 10 assumed only for conditional ledger",
                    conditional_koff_s=conditional_koff_s,
                    baseline="12-hour calibration trace at the same four times",
                    reference_curve=[curves[12.0][t] for t in TIMES],
                    predictions=rows, initial_old_wall_amol_for_ledger=1.0,
                    heldout="complete 24-hour Fig. 4 preparation, not read by this command",
                    revision=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
    (out / "forecast.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if not quiet:
        print(f"locked beta={beta:.9f} plotted log units/h; forecast={out / 'forecast.json'}")


def svg_plot(path, rows):
    width, height = 700, 430
    left, right, top, bottom = 85, 680, 30, 375
    vals = [float(row[k]) for row in rows for k in
            ("model_log", "envelope_low", "envelope_high", "reference_12h_log", "heldout_log")]
    ymin = min(-0.2, math.floor(min(vals)*5)/5-0.1)
    ymax = max(0.1, math.ceil(max(vals)*5)/5+0.1)
    x = lambda t: left+(right-left)*t/3.2
    y = lambda v: bottom-(bottom-top)*(v-ymin)/(ymax-ymin)
    poly = " ".join(f"{x(r['time_h']):.1f},{y(r['envelope_low']):.1f}" for r in rows)
    poly += " " + " ".join(f"{x(r['time_h']):.1f},{y(r['envelope_high']):.1f}" for r in reversed(rows))
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<path d="M {left} {top} V {bottom} H {right}" fill="none" stroke="#333"/>',
             f'<polygon points="{poly}" fill="#cfe2e6" opacity="0.75"/>']
    tick = math.ceil(ymin*2)/2
    while tick <= ymax + 1e-9:
        yy = y(tick)
        lines.append(f'<path d="M {left-5} {yy:.1f} H {right}" stroke="#d6d6d6" stroke-width="0.7"/>')
        lines.append(f'<text x="{left-10}" y="{yy+4:.1f}" text-anchor="end" font-size="12">{tick:.1f}</text>')
        tick += 0.5
    for field, color, dash in (("model_log", "#0a7187", ""),
                               ("reference_12h_log", "#9b6824", ' stroke-dasharray="6 4"'),
                               ("heldout_log", "#be3c40", "")):
        pts = " ".join(f"{x(r['time_h']):.1f},{y(r[field]):.1f}" for r in rows)
        lines.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5"{dash}/>')
        for r in rows:
            lines.append(f'<circle cx="{x(r["time_h"]):.1f}" cy="{y(r[field]):.1f}" r="3" fill="{color}"/>')
    for t in (0, 1, 2, 3):
        lines.append(f'<text x="{x(t):.1f}" y="398" text-anchor="middle" font-size="13">{t}</text>')
    lines += ['<text x="350" y="424" text-anchor="middle" font-size="14">Time after exchange (h)</text>',
              '<text x="14" y="20" font-size="13">log(Γ/Γ₀), plotted units</text>',
              '<text x="102" y="48" fill="#0a7187" font-size="13">one-rate model</text>',
              '<text x="260" y="48" fill="#9b6824" font-size="13">12 h reference</text>',
              '<text x="400" y="48" fill="#be3c40" font-size="13">held-out 24 h</text>',
              '<text x="535" y="48" fill="#6b8085" font-size="13">calibration envelope</text>', '</svg>']
    path.write_text("\n".join(lines) + "\n")


def replay(locked, calibration, test, out):
    forecast = json.loads(locked.read_text())
    if forecast["method"] != METHOD or forecast["calibration_sha256"] != sha(calibration):
        raise ValueError("forecast method or calibration bytes differ from locked input")
    # Reconstruct the calibration-only lock before opening the test extraction.
    with tempfile.TemporaryDirectory() as scratch:
        regenerated_dir = Path(scratch) / "lock"
        lock(calibration, regenerated_dir, quiet=True)
        regenerated = json.loads((regenerated_dir / "forecast.json").read_text())
        for key in forecast:
            if key not in ("revision", "calibration_file") and regenerated[key] != forecast[key]:
                raise ValueError(f"committed forecast differs from calibration replay: {key}")
        for name in ("forecast.csv", "conditional_ledger.csv"):
            with (regenerated_dir / name).open(newline="") as generated_stream, (locked.parent / name).open(newline="") as committed_stream:
                if list(csv.DictReader(generated_stream)) != list(csv.DictReader(committed_stream)):
                    raise ValueError(f"committed {name} differs from calibration replay")
    curves = read_curve(calibration, AGES)
    if not math.isclose(fit_beta(curves), forecast["beta_log_units_h"], rel_tol=0, abs_tol=1e-14):
        raise ValueError("locked parameter does not match calibration")
    heldout = read_curve(test, (24.0,))[24.0]
    rows = [{**forecast["predictions"][i], "heldout_log": heldout[t]}
            for i, t in enumerate(TIMES)]
    model_mae = sum(abs(r["model_log"]-r["heldout_log"]) for r in rows)/len(rows)
    reference_mae = sum(abs(r["reference_12h_log"]-r["heldout_log"]) for r in rows)/len(rows)
    threshold = max(0.05, 2*forecast["effective_log_digitization_bound"] + forecast["numerical_error_log"])
    verdict = ("agrees at prespecified resolution" if model_mae <= 0.05 else
               "visible curve-level miss" if model_mae > threshold else "unresolved at extraction precision")
    out.mkdir(parents=True, exist_ok=False)
    write_csv(out / "comparison.csv", rows)
    shutil.copyfile(locked, out / "forecast.json")
    write_csv(out / "forecast.csv", forecast["predictions"])
    shutil.copyfile(locked.parent / "conditional_ledger.csv", out / "conditional_ledger.csv")
    svg_plot(out / "comparison.svg", rows)
    score = dict(method=METHOD, lock_sha256=sha(locked), test_sha256=sha(test),
                 times_h=TIMES, n_points=4, model_mae_log=model_mae,
                 reference_12h_mae_log=reference_mae, threshold_log=threshold,
                 points_in_calibration_envelope=sum(r["envelope_low"] <= r["heldout_log"] <= r["envelope_high"] for r in rows),
                 verdict=verdict,
                 scientific_decision="Unresolved under the prespecified inadequate-extraction clause: an independent post-lock source check found a calibration marker outside the claimed digitization bound. The numerical verdict and original lock remain unchanged.",
                 limit="One published preparation curve, four correlated times; experimental variability is unreported.")
    (out / "score.json").write_text(json.dumps(score, indent=2) + "\n")
    print(json.dumps(score, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("lock")
    p.add_argument("--calibration", type=Path, default=Path("data/frantz_fig4_calibration.csv"))
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("replay")
    p.add_argument("--locked", type=Path, required=True)
    p.add_argument("--calibration", type=Path, default=Path("data/frantz_fig4_calibration.csv"))
    p.add_argument("--test", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "lock":
        lock(args.calibration, args.out)
    else:
        replay(args.locked, args.calibration, args.test, args.out)


if __name__ == "__main__":
    main()
