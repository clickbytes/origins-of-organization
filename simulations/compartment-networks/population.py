"""Populations of compartments: conditions, burn-in, founding, step, run.

Randomness: only Generators spawned from SeedSequence(seed).spawn(5), in the
order network, burn-in, dynamics, shadow, fresh.  Flat imports.
"""
from dataclasses import dataclass, field, replace

import numpy as np
from numpy.random import PCG64, Generator, SeedSequence

import compartment as cp
import network as nw
import scenario as sc

R_GAS = 8.314462618
BURN_T_CAP = 300.0   # [N] burn-in gives up on a compartment after this many tu
RUN_T_CAP = 500.0    # [N] run stops (truncated=True) after this many tu
LEDGER_KEYS = ("syn", "deg", "lost", "old_exported", "cat_prop", "all_prop", "rejections")


@dataclass(frozen=True)
class Phase:
    duration: float
    T_K: float
    drive_mult: float
    fusion_mult: float


@dataclass(frozen=True)
class Params:
    m_div: int
    size: int
    founders: int
    burn_in: int
    fusion_rate: float
    transfer_interval: float
    sync_dt: float
    method: str
    eps: float
    Ea_lig: float        # J/mol
    Ea_cleave: float
    T_ref: float
    phases: tuple
    cycle: bool
    leak: float
    test_generation: int


@dataclass
class State:
    counts: np.ndarray   # int64[M,N]
    old: np.ndarray      # float64[M,N]
    shadow: np.ndarray   # int64[M,N]
    ancestry: np.ndarray  # float64[M,K]
    gen: np.ndarray      # float64[M]
    t: float = 0.0
    last_transfer: float = 0.0
    totals: dict = field(default_factory=dict)


@dataclass
class Snapshot:
    generation: int
    t: float
    counts: np.ndarray
    old: np.ndarray
    shadow: np.ndarray
    ancestry: np.ndarray
    gen: np.ndarray
    totals: dict


@dataclass
class Trajectory:
    mode: str
    checksum: str
    snapshots: list
    founders: np.ndarray       # int64[K,N] (empty rows of food only in fresh mode)
    totals: dict
    dilutions: list
    truncated: bool
    names: tuple
    food: np.ndarray


def _zero_totals():
    t = {k: 0.0 for k in LEDGER_KEYS}
    t.update(discarded=0.0, old_discarded=0.0, divisions=0.0, fusions=0.0,
             fusion_mass=0.0, fusion_cross=0.0, transfers=0.0)
    return t


# ----- conditions -------------------------------------------------------

def _arrh(Ea, T, T_ref):
    return float(np.exp(-Ea / R_GAS * (1.0 / T - 1.0 / T_ref)))


def _phase_mult(ph, Ea_lig, Ea_cleave, T_ref):
    return {"m_lig": ph.drive_mult * _arrh(Ea_lig, ph.T_K, T_ref),
            "m_cleave": _arrh(Ea_cleave, ph.T_K, T_ref),
            "m_fusion": float(ph.fusion_mult)}


def multipliers(phases, t, Ea_lig, Ea_cleave, T_ref, cycle=True):
    """Arrhenius x drive multipliers at time t (Ea in J/mol).  Phases repeat if
    cycle, else the last phase persists.  Phase intervals are right-open."""
    total = sum(p.duration for p in phases)
    x = (t + 1e-9) % total if cycle else min(t + 1e-9, total)
    acc = 0.0
    for ph in phases:
        acc += ph.duration
        if x < acc:
            break
    return _phase_mult(ph, Ea_lig, Ea_cleave, T_ref)


def time_average(phases, Ea_lig, Ea_cleave, T_ref):
    """Duration-weighted mean of each multiplier over one cycle."""
    total = sum(p.duration for p in phases)
    out = {"m_lig": 0.0, "m_cleave": 0.0, "m_fusion": 0.0}
    for ph in phases:
        for k, v in _phase_mult(ph, Ea_lig, Ea_cleave, T_ref).items():
            out[k] += v * ph.duration / total
    return out


# ----- model construction -----------------------------------------------

