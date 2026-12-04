"""Replay the depth-only solver against the archived 3D sweep for C-0008."""
import csv
import io
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DepthProfile(unittest.TestCase):
    def test_depth_only_against_3d(self):
        solver = runpy.run_path(str(ROOT / "simulations/reaction-diffusion/depth_profile.py"))
        output = io.StringIO()
        solver["run"](output)
        rows = list(csv.DictReader(io.StringIO(output.getvalue())))
        with (ROOT / "analysis/results/depth-profile.csv").open(newline="") as stream:
            expected = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 6)
        self.assertEqual(len(rows), len(expected))
        fine_products = {}
        for actual, saved in zip(rows, expected):
            for field in ("depth_cells", "case", "steps"):
                self.assertEqual(actual[field], saved[field])
            for field in ("product_uM", "absolute_difference_from_3d_uM"):
                self.assertAlmostEqual(float(actual[field]), float(saved[field]), delta=1e-9)
            difference = float(actual["absolute_difference_from_3d_uM"])
            if actual["depth_cells"] == "32":
                self.assertLess(difference, 0.002)
                fine_products[actual["case"]] = float(actual["product_uM"])
            if actual["depth_cells"] == "8":
                self.assertGreater(difference, 0.002)
        self.assertGreater(fine_products["together"], fine_products["opposed"])
