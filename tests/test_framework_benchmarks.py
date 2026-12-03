"""Reproduce the two offline tables, checking the numerical comparisons as well."""
import csv
import io
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "analysis/results"


class FrameworkBenchmarks(unittest.TestCase):
    def test_dimensional_reduction(self):
        benchmark = runpy.run_path(str(ROOT / "simulations/reaction-diffusion/benchmark.py"))
        rows = list(benchmark["sweep"]())
        out = io.StringIO()
        benchmark["export"](rows, out)
        self.assertEqual(out.getvalue(), (RESULTS / "dimensional-reduction.csv").read_text())
        previous_error = float("inf")
        for n in (8, 16, 32):
            results = {(r["dimension"], r["case"]): r for r in rows if r["cells_per_axis"] == n}
            self.assertLess(max(r["balance_error_uM"] for r in results.values()), 1e-10)
            linear = results[3, "linear"]
            self.assertLess(linear["projection_error_uM"], 1e-10)
            self.assertLess(linear["reference_error_uM"], previous_error / 2)
            previous_error = linear["reference_error_uM"]
            uniform = results[2, "uniform"]["product_uM"]
            self.assertGreater(results[3, "together"]["product_uM"], uniform)
            self.assertLess(results[3, "opposed"]["product_uM"], uniform)

    def test_experimental_fractions(self):
        study = runpy.run_path(str(ROOT / "analysis/chamber_profiles.py"))
        out = io.StringIO()
        study["export"](out)
        self.assertEqual(out.getvalue(), (RESULTS / "chamber-profiles.csv").read_text())
        rows = list(csv.DictReader(io.StringIO(out.getvalue())))
        self.assertEqual(len({r["observed_cell"] for r in rows}), 56)
        for key, expected in (("endpoint_log", 0.1445), ("uniform", 0.2499),
                              ("endpoint_linear", 0.4672), ("normalization_only", 0.1798)):
            mae = sum(abs(float(r[key]) - float(r["observed"])) for r in rows) / len(rows)
            self.assertAlmostEqual(mae, expected, places=4)
