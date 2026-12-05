"""Reaction networks and RAF detection for compartment simulations.

Species are indexed 0..N-1.  Reactions are directed: indices 0..P-1 are
ligations x+y->z and P..2P-1 are the matching cleavages z->x+y.  A catalyst
of a pair catalyses both directions.  Randomness: np.random.Generator(PCG64).
"""
from dataclasses import dataclass
from functools import lru_cache
import itertools

import numpy as np
from numpy.random import PCG64, Generator, SeedSequence


@dataclass(frozen=True)
class Network:
    names: tuple          # length N
    length: np.ndarray    # int64[N]
    food: np.ndarray      # bool[N]
    pairs: np.ndarray     # int64[P,3] (x,y,z): ligation x+y->z, cleavage z->x+y
    spont: np.ndarray     # float64[P]
    cat: np.ndarray       # int64[K,2] unique (pair, catalyst)


def _need(cond, msg):
    if not cond:
        raise ValueError(msg)


def from_pairs(names, food_names, pairs, spont, catalysis):
    """Build a Network from names; pairs are (x, y, z) names; catalysis is
    an iterable of (pair_index, catalyst_name)."""
    names = tuple(names)
    index = {n: i for i, n in enumerate(names)}
    _need(len(index) == len(names), "names must be unique")
    for n in food_names:
        _need(n in index, f"food name {n!r} is not a species")
    food = np.zeros(len(names), bool)
    food[[index[n] for n in food_names]] = True
    pr = np.array([[index[a] for a in p] for p in pairs], np.int64).reshape(-1, 3)
    sp = np.asarray(spont, float)
    if sp.ndim == 0:
        sp = np.full(len(pr), float(sp))
    _need(sp.shape == (len(pr),), "spont must give one factor per pair")
    cat = sorted({(int(j), index[c]) for j, c in catalysis})
    for j, _ in cat:
        _need(0 <= j < len(pr), f"catalysis names pair {j}, which does not exist")
    cat = np.array(cat, np.int64).reshape(-1, 2)
    length = np.array([len(n) for n in names], np.int64)
    return Network(names, length, food, pr, sp, cat)


@lru_cache(maxsize=None)
def _polymer_structure(n_max, food_max):
    names = tuple("".join(b) for n in range(1, n_max + 1)
                  for b in itertools.product("01", repeat=n))
    index = {s: i for i, s in enumerate(names)}
    pairs = [(index[z[:k]], index[z[k:]], index[z]) for z in names
             for k in range(1, len(z))]
    length = np.array([len(s) for s in names], np.int64)
    pairs = np.array(pairs, np.int64)
    for a in (length, pairs):
        a.flags.writeable = False
    return names, length, length <= food_max, pairs


def binary_polymer(n_max, food_max, f, rng):
    """Kauffman binary polymer model: every species catalyses each pair with
    probability f/P, drawn as Binomial(P, f/P) pairs without replacement."""
    _need(isinstance(n_max, int) and 2 <= n_max <= 10, "n_max must be an integer in 2..10")
    _need(isinstance(food_max, int) and 1 <= food_max < n_max, "food_max must be in 1..n_max-1")
    names, length, food, pairs = _polymer_structure(n_max, food_max)
    n_pairs = len(pairs)
    _need(0 <= f <= n_pairs, "f must lie in [0, P]")
    counts = rng.binomial(n_pairs, f / n_pairs, size=len(names))
    rows = []
    for s in np.flatnonzero(counts):
        chosen = np.sort(rng.choice(n_pairs, int(counts[s]), replace=False))
        rows.append(np.stack([chosen, np.full(len(chosen), s)], axis=1))
    cat = np.concatenate(rows).astype(np.int64) if rows else np.zeros((0, 2), np.int64)
    return Network(names, length, food, pairs, np.ones(n_pairs), cat)


def stoichiometry(net):
    """int64[N, 2P]: ligation columns first, then cleavages."""
    n_pairs = len(net.pairs)
    S = np.zeros((len(net.names), 2 * n_pairs), np.int64)
    cols = np.arange(n_pairs)
    x, y, z = net.pairs.T
    for sp, sign in ((x, -1), (y, -1), (z, 1)):
        np.add.at(S, (sp, cols), sign)
        np.add.at(S, (sp, cols + n_pairs), -sign)
    return S


def catalyst_matrix(net):
    """float64[P, N]: 1 where species catalyses pair."""
    C = np.zeros((len(net.pairs), len(net.names)))
    C[net.cat[:, 0], net.cat[:, 1]] = 1.0
    return C


def closure(net, active):
    """Species reachable from food using only the active directed reactions."""
    n_pairs = len(net.pairs)
    active = np.asarray(active, bool)
    x, y, z = net.pairs.T
    lig, cle = active[:n_pairs], active[n_pairs:]
    W = net.food.copy()
    while True:
        fl = lig & W[x] & W[y]
        fc = cle & W[z]
        new = W.copy()
        new[z[fl]] = True
        new[x[fc]] = True
        new[y[fc]] = True
        if (new == W).all():
            return W
        W = new


def max_raf(net):
    """Hordijk-Steel: shrink R' to reactions whose reactants and at least one
    catalyst lie in closure(R'), until unchanged.  Returns bool[2P]."""
    n_pairs = len(net.pairs)
    x, y, z = net.pairs.T
    pair_j, cat_s = net.cat.T
    R = np.ones(2 * n_pairs, bool)
    while True:
        W = closure(net, R)
        catalysed = np.zeros(n_pairs, bool)
        catalysed[pair_j[W[cat_s]]] = True
        keep = np.concatenate([W[x] & W[y], W[z]]) & np.tile(catalysed, 2) & R
        if (keep == R).all():
            return R
        R = keep


def raf_probability(n_max, food_max, f, networks, seed):
    """Fraction of random networks with a nonempty RAF, and its binomial SE."""
    rng = Generator(PCG64(SeedSequence(seed)))
    hits = sum(bool(max_raf(binary_polymer(n_max, food_max, f, rng)).any())
               for _ in range(networks))
    p = hits / networks
    return p, float(np.sqrt(p * (1 - p) / networks))


def f_half(n_max, food_max, f_grid, networks, seed):
    """f at which P(RAF) first crosses 0.5 upward (linear interpolation), else nan."""
    f_grid = list(f_grid)
    seeds = SeedSequence(seed).spawn(len(f_grid))
    p = [raf_probability(n_max, food_max, f, networks, s.generate_state(1)[0])[0]
         for f, s in zip(f_grid, seeds)]
    for i in range(len(p) - 1):
        if p[i] < 0.5 <= p[i + 1]:
            t = (0.5 - p[i]) / (p[i + 1] - p[i])
            return float(f_grid[i] + t * (f_grid[i + 1] - f_grid[i]))
    return float("nan")
