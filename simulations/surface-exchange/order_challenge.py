"""Synthetic Q-0004 sequence challenge with an explicit step-halving check.

Run from the repository root with
``python3 simulations/surface-exchange/order_challenge.py analysis/results/order-challenge-0.4``.
The output directory must not already exist. Rates are illustrative and are
not fitted to an experiment.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from simulations.surface import simulate, validate  # noqa: E402


OUTPUT = Path(sys.argv[1])
OUTPUT.mkdir(parents=True, exist_ok=False)


def scenario(history: str, max_dt_s: float) -> dict:
    phases = {
        "A_then_B": [
            (5.0, 1.0, 0.0),
            (10.0, 0.0, 1.0),
        ],
        "B_then_A": [
            (5.0, 0.0, 1.0),
            (10.0, 1.0, 0.0),
        ],
        "simultaneous": [
            (10.0, 0.5, 0.5),
        ],
    }[history]
    inlet = [
        {"until_s": end, "old_A": feed_a, "old_B": feed_b, "fresh_A": 0.0}
        for end, feed_a, feed_b in phases
    ]
    inlet.extend(
        [
            {"until_s": 15.0, "old_A": 0.0, "old_B": 0.0, "fresh_A": 0.0},
            {"until_s": 17.0, "old_A": 0.0, "old_B": 0.0, "fresh_A": 1.0},
            {"until_s": 30.0, "old_A": 0.0, "old_B": 0.0, "fresh_A": 0.0},
        ]
    )
    value = {
        "volume_um3": 100.0,
        "flow_um3_s": 10.0,
        "capacity_uM": 1.0,
        "kon_A_uM_inv_s": 0.8,
        "kon_B_uM_inv_s": 0.4,
        "koff_A_s": 0.05,
        "koff_B_s": 0.2,
        "initial_uM": {"old_A": 0.0, "old_B": 0.0, "fresh_A": 0.0},
        "initial_wall_uM": {"old_A": 0.0, "old_B": 0.0, "fresh_A": 0.0},
        "inlet": inlet,
        "observations_s": [0.0, 10.0, 15.0, 17.0, 30.0],
        "max_dt_s": max_dt_s,
    }
    validate(value)
    return value


def row_at(result: dict, label: str, time_s: float) -> dict:
    return next(row for row in result["ledger"]
                if row["label"] == label and row["time_s"] == time_s)


records = []
for history in ("A_then_B", "B_then_A", "simultaneous"):
    for max_dt_s in (0.01, 0.005):
        result = simulate(scenario(history, max_dt_s))
        fresh = row_at(result, "fresh_A", 30.0)
        old_a = row_at(result, "old_A", 30.0)
        old_b = row_at(result, "old_B", 30.0)
        records.append(
            {
                "history": history,
                "max_dt_s": max_dt_s,
                "actual_max_dt_s": max(
                    interval["dt_s"] for interval in result["manifest"]["intervals"]
                ),
                "fresh_dose_amol": fresh["delivered_dose_amol"],
                "fresh_wall_amol": fresh["wall_amol"],
                "fresh_wall_fraction": fresh["wall_fraction_of_dose"],
                "old_A_wall_amol": old_a["wall_amol"],
                "old_B_wall_amol": old_b["wall_amol"],
                "max_balance_residual_amol": result["manifest"]["max_balance_amol"],
            }
        )

for history in ("A_then_B", "B_then_A", "simultaneous"):
    doses = [row for row in records if row["history"] == history and row["max_dt_s"] == 0.01]
    assert abs(doses[0]["fresh_dose_amol"] - 0.02) < 1e-12
    base = scenario(history, 0.01)
    for label in ("old_A", "old_B"):
        delivered = sum(
            (phase[label] * (phase["until_s"] - start) * base["flow_um3_s"] * 0.001)
            for phase, start in zip(base["inlet"][:2], (0.0, 5.0))
        )
        assert abs(delivered - 0.05) < 1e-12, (history, label, delivered)

with (OUTPUT / "comparison.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=records[0])
    writer.writeheader()
    writer.writerows(records)

metadata = {
    "commit": __import__("subprocess").check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip(),
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "question": "Q-0004",
    "observable": "fresh_A wall amol / fresh_A delivered dose at 30 s",
    "preparation_dose_each_amol": 0.05,
    "fresh_A_dose_amol": 0.02,
    "interpretation": "synthetic model computation, not a physical measurement",
}
(OUTPUT / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
print(json.dumps(metadata, indent=2))
