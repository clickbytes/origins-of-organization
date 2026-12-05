"""Well-mixed compartment kinetics: channels, propensities, SSA, tau-leap.

Channel order (C = 2P + 2F + N): P ligations, P cleavages, F food-in,
F food-out, N leak.  Concentrations are counts / Omega, with
Omega = Omega0 + m_p * volume_per_monomer; Omega0 is ``Kinetics.scaffold``.
``mult`` is a dict with keys "m_lig" and "m_cleave" (scalar or float[M]).
Randomness: only the np.random.Generator passed in.
"""
from dataclasses import dataclass

import numpy as np

import network as nw


@dataclass(frozen=True)
class Kinetics:
    k_lig: float
    k_cleave: float
    kappa: float
    k_food: float
    food_conc: float
    leak: float
    scaffold: float            # Omega0
    volume_per_monomer: float


@dataclass(frozen=True)
class Channels:
    V: np.ndarray        # int64[N,C]
    gain: np.ndarray     # int64[C] polymer (non-food) monomer gain per firing
    vneg: np.ndarray     # float64[N,C] molecules consumed per firing
    lab_to: np.ndarray   # float64[N,C] share of the moved label received
    cat: np.ndarray      # float64[P,N]
    polyw: np.ndarray    # float64[N] polymer monomers per molecule
    food_idx: np.ndarray
    P: int
    F: int
    N: int
    g_base: np.ndarray   # float64[N] highest reaction order consuming species
    dimer: np.ndarray    # bool[N]
    reactant: np.ndarray  # bool[N]

    @property
    def C(self):
        return self.V.shape[1]

    @property
    def export_cols(self):
        return np.arange(2 * self.P + self.F, self.C)


def channels(net):
    P, N = len(net.pairs), len(net.names)
    fi = np.flatnonzero(net.food)
    F = len(fi)
    C = 2 * P + 2 * F + N
    V = np.zeros((N, C), np.int64)
    V[:, :2 * P] = nw.stoichiometry(net)
    for k, i in enumerate(fi):
        V[i, 2 * P + k] = 1
        V[i, 2 * P + F + k] = -1
    V[np.arange(N), 2 * P + 2 * F + np.arange(N)] = -1
    polyw = (net.length * ~net.food).astype(float)
    gain = polyw @ V
    vneg = np.maximum(-V, 0).astype(float)
    lab_to = np.zeros((N, C))
    x, y, z = net.pairs.T
    cols = np.arange(P)
    lz = net.length[z].astype(float)
    np.add.at(lab_to, (z, cols), 1.0)
    np.add.at(lab_to, (x, cols + P), net.length[x] / lz)
    np.add.at(lab_to, (y, cols + P), net.length[y] / lz)
    order = vneg.sum(0)
    g_base = np.zeros(N)
    for c in range(C):
        idx = vneg[:, c] > 0
        g_base[idx] = np.maximum(g_base[idx], order[c])
    return Channels(V, gain, vneg, lab_to, nw.catalyst_matrix(net), polyw, fi, P, F, N,
                    g_base, (vneg == 2).any(1), g_base > 0)


def _mult(mult, M):
    ml = np.broadcast_to(np.asarray(mult["m_lig"], float), (M,))[:, None]
    mc = np.broadcast_to(np.asarray(mult["m_cleave"], float), (M,))[:, None]
    return ml, mc


def _prop(net, ch, kin, mult, counts):
    counts = np.asarray(counts)
    M = counts.shape[0]
    omega = kin.scaffold + kin.volume_per_monomer * (counts @ ch.polyw)
    if (omega <= 0).any():
        raise ValueError("volume Omega must be positive")
    om = omega[:, None]
    ml, mc = _mult(mult, M)
    e = net.spont + kin.kappa * ((counts / om) @ ch.cat.T)
    x, y, z = net.pairs.T
    ny = np.maximum(counts[:, y] - (x == y), 0)
    lig = kin.k_lig * ml * e * counts[:, x] * ny / om
    cle = kin.k_cleave * mc * e * counts[:, z]
    fin = np.broadcast_to(kin.k_food * kin.food_conc * om, (M, ch.F))
    fout = kin.k_food * counts[:, ch.food_idx]
    leak = kin.leak * counts
    a = np.concatenate([lig, cle, fin, fout, leak], axis=1).astype(float)
    frac = np.divide(e - net.spont, e, out=np.zeros_like(e), where=e > 0)
    return a, lig * frac


def propensities(net, ch, kin, mult, counts):
    """float64[M,C] propensities for counts[M,N]."""
    return _prop(net, ch, kin, mult, counts)[0]


def _labels(ch, n, old, K):
    """Move labels for firing counts K[M,C] taken from counts n[M,N] (before).
    Returns (new_old, exported[M])."""
    consumed = K @ ch.vneg.T
    r = np.where(consumed > n, n / np.where(consumed > 0, consumed, 1.0), 1.0)
    per = np.where(n > 0, old / np.maximum(n, 1), 0.0) * r
    flow = K * (per @ ch.vneg)
    new = old - per * consumed + flow @ ch.lab_to.T
    return new, flow[:, ch.export_cols].sum(1)


