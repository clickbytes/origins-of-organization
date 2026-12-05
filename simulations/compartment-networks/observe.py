"""Observables: similarity, persistence, verdicts, divergence, flows, threshold.

Concentrations are counts / Omega of the host compartment, Omega = scaffold +
volume_per_monomer * polymer mass; ``omega`` below is the pair
(scaffold, volume_per_monomer).  Flat imports; numpy only.
"""
import math

import numpy as np

LN81 = math.log(81.0)
SIGN_FLIP_EXACT_MAX = 22


def omega_params(scenario):
    """(scaffold, volume_per_monomer) exactly as population.build derives them."""
    frac = scenario["kinetics"]["scaffold_fraction"]
    m_div = scenario["compartment"]["division_mass"]
    if frac == 1:
        return float(m_div), 0.0
    return frac / (1 - frac) * m_div, 1.0


# ----- similarity -----------------------------------------------------------

def similarity(c, ref):
    """1 - Bray-Curtis on the last axis; c[..., n] against ref[n].  0/0 gives 1."""
    c = np.asarray(c, float)
    ref = np.asarray(ref, float)
    num = np.abs(c - ref).sum(-1)
    den = (c + ref).sum(-1)
    return 1.0 - np.divide(num, den, out=np.zeros_like(num), where=den > 0)


def _polyw(traj):
    return np.array([len(n) for n in traj.names], float) * ~traj.food


def _conc(traj, counts, host_counts, omega):
    """Non-food concentrations of ``counts`` in hosts described by host_counts."""
    pw = _polyw(traj)
    om = omega[0] + omega[1] * (host_counts @ pw)
    return (counts * ~traj.food) / om[:, None]


def _pick(traj, g):
    for s in traj.snapshots:
        if s.generation >= g:
            return s
    return traj.snapshots[-1]


def _nearest_t(traj, t):
    return min(traj.snapshots, key=lambda s: abs(s.t - t))


def _mean_sim(c, sel, ref):
    return float(similarity(c[sel], ref).mean()) if sel.any() else float("nan")


def persistence(traj, fresh_traj, g, omega=(1.0, 0.0)):
    """Per founder S_obs, S_pass, S_fresh, S_cross and their differences.

    Compartments with ancestry_k >= 0.5 belong to founder k.  S_pass uses the
    shadow (concentration = shadow / Omega of its host); S_fresh uses the fresh
    snapshot nearest in time; S_cross uses compartments of the other founders
    against founder k's reference.  d_* are means over founders of S_obs minus
    the null.  Founders with no compartments are NaN and skipped."""
    snap = _pick(traj, g)
    fsnap = _nearest_t(fresh_traj, snap.t)
    K = len(traj.founders)
    c0 = _conc(traj, traj.founders, traj.founders, omega)
    c = _conc(traj, snap.counts, snap.counts, omega)
    cs = _conc(traj, snap.shadow, snap.counts, omega)
    cf = _conc(traj, fsnap.counts, fsnap.counts, omega)
    out = {k: np.full(K, np.nan) for k in ("S_obs", "S_pass", "S_fresh", "S_cross")}
    for k in range(K):
        sel = snap.ancestry[:, k] >= 0.5
        fsel = fsnap.ancestry[:, k] >= 0.5
        other = (snap.ancestry >= 0.5)[:, [j for j in range(K) if j != k]].any(1) & ~sel
        out["S_obs"][k] = _mean_sim(c, sel, c0[k])
        out["S_pass"][k] = _mean_sim(cs, sel, c0[k])
        out["S_fresh"][k] = _mean_sim(cf, fsel, c0[k])
        out["S_cross"][k] = _mean_sim(c, other, c0[k])
    for name, null in (("d_pass", "S_pass"), ("d_fresh", "S_fresh"), ("d_spec", "S_cross")):
        diff = out["S_obs"] - out[null]
        out[name] = float(np.nanmean(diff)) if np.isfinite(diff).any() else float("nan")
    out["generation"] = snap.generation
    out["t"] = snap.t
    return out


