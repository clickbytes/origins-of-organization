"""Independent, optional FiPy comparison using the axis of variation alone."""
import csv
import math
import sys
from pathlib import Path

import fipy
import numpy as np


def mean_product(n, sign, steps):
    mesh = fipy.Grid1D(nx=n, dx=10.0 / n)
    layer = 0.9 * np.cos(2 * np.pi * mesh.cellCenters[0].value / 10.0)
    a = fipy.CellVariable(mesh=mesh, value=1 + layer, hasOld=True)
    b = fipy.CellVariable(mesh=mesh, value=1 + sign * layer, hasOld=True)
    diffusion = fipy.TransientTerm() == fipy.DiffusionTerm(coeff=1.0)
    dt = 0.2 / steps
    total_product = 0.0
    for _ in range(steps):
        for field in (a, b):
            field.updateOld()
            diffusion.solve(var=field, dt=dt)
        extent = dt * a.value * b.value
        a.setValue(a.value - extent)
        b.setValue(b.value - extent)
        total_product += float(np.mean(extent))
    return total_product


def run(stream):
    path = Path(__file__).resolve().parents[2] / "analysis/results/dimensional-reduction.csv"
    with path.open() as f:
        reference = {(int(r["cells_per_axis"]), r["case"]): r for r in csv.DictReader(f)}
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["depth_cells", "case", "steps", "product_uM", "absolute_difference_from_3d_uM"])
    for n in (8, 16, 32):
        steps = 2 * math.ceil(0.2 / (0.04 * (10.0 / n) ** 2))
        for case, sign in (("together", 1), ("opposed", -1)):
            product = mean_product(n, sign, steps)
            difference = abs(product - float(reference[n, case]["product_uM"]))
            writer.writerow([n, case, steps, f"{product:.10f}", f"{difference:.10f}"])


if __name__ == "__main__":
    run(sys.stdout)