def _new_ledger(M):
    return {k: np.zeros(M) for k in
            ("syn", "deg", "lost", "old_exported", "cat_prop", "all_prop", "rejections")}


def _book(ch, led, K, expo):
    P = ch.P
    g = K[:, :2 * P] * ch.gain[:2 * P]
    led["syn"] += np.where(g > 0, g, 0).sum(1)
    led["deg"] += np.where(g < 0, -g, 0).sum(1)
    led["lost"] += K[:, 2 * P + 2 * ch.F:] @ ch.polyw
    led["old_exported"] += expo


def ssa(net, ch, kin, mult, counts, old, t_span, rng, stop_mass=np.inf):
    """Gillespie direct method for one compartment.  Returns
    (counts, old, elapsed, ledger); ledger values are floats plus ``events``."""
    n = np.array(counts, np.int64)[None]
    ol = np.array(old, float)[None]
    led = _new_ledger(1)
    t, events = 0.0, 0
    while t < t_span and float(n[0] @ ch.polyw) < stop_mass:
        a, cat = _prop(net, ch, kin, mult, n)
        a0 = a[0].sum()
        if a0 <= 0:
            t = t_span
            break
        dt = rng.exponential(1.0 / a0)
        if t + dt > t_span:
            t = t_span
            break
        c = int(np.searchsorted(np.cumsum(a[0]), rng.random() * a0, side="right"))
        c = min(c, ch.C - 1)
        led["cat_prop"] += cat[0].sum() * dt
        led["all_prop"] += a[0, :ch.P].sum() * dt
        K = np.zeros((1, ch.C))
        K[0, c] = 1.0
        ol, expo = _labels(ch, n, ol, K)
        _book(ch, led, K, expo)
        n = n + ch.V[:, c][None]
        t += dt
        events += 1
    out = {k: float(v[0]) for k, v in led.items()}
    out["events"] = events
    return n[0], ol[0], t, out


def tau_leap(net, ch, kin, mult, counts, old, t_span, rng, eps=0.03):
    """Vectorised explicit tau-leap (Cao-Gillespie-Petzold 2006 step bound).
    Returns (counts[M,N], old[M,N], ledger of float[M])."""
    n = np.array(counts, np.int64)
    ol = np.array(old, float)
    M = n.shape[0]
    led = _new_ledger(M)
    t = np.zeros(M)
    V2 = (ch.V ** 2).astype(float)
    while True:
        act = np.flatnonzero(t < t_span)
        if act.size == 0:
            break
        na = n[act]
        sub = {k: (np.asarray(v)[act] if np.ndim(v) else v) for k, v in mult.items()}
        a, cat = _prop(net, ch, kin, sub, na)
        mu = a @ ch.V.T
        sig = a @ V2.T
        g = ch.g_base + np.where(ch.dimer, 1.0 / np.maximum(na - 1, 1), 0.0)
        bound = np.maximum(eps * na / np.where(g > 0, g, 1), 1.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = np.where(mu != 0, bound / np.abs(mu), np.inf)
            t2 = np.where(sig > 0, bound ** 2 / sig, np.inf)
        tau = np.where(ch.reactant, np.minimum(t1, t2), np.inf).min(1)
        tau = np.minimum(tau, t_span - t[act])
        halv = np.zeros(act.size, int)
        todo = np.ones(act.size, bool)
        K = np.zeros((act.size, ch.C))
        while todo.any():
            i = np.flatnonzero(todo)
            K[i] = rng.poisson(a[i] * tau[i, None])
            bad = ((na[i] + K[i] @ ch.V.T) < 0).any(1)
            todo[i[~bad]] = False
            j = i[bad]
            if j.size:
                halv[j] += 1
                if (halv > 30).any():
                    raise ArithmeticError("negative count after 30 tau halvings")
                tau[j] /= 2
        ol[act], expo = _labels(ch, na, ol[act], K)
        led["cat_prop"][act] += cat.sum(1) * tau
        led["all_prop"][act] += a[:, :ch.P].sum(1) * tau
        led["rejections"][act] += halv
        sl = {k: v[act] for k, v in led.items() if k in ("syn", "deg", "lost", "old_exported")}
        _book(ch, sl, K, expo)
        for k, v in sl.items():
            led[k][act] = v
        n[act] = na + (K @ ch.V.T).astype(np.int64)
        t[act] += tau
        t[act[t[act] >= t_span - 1e-12 * max(t_span, 1)]] = t_span
    return n, ol, led


def divide(counts, old, rng, poly_weight=None):
    """Binomial 1/2 split.  Labels split by count.  q = share of polymer mass
    (weights ``poly_weight`` per molecule, default 1) that goes to a."""
    n = np.asarray(counts, np.int64)
    a = rng.binomial(n, 0.5)
    b = n - a
    fa = np.where(n > 0, a / np.maximum(n, 1), 0.0)
    old = np.asarray(old, float)
    oa = old * fa
    w = np.ones(n.shape) if poly_weight is None else np.asarray(poly_weight, float)
    tot = float(n @ w)
    q = float(a @ w) / tot if tot > 0 else 0.5
    return a, oa, b, old - oa, q
