"""Recompute C-0004 in the pinned pulse-and-wash Python environment."""
from pathlib import Path
import subprocess
import sys
import tempfile


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as output:
        subprocess.run(
            [sys.executable, "-m", "simulations.verify", "--out", output,
             "--against", "analysis/results/pulse-wash.csv"],
            cwd=root, check=True,
        )
