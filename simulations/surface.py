"""Well-mixed chamber with competitive adsorption to a finite shared wall pool.

Concentrations use µM, volume and flow use µm³ and µm³/s, time uses seconds,
and reported material amounts use amol (1 µM·µm³ = 0.001 amol).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import subprocess
from pathlib import Path

import numpy as np

LABELS = ("old_A", "old_B", "fresh_A")
AMOL_PER_UM3_UM = 0.001


def validate(s):
    required = {"volume_um3", "flow_um3_s", "capacity_uM", "kon_A_uM_inv_s", "kon_B_uM_inv_s",
                "koff_A_s", "koff_B_s", "initial_uM", "initial_wall_uM", "inlet",
                "observations_s", "max_dt_s"}
    if not isinstance(s, dict) or set(s) != required:
        raise ValueError(f"scenario keys must be exactly {sorted(required)}")
    for key in ("volume_um3", "max_dt_s"):
        if not math.isfinite(s[key]) or s[key] <= 0:
            raise ValueError(f"{key} must be finite and positive")
    if not math.isfinite(s["capacity_uM"]) or s["capacity_uM"] < 0:
        raise ValueError("capacity_uM must be finite and nonnegative")
    for key in ("flow_um3_s", "kon_A_uM_inv_s", "kon_B_uM_inv_s", "koff_A_s", "koff_B_s"):
        if not math.isfinite(s[key]) or s[key] < 0:
            raise ValueError(f"{key} must be finite and nonnegative")
    for key in ("initial_uM", "initial_wall_uM"):
        if set(s[key]) != set(LABELS) or any(not math.isfinite(x) or x < 0 for x in s[key].values()):
            raise ValueError(f"{key} must give finite nonnegative concentrations for {LABELS}")
    if sum(s["initial_wall_uM"].values()) > s["capacity_uM"]:
        raise ValueError("initial wall occupancy exceeds capacity_uM")
    if not s["inlet"] or any(set(p) != {"until_s", *LABELS} for p in s["inlet"]):
        raise ValueError("inlet must contain phases with until_s and all three label concentrations")
    ends = [p["until_s"] for p in s["inlet"]]
    if any(not math.isfinite(t) or t <= 0 for t in ends) or ends != sorted(set(ends)):
        raise ValueError("inlet phase ends must be strictly increasing positive times")
    if any(not math.isfinite(p[k]) or p[k] < 0 for p in s["inlet"] for k in LABELS):
        raise ValueError("inlet concentrations must be finite and nonnegative")
    obs = s["observations_s"]
    if not obs or obs[0] != 0 or obs[-1] != ends[-1] or obs != sorted(set(obs)):
        raise ValueError("observations must be strictly increasing from zero through final phase end")
    if any(not math.isfinite(t) or t < 0 or t > ends[-1] for t in obs):
        raise ValueError("observation times must lie within the experiment")


def _rhs(y, feed, s):
    n = len(LABELS)
    bulk, wall = y[:n], y[n:2*n]
    free = max(0.0, s["capacity_uM"] - float(wall.sum()))
    kon = np.array([s["kon_A_uM_inv_s"], s["kon_A_uM_inv_s"], s["kon_B_uM_inv_s"]])
    koff = np.array([s["koff_A_s"], s["koff_A_s"], s["koff_B_s"]])
    bind = kon * bulk * free
    release = koff * wall
    dilution = s["flow_um3_s"] / s["volume_um3"]
    d_bulk = dilution * (feed - bulk) - bind + release
    d_wall = bind - release
    d_out = bulk * (s["flow_um3_s"] * AMOL_PER_UM3_UM)
    return np.concatenate((d_bulk, d_wall, d_out))


def _rk4(y, feed, dt, s):
    k1 = _rhs(y, feed, s)
    k2 = _rhs(y + dt*k1/2, feed, s)
    k3 = _rhs(y + dt*k2/2, feed, s)
    k4 = _rhs(y + dt*k3, feed, s)
    return y + dt*(k1 + 2*k2 + 2*k3 + k4)/6


def ideal_replacement_retention(elapsed_s, koff_A_s):
    """Analytic old-A limit with old bulk held at zero and no rebinding/displacement."""
    if elapsed_s < 0 or koff_A_s < 0:
        raise ValueError("elapsed_s and koff_A_s must be nonnegative")
    return math.exp(-koff_A_s * elapsed_s)


def ideal_replacement(times_s, koff_A_s, initial_old_wall_amol=1.0):
    """Return the geometry-free ideal replacement ledger at requested times.

    Released old-A is counted as effluent immediately, so wall + effluent is
    conserved. The wall ratio is normalized to its amount at time zero.
    """
    if koff_A_s < 0 or initial_old_wall_amol < 0:
        raise ValueError("rate and initial wall amount must be nonnegative")
    rows = []
    for t in times_s:
        if t < 0:
            raise ValueError("times_s must be nonnegative")
        fraction = ideal_replacement_retention(t, koff_A_s)
        wall = initial_old_wall_amol * fraction
        rows.append(dict(time_s=t, old_A_wall_amol=wall,
                         old_A_effluent_amol=initial_old_wall_amol-wall,
                         normalized_wall_ratio=fraction))
    return rows


def simulate(s):
    """Return observations and manifest-ready numerical metadata."""
    validate(s)
    n = len(LABELS)
    y = np.zeros(3*n, dtype=float)
    y[:n] = [s["initial_uM"][k] for k in LABELS]
    y[n:2*n] = [s["initial_wall_uM"][k] for k in LABELS]
    scale = s["flow_um3_s"] / s["volume_um3"] + max(s["koff_A_s"], s["koff_B_s"]) + max(s["kon_A_uM_inv_s"], s["kon_B_uM_inv_s"]) * (max(s["initial_uM"].values(), default=0) + max((p[k] for p in s["inlet"] for k in LABELS), default=0) + s["capacity_uM"])
    dt_limit = min(s["max_dt_s"], 0.025 / scale) if scale else s["max_dt_s"]
    times = []
    ledgers = []
    intervals = []
    initial = (y[:n] + y[n:2*n]).copy() * s["volume_um3"] * AMOL_PER_UM3_UM
    initial_wall = y[n:2*n].copy() * s["volume_um3"] * AMOL_PER_UM3_UM
    inflow = np.zeros(n)
    dose = np.zeros(n)
    previous_end = 0.0
    for phase in s["inlet"]:
        duration = phase["until_s"] - previous_end
        dose += np.array([phase[k] for k in LABELS]) * s["flow_um3_s"] * duration * AMOL_PER_UM3_UM
        previous_end = phase["until_s"]

    def save(t):
        bulk, wall, out = y[:n], y[n:2*n], y[2*n:]
        for i, label in enumerate(LABELS):
            ledgers.append(dict(time_s=t, label=label, initial_amol=initial[i],
                                in_amol=inflow[i], bulk_amol=bulk[i]*s["volume_um3"]*AMOL_PER_UM3_UM,
                                wall_amol=wall[i]*s["volume_um3"]*AMOL_PER_UM3_UM,
                                initial_wall_amol=initial_wall[i],
                                wall_fraction_of_initial=(wall[i]*s["volume_um3"]*AMOL_PER_UM3_UM/initial_wall[i] if initial_wall[i] > 0 else None),
                                delivered_dose_amol=dose[i],
                                wall_fraction_of_dose=(wall[i]*s["volume_um3"]*AMOL_PER_UM3_UM/dose[i] if dose[i] > 0 else None),
                                effluent_amol=out[i],
                                total_retained_amol=(bulk[i]+wall[i])*s["volume_um3"]*AMOL_PER_UM3_UM,
                                balance_amol=initial[i]+inflow[i]-(bulk[i]+wall[i])*s["volume_um3"]*AMOL_PER_UM3_UM-out[i]))
        times.append(t)

    save(0.0)
    start = 0.0
    obs = set(s["observations_s"][1:])
    for phase in s["inlet"]:
        end = phase["until_s"]
        feed = np.array([phase[k] for k in LABELS], dtype=float)
        events = sorted({t for t in obs if start < t <= end} | {end})
        for event in events:
            count = math.ceil((event-start)/dt_limit)
            dt = (event-start)/count
            intervals.append(dict(start_s=start, end_s=event, steps=count, dt_s=dt))
            for _ in range(count):
                y = _rk4(y, feed, dt, s)
                inflow += feed * s["flow_um3_s"] * dt * AMOL_PER_UM3_UM
                if y[n:2*n].min() < -1e-10 or y[n:2*n].sum() > s["capacity_uM"] + 1e-9:
                    raise ArithmeticError("wall occupancy left physical bounds; reduce max_dt_s")
                if y.min() < -1e-10:
                    raise ArithmeticError("negative state; reduce max_dt_s")
            start = event
            if event in obs:
                save(event)
    max_balance = max(abs(row["balance_amol"]) for row in ledgers)
    return dict(times_s=times, ledger=ledgers,
                manifest=dict(labels=LABELS, volume_um3=s["volume_um3"], capacity_uM=s["capacity_uM"],
                              intervals=intervals, max_balance_amol=max_balance,
                              dt_limit_s=dt_limit,
                              observable="wall-bound amount (amol); fresh_A amount / delivered fresh_A dose when requested",
                              python=platform.python_version(), numpy=np.__version__, seed=None,
                              commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = args.scenario.read_bytes()
    result = simulate(json.loads(raw))
    args.out.mkdir(parents=True, exist_ok=False)
    with (args.out / "ledger.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=result["ledger"][0])
        writer.writeheader()
        writer.writerows(result["ledger"])
    result["manifest"]["scenario_sha256"] = hashlib.sha256(raw).hexdigest()
    result["manifest"]["scenario_file"] = args.scenario.name
    (args.out / "scenario.json").write_bytes(raw)
    (args.out / "manifest.json").write_text(json.dumps(result["manifest"], indent=2) + "\n")


if __name__ == "__main__":
    main()