# ----- tests and verdicts --------------------------------------------------------

def sign_flip_p(d):
    """Exact one-sided sign-flip p: share of the 2^R sign patterns whose sum
    is >= the observed sum (H1: mean > 0).  Beyond 22 replicates a seeded
    Monte Carlo of 2^20 patterns is used."""
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    R = len(d)
    if R == 0:
        return 1.0
    obs = d.sum()
    tol = 1e-12 * max(1.0, float(np.abs(d).sum()))
    if R <= SIGN_FLIP_EXACT_MAX:
        bits = (np.arange(2 ** R)[:, None] >> np.arange(R)) & 1
        sums = (bits * 2.0 - 1.0) @ d
        return float((sums >= obs - tol).sum() / 2 ** R)
    rng = np.random.default_rng(0)
    signs = rng.integers(0, 2, size=(2 ** 20, R)) * 2.0 - 1.0
    return float(((signs @ d >= obs - tol).sum() + 1) / (2 ** 20 + 1))


def verdict(per_replicate, alpha=0.05, min_effect=0.05):
    """Two verdicts, never merged: persists_passive (passive null only) and
    persists_both (passive and fresh nulls).  d_spec is reported, not required."""
    out = {"n_replicates": len(per_replicate), "alpha": alpha, "min_effect": min_effect}
    for name in ("pass", "fresh", "spec"):
        d = np.array([r[f"d_{name}"] for r in per_replicate], float)
        out[f"d_{name}"] = float(np.nanmean(d)) if np.isfinite(d).any() else float("nan")
        out[f"p_{name}"] = sign_flip_p(d)
    out["persists_passive"] = bool(out["p_pass"] <= alpha and out["d_pass"] >= min_effect)
    out["persists_both"] = bool(out["persists_passive"] and out["p_fresh"] <= alpha
                                and out["d_fresh"] >= min_effect)
    return out


# ----- divergence ------------------------------------------------------------------

def _bc_dist(a, b):
    return float(1.0 - similarity(a, b))


def _founder_means(traj, g, omega):
    snap = _pick(traj, g)
    c = _conc(traj, snap.counts, snap.counts, omega)
    K = len(traj.founders)
    return np.array([c[snap.ancestry[:, k] >= 0.5].mean(0) if (snap.ancestry[:, k] >= 0.5).any()
                     else np.full(c.shape[1], np.nan) for k in range(K)])


def divergence(trajs, g, omega=(1.0, 0.0)):
    """(D_rep, D_between), Bray-Curtis distances between founder-mean
    concentration vectors.  D_rep: between replicates of one founder (mean over
    founders and replicate pairs); with a single trajectory it falls back to
    the distance between copies (individual compartments) of one founder in
    that run.  D_between: between founders within a replicate (mean over pairs
    and replicates)."""
    means = [_founder_means(t, g, omega) for t in trajs]
    K = means[0].shape[0]
    between = [_bc_dist(m[a], m[b]) for m in means for a in range(K) for b in range(a + 1, K)
               if np.isfinite(m[a]).all() and np.isfinite(m[b]).all()]
    rep = []
    if len(trajs) > 1:
        for k in range(K):
            for i in range(len(means)):
                for j in range(i + 1, len(means)):
                    if np.isfinite(means[i][k]).all() and np.isfinite(means[j][k]).all():
                        rep.append(_bc_dist(means[i][k], means[j][k]))
    else:
        t = trajs[0]
        snap = _pick(t, g)
        c = _conc(t, snap.counts, snap.counts, omega)
        for k in range(K):
            cc = c[snap.ancestry[:, k] >= 0.5]
            if len(cc) > 1:
                m = cc.mean(0)
                rep.append(float(np.mean([_bc_dist(x, m) for x in cc])))
    nan = float("nan")
    return (float(np.mean(rep)) if rep else nan, float(np.mean(between)) if between else nan)


# ----- flows ------------------------------------------------------------------------