def build(scenario):
    """Validate a scenario and return (net, ch, kin, params, streams)."""
    s = sc.validate(scenario)
    streams = [Generator(PCG64(ss)) for ss in SeedSequence(s["seed"]).spawn(5)]
    n, k, c, p, h, nu = (s[x] for x in ("network", "kinetics", "compartment",
                                        "population", "history", "numerics"))
    net = nw.binary_polymer(n["n_max"], n["food_max"], n["catalysis_per_species"], streams[0])
    frac = k["scaffold_fraction"]
    if frac == 0:
        raise ValueError("kinetics.scaffold_fraction must be positive for the volume model")
    m_div = c["division_mass"]
    # Omega = Omega0 + m_p*vpm; Omega0 is the scaffold's share of the volume at division.
    if frac == 1:
        scaffold, vpm = float(m_div), 0.0
    else:
        scaffold, vpm = frac / (1 - frac) * m_div, 1.0
    kin = cp.Kinetics(k_lig=float(k["drive"]), k_cleave=1.0, kappa=float(k["enhancement"]),
                      k_food=float(k["food_exchange"]), food_conc=float(k["food_conc"]),
                      leak=float(k["leak"]), scaffold=scaffold, volume_per_monomer=vpm)
    phases = tuple(Phase(**ph) for ph in h["phases"])
    params = Params(m_div, p["size"], p["founders"], p["burn_in_generations"],
                    float(p["fusion_rate"]), float(p["transfer_interval"]),
                    float(nu["sync_dt"]), nu["method"], float(nu["epsilon"]),
                    k["Ea_lig_kJ_mol"] * 1e3, k["Ea_cleave_kJ_mol"] * 1e3,
                    float(k["T_ref_K"]), phases, h["cycle"], float(k["leak"]),
                    nu["test_generation"])
    return net, cp.channels(net), kin, params, streams


def _mult_at(params, t):
    return multipliers(params.phases, t, params.Ea_lig, params.Ea_cleave,
                       params.T_ref, params.cycle)


def _food_counts(net, kin, mass=0.0):
    """Food at its exchange equilibrium food_conc * Omega, per food species."""
    omega = kin.scaffold + kin.volume_per_monomer * mass
    return int(round(kin.food_conc * omega))


def _chem(net, ch, kin, params, mult, counts, old, dt, rng):
    """Chemistry over dt for counts[M,N]; returns (counts, old, ledger of float[M])."""
    mult = {"m_lig": mult["m_lig"], "m_cleave": mult["m_cleave"]}
    if params.method == "tau_leap":
        return cp.tau_leap(net, ch, kin, mult, counts, old, dt, rng, params.eps)
    M = len(counts)
    n, ol = np.array(counts, np.int64), np.array(old, float)
    led = {k: np.zeros(M) for k in LEDGER_KEYS}
    ml = np.broadcast_to(np.asarray(mult["m_lig"], float), (M,))
    mc = np.broadcast_to(np.asarray(mult["m_cleave"], float), (M,))
    for i in range(M):
        n[i], ol[i], _, l = cp.ssa(net, ch, kin, {"m_lig": ml[i], "m_cleave": mc[i]},
                                   n[i], ol[i], dt, rng)
        for k in LEDGER_KEYS:
            led[k][i] = l[k]
    return n, ol, led


# ----- founders ----------------------------------------------------------

def burn_in(net, kin, params, phases, rng, K, ch=None):
    """K founders: polymer mass m_div/2 split by Dirichlet(1) plus food, each
    run alone for B generations keeping one daughter per division."""
    ch = ch or cp.channels(net)
    N = len(net.names)
    poly = ~net.food
    w = np.zeros((K, N))
    w[:, poly] = rng.dirichlet(np.ones(poly.sum()), size=K)
    counts = np.rint(w * (params.m_div / 2) / np.maximum(net.length, 1)).astype(np.int64)
    counts[:, net.food] = _food_counts(net, kin, params.m_div / 2)
    old = np.zeros((K, N))
    gens = np.zeros(K, int)
    p = replace(params, phases=tuple(phases))
    t = 0.0
    while (gens < p.burn_in).any() and t < BURN_T_CAP:
        act = np.flatnonzero(gens < p.burn_in)
        mult = _mult_at(p, t)
        counts[act], old[act], _ = _chem(net, ch, kin, p, mult, counts[act], old[act],
                                         p.sync_dt, rng)
        t += p.sync_dt
        for i in act:
            if counts[i] @ ch.polyw >= p.m_div:
                a, _, _, _, _ = cp.divide(counts[i], old[i], rng, ch.polyw)
                counts[i], old[i] = a, 0.0
                gens[i] += 1
    return counts


