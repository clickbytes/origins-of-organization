"""Contract checks with a feed switch between observations."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from .run import simulate

EXAMPLE = Path(__file__).parent / "pulse-wash/scenario.json"


class ScenarioContract(unittest.TestCase):
    def test_anisotropic_grid_preserves_volume_dose_and_cross_backend_fields(self):
        outputs = {}
        for backend in ("reference", "fipy"):
            s = json.loads(EXAMPLE.read_text())
            s["geometry"].pop("cells_per_axis")
            s["geometry"].update(cells_xyz=[12, 4], dimension=2, side_um=10, depth_um=10)
            s["numerics"]["max_dt_s"] = 0.01
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "run"
                manifest = simulate(s, backend, out)
                self.assertEqual(manifest["shape"], (4, 12))
                self.assertEqual(manifest["cell_sizes_um"], (2.5, 10 / 12))
                self.assertAlmostEqual(manifest["cell_volume_um3"], 10 * 10 * 10 / (12 * 4))
                with np.load(out / "fields.npz") as archive:
                    outputs[backend] = archive["substrate"].copy()
                with (out / "ledger.csv").open() as stream:
                    rows = list(csv.DictReader(stream))
                for row in rows:
                    if row["label"] == "fresh":
                        expected_dose = min(float(row["time_s"]), 10) * 0.1
                        self.assertAlmostEqual(float(row["in_amol"]), expected_dose, places=12)
        np.testing.assert_allclose(outputs["reference"], outputs["fipy"], atol=1e-12, rtol=0)

    def test_anisotropic_cell_counts_are_validated(self):
        s = json.loads(EXAMPLE.read_text())
        s["geometry"].pop("cells_per_axis")
        s["geometry"]["cells_xyz"] = [8]
        with self.assertRaisesRegex(ValueError, "cells_xyz"):
            simulate(s, "reference", Path("unused"))

    def test_centered_advection_requires_low_cell_peclet_and_matches_backends(self):
        s = json.loads(EXAMPLE.read_text())
        s["geometry"].pop("cells_per_axis")
        s["geometry"]["cells_xyz"] = [64, 4]
        s["transport"]["advection_scheme"] = "centered"
        s["numerics"]["max_dt_s"] = 0.005
        with tempfile.TemporaryDirectory() as tmp:
            coarse = json.loads(json.dumps(s))
            coarse["geometry"]["cells_xyz"] = [32, 4]
            with self.assertRaisesRegex(ValueError, "Peclet"):
                simulate(coarse, "reference", Path(tmp) / "too-coarse")
        outputs = {}
        for backend in ("reference", "fipy"):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "run"
                manifest = simulate(s, backend, out)
                self.assertEqual(manifest["advection_scheme"], "centered")
                with np.load(out / "fields.npz") as archive:
                    outputs[backend] = archive["substrate"].copy()
                    self.assertGreaterEqual(float(archive["substrate"].min()), -1e-12)
        np.testing.assert_allclose(outputs["reference"], outputs["fipy"], atol=1e-12, rtol=0)

    def test_flux_uses_pre_switch_feed_and_hits_each_event(self):
        for backend in ("reference", "fipy"):
            s = json.loads(EXAMPLE.read_text())
            s["geometry"].update(mode="mixed", cells_per_axis=1, depth_um=2)
            s["transport"]["flow_um3_s"] = 20
            s["initial_uM"] = dict(old=0, fresh=0)
            s["observations_s"] = [0, .09, .16]
            s["inlet"] = [dict(until_s=.07, old_uM=0, fresh_uM=2),
                          dict(until_s=.16, old_uM=0, fresh_uM=0)]
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "run"
                m = simulate(s, backend, out)
                self.assertEqual([i["end_s"] for i in m["intervals"]], [.07, .09, .16])
                self.assertEqual(m["volume_um3"], 200)
                with (out / "ledger.csv").open() as stream:
                    rows = list(csv.DictReader(stream))
                for row in rows:
                    dose = 0 if row["label"] == "old" else 2 * 20 * min(.07, float(row["time_s"])) * .001
                    self.assertAlmostEqual(float(row["in_amol"]), dose)
                    self.assertAlmostEqual(float(row["substrate_amol"]) + float(row["out_amol"]), dose)
                with np.load(out / "fields.npz") as archive:
                    np.testing.assert_array_equal(archive["times_s"], s["observations_s"])
                with self.assertRaisesRegex(ValueError, "empty"):
                    simulate(s, backend, out)

    def test_step_is_reduced_for_stability(self):
        s = json.loads(EXAMPLE.read_text())
        s["numerics"]["max_dt_s"] = 100
        s["geometry"]["cells_per_axis"] = 4
        s["processes"] = {"uptake": {"vmax_uM_s": 1, "km_uM": .1}}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "stable"
            m = simulate(s, "reference", out)
            self.assertLessEqual(max(i["dt_s"] for i in m["intervals"]), .095)
            with np.load(out / "fields.npz") as archive:
                self.assertGreaterEqual(archive["substrate"].min(), 0)