def flows(traj, fresh_traj=None, fusion_rate=None, leak=None):
    """Isotope-counterpart flows from the trajectory.  Exact: phi_cat, J_inc
    (population totals), x_fus (fusion_cross), T_gen.  Approximate: F_old
    (label units follow compartment._labels and the founders' label is seeded
    one per molecule, so F_old is normalised to its first snapshot), k_turn
    (log-linear fit over snapshots with F_old > 0), J_inc and x_fus (population
    totals over the snapshots, per generation).  Not supported (NaN): k_up,
    k_down, because population keeps only population-level ledger totals, not
    per-compartment phi_cat; for the fresh run a population-level proxy
    ``fresh_active`` (share of compartments holding polymer) is given instead."""
    pw = _polyw(traj)
    snaps = traj.snapshots
    gen = np.array([float(np.median(s.gen)) for s in snaps])
    mass = np.array([float((s.counts @ pw).sum()) for s in snaps])
    old = np.array([float(s.old.sum()) for s in snaps])
    shadow = np.array([float((s.shadow @ pw).sum()) for s in snaps])
    with np.errstate(divide="ignore", invalid="ignore"):
        raw = np.where(mass > 0, old / mass, np.nan)
        F_old = raw / raw[0] if np.isfinite(raw[0]) and raw[0] > 0 else raw
        F_shadow = np.where(mass > 0, shadow / mass, np.nan)
    ok = np.isfinite(F_old) & (F_old > 0)
    k_turn = float(-np.polyfit(gen[ok], np.log(F_old[ok]), 1)[0]) if ok.sum() >= 2 and np.ptp(gen[ok]) > 0 else float("nan")
    tot = traj.totals
    dg = gen[-1] - gen[0]
    first, last = snaps[0].totals, snaps[-1].totals
    mean_mass = float(mass.mean()) if len(mass) else float("nan")
    J_inc = ((last["syn"] - first["syn"]) / (mean_mass * dg)
             if dg > 0 and mean_mass > 0 else float("nan"))
    x_fus = (last["fusion_cross"] - first["fusion_cross"]) / dg if dg > 0 else float("nan")
    T_gen = snaps[-1].t / gen[-1] if gen[-1] > 0 else float("nan")
    phi = tot["cat_prop"] / tot["all_prop"] if tot["all_prop"] > 0 else float("nan")
    out = {"F_old": F_old, "F_shadow": F_shadow, "generation": gen, "k_turn": k_turn,
           "J_inc": J_inc, "x_fus": x_fus, "phi_cat": phi, "k_up": float("nan"),
           "k_down": float("nan"), "T_gen": T_gen,
           "f_Tgen": fusion_rate * T_gen if fusion_rate is not None else float("nan"),
           "delta_Tgen": leak * T_gen if leak is not None else float("nan"),
           "approximate": ("F_old", "k_turn", "J_inc", "x_fus"),
           "unsupported": ("k_up", "k_down")}
    if fresh_traj is not None:
        fs = fresh_traj.snapshots[-1]
        out["fresh_active"] = float(((fs.counts @ pw) > 0).mean())
    return out


# ----- logistic and threshold ------------------------------------------------------

