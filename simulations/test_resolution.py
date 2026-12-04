"""Clean replay check for the committed pulse-wash resolution comparison."""

import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ResolutionPilot(unittest.TestCase):
    def test_resolution_sweep_reproduces_recorded_numeric_fields(self):
        script = ROOT / "simulations/pulse-wash/resolution.py"
        expected_path = ROOT / "analysis/results/resolution-pilot/comparison.csv"
        environment = os.environ.copy()
        environment.update(
            FIPY_SOLVERS="scipy",
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
        )
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "resolution"
            subprocess.run([sys.executable, str(script), str(output)], cwd=ROOT,
                           env=environment, check=True, capture_output=True, text=True)
            with (output / "comparison.csv").open() as stream:
                observed = list(csv.DictReader(stream))
        with expected_path.open() as stream:
            expected = list(csv.DictReader(stream))
        self.assertEqual(len(observed), len(expected))
        for actual, recorded in zip(observed, expected):
            for key, value in recorded.items():
                if key != "wall_s":
                    self.assertEqual(actual[key], value, (actual["scenario_sha256"], key))


if __name__ == "__main__":
    unittest.main()