def _onehot(M, K):
    A = np.zeros((M, K))
    A[np.arange(M), np.arange(M) % K] = 1.0
    return A


def found(net, kin, params, founders):
    """M/K copies of each founder; shadow = founder's non-food counts."""
    K, N = founders.shape
    M = params.size
    counts = np.tile(founders, (M // K, 1)).astype(np.int64)
    ancestry = np.tile(np.eye(K), (M // K, 1))
    poly = (~net.food).astype(np.int64)
    return State(counts, counts * poly, counts * poly, ancestry, np.zeros(M),
                 0.0, 0.0, _zero_totals())


def fresh(net, kin, params):
    """Fresh-structure null: food only; groups are labelled like founders."""
    M, N = params.size, len(net.names)
    counts = np.zeros((M, N), np.int64)
    counts[:, net.food] = _food_counts(net, kin)
    return State(counts, np.zeros((M, N)), np.zeros((M, N), np.int64),
                 _onehot(M, params.founders), np.zeros(M), 0.0, 0.0, _zero_totals())


# ----- step ----------------------------------------------------------------

def step(state, net, ch, kin, params, mult, rng, dt, forced_division=None, shadow_rng=None):
    """Advance one dt: chemistry, division, shadow leak, fusion, serial transfer.
    Returns (new State, events).  ``shadow_rng`` defaults to ``rng``."""
    srng = rng if shadow_rng is None else shadow_rng
    st = State(state.counts.copy(), state.old.copy(), state.shadow.copy(),
               state.ancestry.copy(), state.gen.copy(), state.t, state.last_transfer,
               dict(state.totals) or _zero_totals())
    tot = st.totals
    ev = {"divisions": 0, "fusions": 0, "transfer": False, "dilution": 1.0}
    # 1. chemistry
    st.counts, st.old, led = _chem(net, ch, kin, params, mult, st.counts, st.old, dt, rng)
    for k in LEDGER_KEYS:
        tot[k] += float(led[k].sum())
    # 2. division
    mass = st.counts @ ch.polyw
    mask = mass >= params.m_div
    if forced_division is not None:
        f = np.asarray(forced_division)
        if f.dtype == bool:
            mask = mask | f
        else:
            mask = mask.copy()
            mask[f] = True
    extra = {k: [] for k in ("counts", "old", "shadow", "ancestry", "gen")}
    for i in np.flatnonzero(mask):
        a, oa, b, ob, q = cp.divide(st.counts[i], st.old[i], rng, ch.polyw)
        sa = srng.binomial(st.shadow[i], q)
        extra["shadow"].append(st.shadow[i] - sa)
        st.shadow[i] = sa
        st.counts[i], st.old[i] = a, oa
        st.gen[i] += 1
        extra["counts"].append(b)
        extra["old"].append(ob)
        extra["ancestry"].append(st.ancestry[i].copy())
        extra["gen"].append(st.gen[i])
        ev["divisions"] += 1
    if ev["divisions"]:
        for k in extra:
            setattr(st, k, np.concatenate([getattr(st, k), np.array(extra[k])]))
        st.counts = st.counts.astype(np.int64)
        st.shadow = st.shadow.astype(np.int64)
    tot["divisions"] += ev["divisions"]
    # 3. shadow leak (passive null: same leak, no reactions)
    st.shadow = srng.binomial(st.shadow, np.exp(-kin.leak * dt)).astype(np.int64)
    # 4. fusion
    rate = params.fusion_rate * mult.get("m_fusion", 1.0)
    p = 1.0 - np.exp(-rate * dt)
    n = len(st.counts)
    if p > 0 and n > 1:
        fused = np.zeros(n, bool)
        merged = {k: [] for k in ("counts", "old", "shadow", "ancestry", "gen")}
        mass = st.counts @ ch.polyw
        for i in rng.permutation(n):
            if fused[i] or rng.random() >= p:
                continue
            cand = np.flatnonzero(~fused)
            cand = cand[cand != i]
            if cand.size == 0:
                continue
            j = int(rng.choice(cand))
            fused[i] = fused[j] = True
            wi, wj = (mass[i], mass[j]) if mass[i] + mass[j] > 0 else (1.0, 1.0)
            merged["counts"].append(st.counts[i] + st.counts[j])
            merged["old"].append(st.old[i] + st.old[j])
            merged["shadow"].append(st.shadow[i] + st.shadow[j])
            merged["ancestry"].append((wi * st.ancestry[i] + wj * st.ancestry[j]) / (wi + wj))
            merged["gen"].append((wi * st.gen[i] + wj * st.gen[j]) / (wi + wj))
            m = min(mass[i], mass[j])
            tot["fusion_mass"] += m
            tot["fusion_cross"] += m * (1.0 - float(st.ancestry[i] @ st.ancestry[j]))
            ev["fusions"] += 1
        if ev["fusions"]:
            keep = ~fused
            for k in merged:
                old_arr = getattr(st, k)
                setattr(st, k, np.concatenate([old_arr[keep], np.array(merged[k])]))
            st.counts = st.counts.astype(np.int64)
            st.shadow = st.shadow.astype(np.int64)
        tot["fusions"] += ev["fusions"]
    # 5. serial transfer
    st.t += dt
    n = len(st.counts)
    if st.t - st.last_transfer >= params.transfer_interval - 1e-9 or n > 8 * params.size:
        st.last_transfer = st.t
        if n > params.size:
            keep = np.sort(rng.choice(n, params.size, replace=False))
            drop = np.setdiff1d(np.arange(n), keep)
            tot["discarded"] += float((st.counts[drop] @ ch.polyw).sum())
            tot["old_discarded"] += float(st.old[drop].sum())
            for k in ("counts", "old", "shadow", "ancestry", "gen"):
                setattr(st, k, getattr(st, k)[keep])
            ev["transfer"], ev["dilution"] = True, n / params.size
            tot["transfers"] += 1
    return st, ev


# ----- run -----------------------------------------------------------------

def _snap(st, g):
    return Snapshot(int(g), st.t, st.counts.copy(), st.old.copy(), st.shadow.copy(),
                    st.ancestry.copy(), st.gen.copy(), dict(st.totals))


def run(scenario, *, mode="reacting", reactions=True, forced_division=None, times=None):
    """Run one replicate.  mode "reacting": burn-in founders, shadow, history;
    mode "fresh": food-only start, same kinetics and history, on the fresh stream.
    ``times`` (sorted) gives snapshot times; otherwise one snapshot at each
    integer median generation up to numerics.test_generation."""
    if mode not in ("reacting", "fresh"):
        raise ValueError("mode must be reacting or fresh")
    net, ch, kin, params, streams = build(scenario)
    _, burn_rng, dyn_rng, shadow_rng, fresh_rng = streams
    N = len(net.names)
    if mode == "reacting":
        founders = burn_in(net, kin, params, params.phases, burn_rng, params.founders, ch)
        st, rng = found(net, kin, params, founders), dyn_rng
    else:
        founders = np.zeros((params.founders, N), np.int64)
        st, rng = fresh(net, kin, params), fresh_rng
    srng = shadow_rng
    snaps, dilutions = [], []
    times = None if times is None else [float(x) for x in times]
    nxt, ti, truncated = 0, 0, False
    while True:
        g = float(np.median(st.gen))
        if times is None:
            if g >= nxt:
                snaps.append(_snap(st, g))
                nxt = int(g) + 1
            if g >= params.test_generation:
                break
        else:
            while ti < len(times) and st.t >= times[ti] - 1e-9:
                snaps.append(_snap(st, g))
                ti += 1
            if ti >= len(times):
                break
        if st.t >= RUN_T_CAP:
            truncated = True
            snaps.append(_snap(st, g))
            break
        mult = _mult_at(params, st.t)
        if not reactions:
            mult = dict(mult, m_lig=0.0, m_cleave=0.0)
        st, ev = step(st, net, ch, kin, params, mult, rng, params.sync_dt,
                      forced_division, srng)
        forced_division = None
        if ev["transfer"]:
            dilutions.append((st.t, ev["dilution"]))
    return Trajectory(mode, sc.checksum(scenario), snaps, founders, dict(st.totals),
                      dilutions, truncated, net.names, net.food.copy())