def logistic(x, y, iters=100):
    """IRLS logistic regression of y (0/1 or proportions) on x.
    P(y=1) = 1/(1+exp(-slope (x - x50))).  Returns (x50, slope, width_decades)
    with width = ln(81)/slope, the 10-90% span of x when x is log10 of drive.
    A tiny ridge (1e-8) keeps perfectly separated data finite."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(iters):
        eta = np.clip(X @ beta, -30, 30)
        p = 1 / (1 + np.exp(-eta))
        w = np.maximum(p * (1 - p), 1e-10)
        z = eta + (y - p) / w
        A = X.T @ (X * w[:, None]) + 1e-8 * np.eye(2)
        new = np.linalg.solve(A, X.T @ (w * z))
        if np.abs(new - beta).max() < 1e-10:
            beta = new
            break
        beta = new
    b0, b1 = beta
    if b1 == 0:
        return float("nan"), 0.0, float("inf")
    return float(-b0 / b1), float(b1), float(LN81 / abs(b1))


MIN_SMOOTH_WIDTH = 1.0   # [N] a logistic narrower than this many decades is not "smooth"
RESOLUTION = 0.01        # [N] residual sd floor, as a share of the y range


def _fit_basis(basis, y):
    """OLS of y on [1, basis]; returns (rss, coefficients)."""
    X = np.column_stack([np.ones_like(y), basis])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    r = y - X @ beta
    return float(r @ r), beta


def _aic(rss, n, k, floor):
    return n * math.log(max(rss, n * floor ** 2) / n) + 2 * k


def threshold(x, y):
    """Revised SPEC section 5 rule.  Fits a segmented (two lines with a jump at
    a breakpoint, k=5) model and the smooth monotone models logistic (k=4, width
    >= 1 decade), log-linear (k=2), power (k=3) and saturating (k=3) by least
    squares; AIC = n ln(RSS/n) + 2k with an RSS floor at the resolution
    RESOLUTION * range(y).  rule_met: delta_aic >= 10 (best smooth AIC minus
    segmented AIC) and span(x) >= 2 decades.  x is log10 drive."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    o = np.argsort(x)
    x, y = x[o], y[o]
    n = len(x)
    span = float(x[-1] - x[0])
    floor = RESOLUTION * max(float(np.ptp(y)), 1e-12)
    u = (x - x[0]) / span if span > 0 else np.zeros(n)
    fits = {}
    rss, _ = _fit_basis(x, y)
    fits["log-linear"] = (_aic(rss, n, 2, floor), {})
    best = (np.inf, None)
    for c in np.exp(np.linspace(math.log(0.2), math.log(5), 40)):
        r, _ = _fit_basis(u ** c, y)
        best = min(best, (r, c), key=lambda t: t[0])
    fits["power"] = (_aic(best[0], n, 3, floor), {"exponent": best[1]})
    best = (np.inf, None)
    for tau in np.exp(np.linspace(math.log(0.03), math.log(20), 60)):
        r, _ = _fit_basis(1 - np.exp(-u / tau), y)
        best = min(best, (r, tau), key=lambda t: t[0])
    fits["saturating"] = (_aic(best[0], n, 3, floor), {"tau": best[1]})
    best = (np.inf, None, None)
    smin = MIN_SMOOTH_WIDTH / LN81
    for s in smin * np.exp(np.linspace(0, math.log(max(span, 1.0) * 10 / smin), 40)):
        for x50 in np.linspace(x[0] - span * 0.25, x[-1] + span * 0.25, 120):
            r, _ = _fit_basis(1 / (1 + np.exp(-(x - x50) / s)), y)
            if r < best[0]:
                best = (r, x50, s)
    fits["logistic"] = (_aic(best[0], n, 4, floor), {"x50": best[1], "width_decades": LN81 * best[2]})
    seg = (np.inf, None)
    for i in range(2, n - 1):
        bp = 0.5 * (x[i - 1] + x[i])
        tot = 0.0
        for sl in (slice(0, i), slice(i, n)):
            r, _ = _fit_basis(x[sl], y[sl])
            tot += r
        if tot < seg[0]:
            seg = (tot, bp)
    if seg[1] is None:
        return {"rule_met": False, "delta_aic": float("nan"), "breakpoint": float("nan"),
                "best_smooth": None, "span": span, "aic": fits}
    aic_seg = _aic(seg[0], n, 5, floor)
    name = min(fits, key=lambda k: fits[k][0])
    d_aic = fits[name][0] - aic_seg
    return {"rule_met": bool(d_aic >= 10 and span >= 2), "delta_aic": float(d_aic),
            "breakpoint": float(seg[1]), "best_smooth": name, "best_smooth_params": fits[name][1],
            "span": span, "aic_segmented": aic_seg, "aic": {k: v[0] for k, v in fits.items()}}
