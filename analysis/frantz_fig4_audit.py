"""Conservative coordinate conversion and locked-forecast scoring for Figure 4.

This module intentionally does not fit curves. Pixel bounds are propagated by
evaluating endpoint combinations and interpolation is limited to bracketing
markers. See data/frantz_fig4_audit/tool-interface.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
from fractions import Fraction
from pathlib import Path

AGES = ("0.5", "6", "12", "24")
TIMES = ("0.5", "1", "2", "3")
CSV_FIELDS = ("age_h", "time_h", "log_low", "log_nominal", "log_high", "status", "point_ids")


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON {path}: {exc}") from exc


def _fraction(value, label):
    try:
        result = Fraction(str(value))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(float(result)):
        raise ValueError(f"{label} must be finite")
    return result


def _outward(value: Fraction, upper=False):
    scaled = value * 10**12
    n, d = scaled.numerator, scaled.denominator
    units = -((-n) // d) if upper else n // d
    sign = "-" if units < 0 else ""
    magnitude = abs(units)
    return f"{sign}{magnitude // 10**12}.{magnitude % 10**12:012d}"


def _check_sources(reading, reading_path):
    sources = reading.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("sources must be a non-empty list with SHA-256 values")
    for source in sources:
        p = (reading_path.parent / source["path"]).resolve()
        if not p.is_file():
            raise ValueError(f"source file missing: {source['path']}")
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if source.get("sha256") != digest:
            raise ValueError(f"source SHA-256 mismatch: {source['path']}")


def _axis(reading, key):
    rows = reading.get("axes", {}).get(key)
    if not isinstance(rows, list) or len(rows) < 2:
        raise ValueError(f"axes.{key} needs at least two labeled ticks")
    parsed = []
    for row in rows:
        v = _fraction(row.get("value"), f"axes.{key}.value")
        lo, hi = _fraction(row.get("low"), "axis low"), _fraction(row.get("high"), "axis high")
        if lo > hi:
            raise ValueError("axis pixel bounds are reversed")
        parsed.append((v, lo, hi))
    parsed.sort(key=lambda t: t[0])
    if len({v for v, _, _ in parsed}) != len(parsed):
        raise ValueError(f"duplicate axes.{key} tick")
    # Endpoint pixel intervals must preserve the direction of the labeled axis.
    for (v0, l0, h0), (v1, l1, h1) in zip(parsed, parsed[1:]):
        if key == "x" and (v1 <= v0 or l1 <= h0):
            raise ValueError("x axis must increase rightward")
        if key == "y" and (v1 <= v0 or h1 >= l0):
            raise ValueError("y axis must increase upward (pixel y decreases)")
    # Fit from extreme labeled values; intermediate ticks are a consistency check.
    v0, l0, h0 = parsed[0]
    v1, l1, h1 = parsed[-1]
    px0, px1 = (l0 + h0) / 2, (l1 + h1) / 2
    if px0 == px1:
        raise ValueError(f"axes.{key} has degenerate endpoints")
    slope = (v1 - v0) / (px1 - px0)
    intercept = v0 - slope * px0
    if (key == "x" and slope <= 0) or (key == "y" and slope >= 0):
        raise ValueError(f"axes.{key} orientation is invalid")
    for v, lo, hi in parsed[1:-1]:
        predicted = (v - intercept) / slope
        if predicted < lo or predicted > hi:
            raise ValueError(f"axes.{key} intermediate tick conflicts with endpoint calibration")
    # Calibration uncertainty comes from choosing any endpoint within its box.
    return parsed, (v0, v1)


def _pixel_to_value(px, parsed, value_range):
    # Enumerate endpoint locations. This is exact rational arithmetic.
    lo_v, hi_v = value_range
    p0, p1 = parsed[0], parsed[-1]
    outcomes = []
    for a, b in itertools.product((p0[1], p0[2]), (p1[1], p1[2])):
        if a == b:
            continue
        outcomes.append(lo_v + (px - a) * (hi_v - lo_v) / (b - a))
    if not outcomes:
        raise ValueError("degenerate axis calibration")
    return min(outcomes), max(outcomes)


def _marker_pixel_interval(marker, axis):
    lo, hi = _fraction(marker[f"{axis}_low"], f"marker {axis}_low"), _fraction(marker[f"{axis}_high"], f"marker {axis}_high")
    if lo > hi:
        raise ValueError(f"marker {marker.get('id')} has reversed {axis} bounds")
    return lo, hi


def _interp_pair(a, b, target):
    """Return conservative value interval for uncertain x/y endpoint boxes."""
    alo, ahi = a["x"]
    blo, bhi = b["x"]
    yvals = []
    ax = {alo, ahi}
    bx = {blo, bhi}
    if alo <= target <= ahi:
        ax.add(target)
    if blo <= target <= bhi:
        bx.add(target)
    for xa, xb, ya, yb in itertools.product(ax, bx, a["y"], b["y"]):
        if xa < xb and xa <= target <= xb:
            yvals.append(ya + (target - xa) * (yb - ya) / (xb - xa))
    if not yvals:
        return None
    return min(yvals), max(yvals)


def _estimate(points, target):
    """Enclose all potentially adjacent interpretations; None means unsupported."""
    usable = [p for p in points if p.get("x") is not None and p.get("y") is not None]
    mandatory = [p for p in usable if not p.get("optional", False)]
    supported = any(p["x"][0] == target == p["x"][1] for p in mandatory) or (
        any(p["x"][1] <= target for p in mandatory) and
        any(p["x"][0] >= target for p in mandatory))
    if not supported:
        return None
    for p in points:
        if p.get("y") is not None:
            continue
        if p.get("x") is None:
            return None
        lo, hi = p["x"]
        if lo <= target <= hi:
            return None
        # An unknown endpoint is harmless only behind a guaranteed readable
        # marker separating its entire position range from the target.
        if hi < target and not any(hi < q["x"][0] and q["x"][1] <= target for q in mandatory):
            return None
        if lo > target and not any(target <= q["x"][0] and q["x"][1] < lo for q in mandatory):
            return None
    intervals = [(p["y"], p.get("id", "point")) for p in usable if p["x"][0] <= target <= p["x"][1]]
    for a, b in itertools.permutations(usable, 2):
        if not (a["x"][0] <= target <= b["x"][1]):
            continue
        # Keep a superset of every feasible adjacency when boxes overlap;
        # a guaranteed intervening mandatory marker forbids the segment.
        if any(q is not a and q is not b and a["x"][1] < q["x"][0]
               and q["x"][1] < b["x"][0] for q in mandatory):
            continue
        interval = _interp_pair(a, b, target)
        if interval is not None:
            intervals.append((interval, a.get("id", "point") + "+" + b.get("id", "point")))
    if not intervals:
        return None
    return (min(v[0] for v, _ in intervals), max(v[1] for v, _ in intervals),
            sorted({pid for _, pid in intervals}))


def interpolation_envelope(points, time_low, time_high):
    """Conservative adjacent-segment envelope over a closed time window.

    Points carry rational x/y pairs, optional membership, and optional ids.
    Unknown ordinates carry y=None. Return None if any part is unsupported.
    """
    tl, th = Fraction(time_low), Fraction(time_high)
    if tl > th:
        raise ValueError("time interval bounds are reversed")
    targets = {tl, th}
    for point in points:
        if point.get("x") is not None:
            targets.update(t for t in point["x"] if tl <= t <= th)
    estimates = [_estimate(points, t) for t in targets]
    if any(v is None for v in estimates):
        return None
    return min(v[0] for v in estimates), max(v[1] for v in estimates)


def map_reading(reading_path: Path, out: Path):
    if out.exists():
        raise ValueError(f"refusing existing output directory: {out}")
    reading = _read_json(reading_path)
    if reading.get("schema") != "frantz-annotations/1":
        raise ValueError("unsupported annotation schema")
    _check_sources(reading, reading_path)
    xaxis, xrange = _axis(reading, "x")
    yaxis, yrange = _axis(reading, "y")
    series = reading.get("series")
    if not isinstance(series, dict) or set(series) != set(AGES):
        raise ValueError("series must identify exactly the four ages")
    markers = reading.get("markers")
    if not isinstance(markers, list):
        raise ValueError("markers must be a list")
    ids = set()
    prepared = {age: [] for age in AGES}
    mapped = []
    for m in markers:
        mid = m.get("id")
        if not mid or mid in ids:
            raise ValueError("marker IDs must be non-empty and unique")
        ids.add(mid)
        status = m.get("status")
        if status not in {"visible", "overlap", "clipped", "unreadable"}:
            raise ValueError(f"marker {mid}: invalid status")
        ages = m.get("series")
        if not isinstance(ages, list) or not ages or any(str(age) not in AGES for age in ages):
            raise ValueError(f"marker {mid}: series must be a non-empty list of known ages")
        if status in {"clipped", "unreadable"}:
            try:
                xp = _marker_pixel_interval(m, "x")
                endpoints = (_pixel_to_value(xp[0], xaxis, xrange), _pixel_to_value(xp[1], xaxis, xrange))
                xv = (min(v[0] for v in endpoints), max(v[1] for v in endpoints))
            except KeyError:
                xv = None
            for age in ages:
                prepared[str(age)].append({"id": mid, "status": status, "x": xv, "y": None, "optional": len(ages) > 1 or bool(m.get("may_be_absent", False))})
            mapped.append({"id": mid, "series": ";".join(ages), "status": status, "x_low": "" if xv is None else _outward(xv[0]), "x_high": "" if xv is None else _outward(xv[1], True), "y_low": "", "y_high": "", "notes": m.get("notes", "")})
            continue
        xp = _marker_pixel_interval(m, "x")
        yp = _marker_pixel_interval(m, "y")
        xends = (_pixel_to_value(xp[0], xaxis, xrange), _pixel_to_value(xp[1], xaxis, xrange))
        yends = (_pixel_to_value(yp[0], yaxis, yrange), _pixel_to_value(yp[1], yaxis, yrange))
        xv = (min(v[0] for v in xends), max(v[1] for v in xends))
        yv = (min(v[0] for v in yends), max(v[1] for v in yends))
        mapped.append({"id": mid, "series": ";".join(ages), "status": status, "x_low": _outward(xv[0]), "x_high": _outward(xv[1], True), "y_low": _outward(yv[0]), "y_high": _outward(yv[1], True), "notes": m.get("notes", "")})
        for age in ages:
            prepared[str(age)].append({"id": mid, "status": status, "x": xv, "y": yv, "optional": len(ages) > 1 or bool(m.get("may_be_absent", False))})
    rows = []
    for age in AGES:
        points = sorted(prepared[age], key=lambda p: (p["x"][0] if p["x"] else Fraction(-10**30), p["id"]))
        for t in TIMES:
            estimate = _estimate(points, Fraction(t))
            if estimate is None:
                rows.append(dict(age_h=age, time_h=t, log_low="", log_nominal="", log_high="", status="missing", point_ids=""))
            else:
                low, high, ids = estimate
                rows.append(dict(age_h=age, time_h=t, log_low=_outward(low), log_nominal="", log_high=_outward(high, True), status="mapped", point_ids=";".join(ids)))
    out.mkdir(parents=True)
    _write_csv(out / "accepted.csv", CSV_FIELDS, rows)
    _write_csv(out / "mapped_markers.csv", ("id", "series", "status", "x_low", "x_high", "y_low", "y_high", "notes"), mapped)
    (out / "map.json").write_text(json.dumps({"schema": "frantz-fig4-map/1", "reading": str(reading_path), "rows": 16, "axis_orientation": {"x": "increases rightward", "y": "increases upward; pixel y downward"}}, indent=2) + "\n", encoding="utf-8", newline="\n")


def _write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def score(curves_path: Path, locked_path: Path, out: Path):
    if out.exists():
        raise ValueError(f"refusing existing output directory: {out}")
    locked = _read_json(locked_path)
    try:
        threshold = _fraction(locked["score_threshold_log"], "score_threshold_log")
        predictions = locked["predictions"]
    except (KeyError, TypeError) as exc:
        raise ValueError("locked forecast requires score_threshold_log and predictions") from exc
    if threshold != Fraction("0.13505263157894737"):
        raise ValueError("locked threshold differs from frozen threshold")
    pred = {}
    for p in predictions:
        t = _fraction(p["time_h"], "prediction time_h")
        if t in pred:
            raise ValueError("duplicate prediction time")
        pred[t] = (_fraction(p["model_log"], "model_log"), _fraction(p["reference_12h_log"], "reference_12h_log"))
    times = {Fraction(t) for t in TIMES}
    if set(pred) != times:
        raise ValueError("locked predictions must cover exactly 0.5, 1, 2, 3 h")
    with curves_path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != CSV_FIELDS:
            raise ValueError("curve CSV has unexpected columns")
        curve = {}
        for row in reader:
            age, t = _fraction(row["age_h"], "age_h"), _fraction(row["time_h"], "time_h")
            key = (age, t)
            if key in curve:
                raise ValueError("duplicate age/time curve row")
            if age not in map(Fraction, AGES) or t not in times:
                raise ValueError("curve contains unexpected age/time")
            vals = []
            for name in ("log_low", "log_nominal", "log_high"):
                vals.append(None if row[name] == "" else _fraction(row[name], name))
            if (vals[0] is None) != (vals[2] is None) or (vals[0] is not None and vals[0] > vals[2]):
                raise ValueError("curve has invalid interval bounds")
            if row["status"] not in {"mapped", "missing"}:
                raise ValueError("curve status must be mapped or missing")
            if row["status"] == "missing" and vals[0] is not None:
                raise ValueError("missing curve rows must have blank bounds")
            if row["status"] == "mapped" and vals[0] is None:
                raise ValueError("mapped curve rows must have finite bounds")
            if vals[1] is not None and (vals[0] is None or vals[1] < vals[0] or vals[1] > vals[2]):
                raise ValueError("curve nominal value must lie within its interval")
            curve[key] = (vals, row["status"], row["point_ids"])
    expected = {(Fraction(a), t) for a in AGES for t in times}
    if set(curve) != expected:
        raise ValueError("curve CSV must contain exactly the 16 required rows")
    rows = []
    mae_model_low = mae_model_high = mae_ref_low = mae_ref_high = Fraction(0)
    missing = []
    for t in sorted(times):
        lohi, status, point_ids = curve[(Fraction("24"), t)]
        if lohi[0] is None:
            missing.append(str(t))
            rows.append({"time_h": str(t), "model_log": str(pred[t][0]), "reference_12h_log": str(pred[t][1]), "observed_low": "", "observed_high": "", "model_error_low": "", "model_error_high": "", "reference_error_low": "", "reference_error_high": "", "status": "missing", "point_ids": point_ids})
            continue
        low, high = lohi[0], lohi[2]
        def error_bounds(p):
            return (max(Fraction(0), low-p, p-high), max(abs(p-low), abs(p-high)))
        ml, mh = error_bounds(pred[t][0]); rl, rh = error_bounds(pred[t][1])
        mae_model_low += ml; mae_model_high += mh; mae_ref_low += rl; mae_ref_high += rh
        rows.append({"time_h": str(t), "model_log": str(pred[t][0]), "reference_12h_log": str(pred[t][1]), "observed_low": _outward(low), "observed_high": _outward(high, True), "model_error_low": _outward(ml), "model_error_high": _outward(mh, True), "reference_error_low": _outward(rl), "reference_error_high": _outward(rh, True), "status": status, "point_ids": point_ids})
    out.mkdir(parents=True)
    fields = tuple(rows[0])
    _write_csv(out / "score.csv", fields, rows)
    if missing:
        verdict = "incomplete_source"
        model_bounds = reference_bounds = None
    else:
        model_bounds = (mae_model_low / 4, mae_model_high / 4)
        reference_bounds = (mae_ref_low / 4, mae_ref_high / 4)
        verdict = "persistent_discrepancy" if model_bounds[0] > threshold else "accurate" if model_bounds[1] <= Fraction("0.05") else "inconclusive"
    report = {"schema": "frantz-fig4-score/1", "forecast_file": str(locked_path), "curve_file": str(curves_path), "threshold_log": str(threshold), "verdict": verdict, "missing_24h_times": missing,
              "model_mae_bounds": None if model_bounds is None else {"low": _outward(model_bounds[0]), "high": _outward(model_bounds[1], True)},
              "reference_12h_mae_bounds": None if reference_bounds is None else {"low": _outward(reference_bounds[0]), "high": _outward(reference_bounds[1], True)},
              "criterion": "lower > 0.13505263157894737 => persistent_discrepancy; upper <= 0.05 => accurate; otherwise inconclusive; missing 24 h interval => incomplete_source"}
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    pmap = subs.add_parser("map"); pmap.add_argument("--reading", type=Path, required=True); pmap.add_argument("--out", type=Path, required=True)
    pscore = subs.add_parser("score"); pscore.add_argument("--curves", type=Path, required=True); pscore.add_argument("--locked", type=Path, required=True); pscore.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        map_reading(args.reading, args.out) if args.command == "map" else score(args.curves, args.locked, args.out)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
