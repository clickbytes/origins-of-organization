"""Sampling designs, Sobol indices, and the run_point / screen / scan / twin driver.

Flat imports.  BOUNDS are the SPEC section 4 ranges, proposed for T-0013, not fixed.
"""
import argparse
import copy
import csv
import hashlib
import json
import os
import sys
import time

import numpy as np

import observe as ob
import population as pp
import scenario as sc

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = ("network.py", "scenario.py", "compartment.py", "population.py",
           "observe.py", "sweep.py")

# name -> (lo, hi, scale); scale is log | linear | int.  Proposed for T-0013, not fixed.
BOUNDS = {
    "n_max": (4, 7, "int"),
    "f": (0.25, 4.0, "log"),
    "kappa": (10.0, 1e4, "log"),
    "drive": (1e-2, 1e2, "log"),
    "food_conc": (0.01, 0.5, "log"),
    "k_food": (0.1, 100.0, "log"),
    "leak": (1e-3, 1.0, "log"),
    "fusion": (1e-3, 10.0, "log"),
    "m_div": (1e2, 1e5, "log"),
    "tau_T": (0.5, 20.0, "log"),
    "T_swing": (0.0, 40.0, "linear"),
    "period": (0.5, 50.0, "log"),
    "a_D": (0.0, 0.9, "linear"),
}


# ----- designs ----------------------------------------------------------------

def latin_hypercube(n, d, rng):
    """n points in [0,1]^d, one per stratum in every column."""
    u = (np.arange(n)[:, None] + rng.random((n, d))) / n
    for j in range(d):
        u[:, j] = u[rng.permutation(n), j]
    return u


def saltelli(n, d, rng):
    """(A, B, AB): A, B are n x d; AB[i] is A with column i taken from B."""
    A, B = rng.random((n, d)), rng.random((n, d))
    AB = np.repeat(A[None], d, axis=0)
    for i in range(d):
        AB[i][:, i] = B[:, i]
    return A, B, AB


def _indices(fA, fB, fAB):
    V = np.var(np.concatenate([fA, fB]))
    S1 = np.mean(fB * (fAB - fA), axis=1) / V                 # Saltelli 2010
    ST = 0.5 * np.mean((fA - fAB) ** 2, axis=1) / V           # Jansen 1999
    return S1, ST


def sobol_indices(fA, fB, fAB, boot=200, rng=None):
    """First-order (Saltelli 2010) and total (Jansen 1999) indices with
    bootstrap 90% percentile intervals.  fAB has shape (d, n)."""
    fA, fB, fAB = (np.asarray(a, float) for a in (fA, fB, fAB))
    rng = rng or np.random.default_rng(0)
    S1, ST = _indices(fA, fB, fAB)
    n = len(fA)
    b1, bt = [], []
    for _ in range(boot):
        idx = rng.integers(0, n, n)
        s1, st = _indices(fA[idx], fB[idx], fAB[:, idx])
        b1.append(s1)
        bt.append(st)
    q = lambda b: np.percentile(np.array(b), [5, 95], axis=0).T
    return {"S1": S1, "ST": ST, "S1_ci": q(b1) if boot else None, "ST_ci": q(bt) if boot else None}


def scale(u, bounds):
    """Map u[n,d] in [0,1] to a list of dicts using bounds (ordered dict)."""
    names = list(bounds)
    out = []
    for row in np.atleast_2d(u):
        pt = {}
        for v, name in zip(row, names):
            lo, hi, kind = bounds[name]
            if kind == "log":
                pt[name] = float(lo * (hi / lo) ** v)
            elif kind == "linear":
                pt[name] = float(lo + (hi - lo) * v)
            elif kind == "int":
                pt[name] = int(min(hi, lo + int(np.floor(v * (hi - lo + 1)))))
            else:
                raise ValueError(f"unknown scale {kind!r} for {name}")
        out.append(pt)
    return out


# ----- scenario <-> parameters ---------------------------------------------------

