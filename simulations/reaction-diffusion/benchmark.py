"""Periodic reaction-diffusion reference for the protocol in I-0001. Standard library."""
import argparse
import csv
import math
import sys
from itertools import product

LENGTH_UM = 10.0
D_UM2_S = 1.0
END_S = 0.2
K_LINEAR_S = 0.5
K_PAIR_PER_UMOLAR_S = 1.0


def diffuse(values, neighbours, alpha):
    """Advance one explicit step. Each pair of indices shares a face."""
    updated = values.copy()
    for left, right in neighbours:
        flux = alpha * (values[left] - values[right])
        updated[left] -= flux
        updated[right] += flux
    return updated


def geometry(n, dimension):
    """Yield each positive-direction face once, including periodic wraparound."""
    for axis in range(dimension):
        stride = n ** (dimension - 1 - axis)
        for index in range(n ** dimension):
            coordinate = (index // stride) % n
            neighbour = index + stride if coordinate < n - 1 else index - (n - 1) * stride
            yield index, neighbour


def simulate(n, dimension, case):
    if n < 3 or dimension not in (2, 3):
        raise ValueError("use at least three cells per axis and dimension 2 or 3")
    if case not in ("linear", "uniform", "together", "opposed"):
        raise ValueError("unknown initial condition")
    if case in ("together", "opposed") and dimension != 3:
        raise ValueError("depth structure needs a third dimension")
    dx = LENGTH_UM / n
    steps = math.ceil(END_S * D_UM2_S / (0.04 * dx ** 2))
    dt = END_S / steps
    alpha = D_UM2_S * dt / dx ** 2
    neighbours = list(geometry(n, dimension))
    wave = [math.cos(math.tau * (i + 0.5) / n) for i in range(n)]
    a, b = [], []
    for pos in product(range(n), repeat=dimension):
        if case == "linear":
            a.append(1 + 0.25 * wave[pos[0]] * wave[pos[1]])
        elif case == "uniform":
            a.append(1.0)
            b.append(1.0)
        else:
            layer = 0.9 * wave[pos[2]]
            a.append(1 + layer)
            b.append(1 + layer if case == "together" else 1 - layer)
    initial = a.copy()
    count = len(a)
    p = [0.0] * count
    linear_fraction = -math.expm1(-K_LINEAR_S * dt)
    for _ in range(steps):
        a = diffuse(a, neighbours, alpha)
        p = diffuse(p, neighbours, alpha)
        if case == "linear":
            reacted = [value * linear_fraction for value in a]
        else:
            b = diffuse(b, neighbours, alpha)
            reacted = [K_PAIR_PER_UMOLAR_S * dt * x * y for x, y in zip(a, b)]
            b = [v - r for v, r in zip(b, reacted)]
        a = [v - r for v, r in zip(a, reacted)]
        p = [v + r for v, r in zip(p, reacted)]
        if min(a) < 0 or min(p) < 0 or (b and min(b) < 0):
            raise ArithmeticError("negative concentration at this time step")

    means = [math.fsum(field) / count for field in (a, p)]
    drift = abs(sum(means) - 1)
    if b:
        drift = max(drift, abs(math.fsum(b) / count + means[1] - 1))
    error = None
    if case == "linear":
        attenuation = math.exp(-2 * D_UM2_S * (math.tau / LENGTH_UM) ** 2 * END_S)
        survival = math.exp(-K_LINEAR_S * END_S)
        expected = [survival * (1 + (v - 1) * attenuation) for v in initial]
        error = max(abs(x - y) for x, y in zip(a, expected))
    if case == "uniform":
        expected_p = 1 - 1 / (1 + K_PAIR_PER_UMOLAR_S * END_S)
        error = abs(means[1] - expected_p)
    projected = a if dimension == 2 else [
        math.fsum(a[start:start + n]) / n for start in range(0, count, n)
    ]
    row = dict(cells_per_axis=n, dimension=dimension, case=case, steps=steps,
               cell_steps=count * steps, product_uM=means[1],
               balance_error_uM=drift, reference_error_uM=error)
    return row, projected


def sweep():
    for n in (8, 16, 32):
        plane, reference = simulate(n, 2, "linear")
        yield dict(plane, projection_error_uM=None)
        volume, observed = simulate(n, 3, "linear")
        yield dict(volume, projection_error_uM=max(abs(x-y) for x, y in zip(reference, observed)))
        for dimension, case in ((2, "uniform"), (3, "together"), (3, "opposed")):
            row, _ = simulate(n, dimension, case)
            yield dict(row, projection_error_uM=None)


def export(rows, stream):
    for index, row in enumerate(rows):
        if index == 0:
            writer = csv.DictWriter(stream, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow({key: format(v, ".12f") if isinstance(v, float) else v
                         for key, v in row.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=["linear", "uniform", "together", "opposed"])
    parser.add_argument("--dimension", type=int, choices=[2, 3])
    parser.add_argument("--cells", type=int)
    args = parser.parse_args()
    if any(v is not None for v in (args.case, args.cells, args.dimension)):
        case = args.case or "linear"
        dimension = args.dimension or 2
        cells = 16 if args.cells is None else args.cells
        if cells < 3 or (case in ("together", "opposed") and dimension != 3):
            parser.error("use at least three cells and select 3D for depth-dependent cases")
        export([simulate(cells, dimension, case)[0]], sys.stdout)
    else:
        export(sweep(), sys.stdout)
