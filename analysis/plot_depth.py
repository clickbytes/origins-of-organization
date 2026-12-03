"""Build the study figure from the stored reference and independent solver runs."""
import csv
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "analysis/results"


def read_rows(name):
    with (RESULTS / name).open() as stream:
        return list(csv.DictReader(stream))


def main():
    reference = {row["case"]: float(row["product_uM"])
                 for row in read_rows("dimensional-reduction.csv") if row["cells_per_axis"] == "32"}
    profiles = {row["case"]: float(row["product_uM"])
                for row in read_rows("depth-profile.csv") if row["depth_cells"] == "32"}
    mpl.rcParams.update({"svg.hashsalt": "origins-depth", "svg.fonttype": "none",
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, (left, right) = plt.subplots(1, 2, figsize=(9.6, 3.8), layout="constrained")
    depth = np.linspace(0, 10, 201)
    wave = 0.9 * np.cos(2 * np.pi * depth / 10)
    left.plot(depth, 1 + wave, color="#177575", lw=2.8, label="A in both samples and co-located B")
    left.plot(depth, 1 - wave, color="#ab501c", lw=2.8, label="B in opposing layers")
    left.axhline(1, color="#666", ls=":", label="Depth average of A and B")
    left.set(xlabel="Depth (µm)", ylabel="Initial concentration (µM)", ylim=(0, 2.95),
             title="Two arrangements with equal projected inputs")
    left.legend(loc="upper center", fontsize=8, frameon=False, ncol=1)
    cases = ["opposed", "uniform", "together"]
    right.bar(range(3), [reference[c] for c in cases], color=["#ab501c", "#939393", "#177575"], width=0.56)
    right.scatter([0, 2], [profiles["opposed"], profiles["together"]], color="black",
                  marker="_", s=250, linewidths=2, label="Independent depth-only solver")
    right.set(xticks=range(3), xticklabels=["Opposed\n3D", "Uniform\n2D", "Co-located\n3D"],
              ylabel="Mean product after 0.2 s (µM)", ylim=(0, 0.255),
              title="Reaction yield depends on depth alignment")
    right.legend(loc="upper left", fontsize=8, frameon=False)
    path = RESULTS / "depth-comparison.svg"
    fig.savefig(path, metadata={"Date": None})
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