def apply_params(base, pt):
    """Copy of base with the sweep parameters in pt written in.  The two history
    phases are T_ref +/- T_swing/2 and drive_mult 1 +/- a_D, each lasting half a
    period, rounded to a multiple of sync_dt (at least one step)."""
    s = copy.deepcopy(base)
    k, c, p = s["kinetics"], s["compartment"], s["population"]
    if "n_max" in pt:
        s["network"]["n_max"] = int(pt["n_max"])
    for name, section, key in (("f", s["network"], "catalysis_per_species"),
                               ("kappa", k, "enhancement"), ("drive", k, "drive"),
                               ("food_conc", k, "food_conc"), ("k_food", k, "food_exchange"),
                               ("leak", k, "leak"), ("fusion", p, "fusion_rate"),
                               ("tau_T", p, "transfer_interval")):
        if name in pt:
            section[key] = float(pt[name])
    if "m_div" in pt:
        c["division_mass"] = int(round(pt["m_div"]))
    if {"T_swing", "period", "a_D"} & pt.keys():
        dt = s["numerics"]["sync_dt"]
        period = pt.get("period", 2 * s["history"]["phases"][0]["duration"])
        half = max(1, int(round(period / 2 / dt))) * dt
        Tr, sw, aD = k["T_ref_K"], pt.get("T_swing", 0.0), pt.get("a_D", 0.0)
        s["history"]["phases"] = [
            {"duration": half, "T_K": Tr + sw / 2, "drive_mult": 1 + aD, "fusion_mult": 1.0},
            {"duration": half, "T_K": Tr - sw / 2, "drive_mult": 1 - aD, "fusion_mult": 1.0}]
    return sc.validate(s)


def extract_params(s):
    k, ph = s["kinetics"], s["history"]["phases"]
    two = len(ph) == 2
    return {"n_max": s["network"]["n_max"], "f": s["network"]["catalysis_per_species"],
            "kappa": k["enhancement"], "drive": k["drive"], "food_conc": k["food_conc"],
            "k_food": k["food_exchange"], "leak": k["leak"],
            "fusion": s["population"]["fusion_rate"], "m_div": s["compartment"]["division_mass"],
            "tau_T": s["population"]["transfer_interval"],
            "T_swing": abs(ph[0]["T_K"] - ph[1]["T_K"]) if two else 0.0,
            "period": sum(p["duration"] for p in ph),
            "a_D": abs(ph[0]["drive_mult"] - ph[1]["drive_mult"]) / 2 if two else 0.0}


def twin_scenario(s):
    """Constant-history twin: one phase at the time-averaged multipliers
    (T solves m_cleave = mean, drive_mult supplies the mean m_lig)."""
    p = pp.build(s)[3]
    avg = pp.time_average(p.phases, p.Ea_lig, p.Ea_cleave, p.T_ref)
    if p.Ea_cleave > 0:
        T = 1.0 / (1.0 / p.T_ref - np.log(avg["m_cleave"]) * pp.R_GAS / p.Ea_cleave)
    else:
        T = p.T_ref
    t = copy.deepcopy(s)
    t["history"]["phases"] = [{"duration": sum(x.duration for x in p.phases), "T_K": float(T),
                               "drive_mult": avg["m_lig"] / pp._arrh(p.Ea_lig, T, p.T_ref),
                               "fusion_mult": avg["m_fusion"]}]
    return sc.validate(t)


# ----- running -------------------------------------------------------------------------

def code_sha256():
    h = hashlib.sha256()
    for name in SOURCES:
        with open(os.path.join(HERE, name), "rb") as f:
            h.update(f.read())
    return h.hexdigest()


OBS_COLUMNS = ("S_obs", "S_pass", "S_fresh", "S_cross", "d_pass", "d_fresh", "d_spec",
               "p_pass", "p_fresh", "p_spec", "persists_passive", "persists_both",
               "D_rep", "D_between", "phi_cat", "T_gen", "rejections", "wall_s")
COLUMNS = (("run_id", "scenario_sha256", "code_sha256", "seed", "command")
           + tuple(BOUNDS) + ("has_raf", "raf_size") + OBS_COLUMNS)


