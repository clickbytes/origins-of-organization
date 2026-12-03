"""Independent local kinetic limits and end-to-end closed-box controls."""
import csv
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

from .processes import advance
from .run import simulate

EXAMPLE = Path(__file__).parent / "pulse-wash/scenario.json"


class LocalProcesses(unittest.TestCase):
    def uptake(self, old, fresh, capacity=0.1):
        mobile = np.zeros((2, 2, 1, 1))
        mobile[0, :, 0, 0] = old, fresh
        pool = np.zeros_like(mobile[0])
        advance(mobile, pool, {"uptake": {"vmax_uM_s": capacity, "km_uM": .5}}, .1)
        np.testing.assert_allclose(mobile[0] + pool, np.array([old, fresh])[:, None, None])
        return pool[:, 0, 0] / .1

    def test_saturation_and_label_invariance(self):
        np.testing.assert_equal(self.uptake(.5, 0, capacity=0), [0, 0])
        np.testing.assert_equal(self.uptake(0, 0), [0, 0])
        np.testing.assert_allclose(self.uptake(.1, .4), [.01, .04])
        np.testing.assert_allclose(self.uptake(.1, .4).sum(), self.uptake(.5, 0).sum())
        self.assertAlmostEqual(self.uptake(1e8, 0).sum(), .1, places=8)

    def test_uptake_is_local(self):
        mobile = np.zeros((2, 2, 1, 2))
        mobile[0, 0, 0] = 0, 1
        pool = np.zeros_like(mobile[0])
        advance(mobile, pool, {"uptake": {"vmax_uM_s": 1, "km_uM": 1}}, .1)
        np.testing.assert_allclose(pool[0, 0], [0, .05])

    def test_no_flow_controls(self):
        for backend in ("reference", "fipy"):
            for name, process in [("conversion", {"k_s": .1}),
                                  ("uptake", {"vmax_uM_s": .1, "km_uM": .5})]:
                with self.subTest(backend=backend, name=name), tempfile.TemporaryDirectory() as tmp:
                    scenario = json.loads(EXAMPLE.read_text())
                    scenario["geometry"]["cells_per_axis"] = 2
                    scenario["transport"]["flow_um3_s"] = 0
                    scenario["initial_uM"] = dict(old=.25, fresh=.75)
                    scenario["processes"] = {name: process}
                    scenario["inlet"] = [dict(until_s=1, old_uM=0, fresh_uM=0)]
                    scenario["observations_s"] = [0, .05, 1]
                    out = Path(tmp) / "run"
                    manifest = simulate(scenario, backend, out)
                    self.assertEqual(manifest["scenario_sha256"],
                                     hashlib.sha256((out/"scenario.json").read_bytes()).hexdigest())
                    with (out / "ledger.csv").open() as stream:
                        rows = list(csv.DictReader(stream))
                    for row in rows:
                        t = float(row["time_s"])
                        A, P, U = [float(row[k + "_amol"]) for k in ("substrate", "product", "uptake")]
                        initial = float(row["initial_amol"])
                        self.assertEqual(float(row["in_amol"]) + float(row["out_amol"]), 0)
                        self.assertAlmostEqual(A + P + U, initial)
                        if name == "conversion":
                            self.assertAlmostEqual(A, initial * math.exp(-.1*t))
                            self.assertAlmostEqual(float(row["converted_amol"]), P)
                        elif t == .05:
                            self.assertAlmostEqual(U, initial * .05 * .1 / 1.5)

    def test_reject_unsupported_inputs_before_allocating_output(self):
        for key, value in [("processes", {"decay": {}}), ("transport", {"boundary": "periodic"})]:
            s = json.loads(EXAMPLE.read_text())
            if key == "transport":
                s[key].update(value)
            else:
                s[key] = value
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "run"
                with self.assertRaisesRegex(ValueError, "unsupported"):
                    simulate(s, "reference", out)
                self.assertFalse(out.exists())