def run_point(scenario, out_dir, command=""):
    """Run numerics.replicates replicates (seed + r; each redraws network,
    founders and dynamics) with a paired fresh run, append a CSV row to
    out_dir/results.csv and save the scenario under its checksum."""
    import network as nw
    t0 = time.time()
    s = sc.validate(copy.deepcopy(scenario))
    R = s["numerics"]["replicates"]
    g = s["numerics"]["test_generation"]
    omega = ob.omega_params(s)
    per, S, rej, phi, tg, dr, db, raf, rsz = [], [], 0.0, [], [], [], [], [], []
    for r in range(R):
        sr = copy.deepcopy(s)
        sr["seed"] = s["seed"] + r
        tr = pp.run(sr)
        fr = pp.run(sr, mode="fresh", times=[x.t for x in tr.snapshots])
        res = ob.persistence(tr, fr, g, omega)
        per.append(res)
        S.append([np.nanmean(res[k]) if np.isfinite(res[k]).any() else np.nan
                  for k in ("S_obs", "S_pass", "S_fresh", "S_cross")])
        rej += tr.totals["rejections"] + fr.totals["rejections"]
        fl = ob.flows(tr)
        phi.append(fl["phi_cat"])
        tg.append(fl["T_gen"])
        a, b = ob.divergence([tr], g, omega)
        dr.append(a)
        db.append(b)
        net, *_ = pp.build(sr)
        m = nw.max_raf(net)
        raf.append(bool(m.any()))
        rsz.append(int(m.sum()))
    v = ob.verdict(per)
    S = np.nanmean(np.array(S), axis=0)
    sha = sc.checksum(s)
    row = {"run_id": sha[:12], "scenario_sha256": sha, "code_sha256": code_sha256(),
           "seed": s["seed"], "command": command, **extract_params(s),
           "has_raf": float(np.mean(raf)), "raf_size": float(np.mean(rsz)),
           "S_obs": S[0], "S_pass": S[1], "S_fresh": S[2], "S_cross": S[3],
           **{k: v[k] for k in ("d_pass", "d_fresh", "d_spec", "p_pass", "p_fresh", "p_spec",
                                "persists_passive", "persists_both")},
           "D_rep": float(np.nanmean(dr)), "D_between": float(np.nanmean(db)),
           "phi_cat": float(np.nanmean(phi)), "T_gen": float(np.nanmean(tg)),
           "rejections": rej, "wall_s": time.time() - t0}
    os.makedirs(os.path.join(out_dir, "scenarios"), exist_ok=True)
    with open(os.path.join(out_dir, "scenarios", sha + ".json"), "w") as f:
        json.dump(s, f, sort_keys=True, indent=1)
    path = os.path.join(out_dir, "results.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        if new:
            w.writeheader()
        w.writerow(row)
    return row


def small_base():
    """Reduced base for smoke runs only."""
    s = sc.default_scenario()
    s["network"].update(n_max=4)
    s["compartment"]["division_mass"] = 60
    s["population"].update(size=16, founders=4, burn_in_generations=1)
    s["numerics"].update(test_generation=2, replicates=2)
    return s


SMALL_BOUNDS = dict(BOUNDS, n_max=(4, 4, "int"), m_div=(50, 100, "log"),
                    tau_T=(0.5, 3.0, "log"), period=(0.5, 5.0, "log"),
                    drive=(3.0, 30.0, "log"), kappa=(100.0, 1e3, "log"),
                    food_conc=(0.1, 0.5, "log"), leak=(1e-3, 0.05, "log"))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sweep")
    ap.add_argument("cmd", choices=("screen", "scan", "twin"))
    ap.add_argument("param", nargs="?")
    ap.add_argument("--out", default="out")
    ap.add_argument("--n", type=int, default=64)
    ap.add_argument("--design", choices=("lhs", "saltelli"), default="saltelli")
    ap.add_argument("--seed", type=int, default=12345)
    ap.add_argument("--small", action="store_true", help="reduced base and bounds (smoke only)")
    ap.add_argument("--scenario", help="JSON scenario file (scan, twin); default base")
    args = ap.parse_args(argv)
    command = "sweep " + " ".join(argv if argv is not None else sys.argv[1:])
    base = small_base() if args.small else sc.default_scenario()
    if args.scenario:
        with open(args.scenario) as f:
            base = json.load(f)
    bounds = SMALL_BOUNDS if args.small else BOUNDS
    rng = np.random.default_rng(args.seed)
    rows = []
    if args.cmd == "screen":
        d = len(bounds)
        if args.design == "lhs":
            u = latin_hypercube(args.n, d, rng)
        else:
            A, B, AB = saltelli(args.n, d, rng)
            u = np.vstack([A, B] + list(AB))
        for i, pt in enumerate(scale(u, bounds)):
            s = apply_params(base, pt)
            s["seed"] = args.seed + 1000 * i
            rows.append(run_point(s, args.out, command))
    elif args.cmd == "scan":
        if args.param not in bounds:
            raise ValueError(f"scan needs a PARAM from {sorted(bounds)}")
        lo, hi, kind = bounds[args.param]
        n = args.n if args.n != 64 else 13
        for i, u in enumerate(np.linspace(0, 1, n)):
            s = apply_params(base, scale(np.array([[u]]), {args.param: bounds[args.param]})[0])
            s["seed"] = args.seed + i
            s["numerics"]["replicates"] = base["numerics"]["replicates"]
            rows.append(run_point(s, args.out, command))
    else:
        for tag, s in (("cycled", base), ("constant", twin_scenario(base))):
            rows.append(run_point(s, args.out, command + f" [{tag}]"))
    return rows


if __name__ == "__main__":
    main()
