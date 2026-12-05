"""SPEC section 3 controls 2 and 3.  A failing control is reported, never tuned."""
import time
import unittest

import numpy as np
from numpy.random import PCG64, Generator, SeedSequence

import compartment as cp
import network as nw
import observe as ob
import population as pp

PH1 = (pp.Phase(1.0, 298.15, 1.0, 1.0),)


def params(size, founders, fusion, tau_T, sync_dt, g, m_div=1000, burn_in=0, leak=0.0):
    return pp.Params(m_div, size, founders, burn_in, fusion, tau_T, sync_dt, "tau_leap", 0.03,
                     50e3, 80e3, 298.15, PH1, True, leak, g)


def drive(net, ch, kin, prm, founders, seed, mode, reactions=True, forced_every=None, times=None):
    """Mirror of population.run for hand-built networks and founders."""
    sq = [Generator(PCG64(s)) for s in SeedSequence(seed).spawn(5)]
    if mode == "reacting":
        st, rng = pp.found(net, kin, prm, founders), sq[2]
        fnd = founders
    else:
        st, rng = pp.fresh(net, kin, prm), sq[4]
        fnd = np.zeros_like(founders)
    snaps, dil, nxt, ti, trunc = [], [], 0, 0, False
    while True:
        g = float(np.median(st.gen))
        if times is None:
            if g >= nxt:
                snaps.append(pp._snap(st, g))
                nxt = int(g) + 1
            if g >= prm.test_generation:
                break
        else:
            while ti < len(times) and st.t >= times[ti] - 1e-9:
                snaps.append(pp._snap(st, g))
                ti += 1
            if ti >= len(times):
                break
        if st.t >= pp.RUN_T_CAP:
            trunc = True
            snaps.append(pp._snap(st, g))
            break
        mult = pp._mult_at(prm, st.t)
        if not reactions:
            mult = dict(mult, m_lig=0.0, m_cleave=0.0)
        forced = None
        if forced_every and int((st.t + prm.sync_dt) / forced_every + 1e-9) > int(st.t / forced_every + 1e-9):
            forced = np.ones(len(st.counts), bool)
        st, ev = pp.step(st, net, ch, kin, prm, mult, rng, prm.sync_dt, forced, sq[3])
        if ev["transfer"]:
            dil.append((st.t, ev["dilution"]))
    return pp.Trajectory(mode, "", snaps, fnd, dict(st.totals), dil, trunc, net.names, net.food.copy())


# ----- control 2 -------------------------------------------------------------------

NAMES = ("0", "1", "01", "10", "0101", "1010")
PAIRS = [("0", "1", "01"), ("01", "01", "0101"), ("1", "0", "10"), ("10", "10", "1010")]


def nets():
    s1 = nw.from_pairs(NAMES, ("0", "1"), PAIRS, 1.0, [(0, "0101"), (1, "0101")])
    s2 = nw.from_pairs(NAMES, ("0", "1"), PAIRS, [1.0, 1e-8, 1.0, 1e-8],
                       [(0, "0101"), (1, "0101"), (2, "1010"), (3, "1010")])
    return s1, s2


KIN2 = cp.Kinetics(k_lig=2.0, k_cleave=1.0, kappa=100.0, k_food=10.0, food_conc=0.5,
                   leak=0.0, scaffold=50.0, volume_per_monomer=1.0)
OMEGA = (50.0, 1.0)


def founders2(net):
    ix = {n: i for i, n in enumerate(net.names)}
    out = np.zeros((2, len(net.names)), np.int64)
    for k, comp in enumerate(({"0": 25, "1": 25, "01": 100, "0101": 50, "10": 50},
                              {"0": 25, "1": 25, "10": 100, "1010": 50, "01": 50})):
        for n, c in comp.items():
            out[k, ix[n]] = c
    return out


def control2(net, fusion, R=8, g=10, t0=1000):
    ch = cp.channels(net)
    prm = params(64, 2, fusion, 1.0, 0.02, g)
    fnd = founders2(net)
    per, trajs, frs, snaps = [], [], [], []
    for r in range(R):
        tr = drive(net, ch, KIN2, prm, fnd, t0 + r, "reacting")
        fr = drive(net, ch, KIN2, prm, fnd, t0 + r, "fresh", times=[x.t for x in tr.snapshots])
        per.append(ob.persistence(tr, fr, g, OMEGA))
        trajs.append(tr)
        frs.append(fr)
    v = ob.verdict(per)
    D_rep, D_between = ob.divergence(trajs, g, OMEGA)
    idx = list(net.names).index("1010")
    hold = [[], []]
    for tr in trajs:
        sn = ob._pick(tr, g)
        for k in (0, 1):
            sel = sn.ancestry[:, k] >= 0.5
            hold[k].append(float((sn.counts[sel, idx] > 0).mean()))
    T_gen = float(np.mean([t.snapshots[-1].t / max(ob._pick(t, g).generation, 1) for t in trajs]))
    return {"v": v, "D_rep": D_rep, "D_between": D_between, "hold_F1": float(np.mean(hold[0])),
            "hold_F2": float(np.mean(hold[1])), "T_gen": T_gen,
            "trunc": any(t.truncated for t in trajs), "per": per,
            "t_end": max(t.snapshots[-1].t for t in trajs)}


class TestControl2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s1, s2 = nets()
        t = time.time()
        cls.a = control2(s1, 0.0)
        cls.ta = time.time() - t
        t = time.time()
        cls.b = control2(s2, 0.0)
        cls.tb = time.time() - t
        cls.Tb = cls.b["T_gen"]
        t = time.time()
        cls.c = control2(s2, 5.0 / cls.Tb)
        cls.tc = time.time() - t
        for tag, r, tt in (("a S1 f=0", cls.a, cls.ta), ("b S2 f=0", cls.b, cls.tb),
                           ("c S2 f=5/Tgen", cls.c, cls.tc)):
            v = r["v"]
            print(f"\n[control 2{tag}] {tt:.0f}s T_gen={r['T_gen']:.3f} trunc={r['trunc']} "
                  f"d_pass={v['d_pass']:.3f} d_fresh={v['d_fresh']:.3f} d_spec={v['d_spec']:.3f} "
                  f"p_pass={v['p_pass']:.4f} p_fresh={v['p_fresh']:.4f} p_spec={v['p_spec']:.4f} "
                  f"passive={v['persists_passive']} both={v['persists_both']} "
                  f"D_rep={r['D_rep']:.3f} D_between={r['D_between']:.3f} "
                  f"1010 in F1={r['hold_F1']:.3f} F2={r['hold_F2']:.3f}")

    def test_preconditions(self):
        self.assertFalse(self.b["trunc"])
        self.assertLessEqual(self.b["t_end"] / 10, 20)       # S2 founders divide within 20 tu
        self.assertLess(self.a["D_rep"], 0.1)                 # S1 descendants converge

    def test_a_s1_attractor_not_heredity(self):
        v = self.a["v"]
        self.assertFalse(v["persists_both"])
        self.assertLessEqual(abs(v["d_fresh"]), 0.05)
        self.assertLessEqual(v["d_spec"], 0.05)
        self.assertLessEqual(self.a["D_rep"], 0.1)
        self.assertLessEqual(self.a["D_between"], 0.1)
        self.assertLessEqual(v["p_pass"], 0.05)               # the passive null alone is fooled

    def test_b_s2_heritable(self):
        v = self.b["v"]
        self.assertTrue(v["persists_both"])
        self.assertGreaterEqual(v["d_fresh"], 0.15)
        self.assertGreaterEqual(v["d_spec"], 0.2)
        self.assertGreaterEqual(self.b["hold_F2"], 0.95)
        self.assertLessEqual(self.b["hold_F1"], 0.05)

    def test_c_fusion_erases_heredity(self):
        self.assertLessEqual(self.c["v"]["d_spec"], 0.5 * self.b["v"]["d_spec"])


# ----- control 3 ---------------------------------------------------------------------

class TestControl3(unittest.TestCase):
    def test_no_persistence_without_reactions(self):
        seeds = 40
        kin = cp.Kinetics(k_lig=0.0, k_cleave=0.0, kappa=100.0, k_food=0.0, food_conc=0.0,  # food unspecified in SPEC; none, so tau-leap is not throttled by food noise
                          leak=0.05, scaffold=50.0, volume_per_monomer=1.0)
        prm = params(64, 4, 0.5, 2.0, 0.25, 6, leak=0.05)  # sync_dt unspecified in SPEC; no reactions, so 0.25 is not stiff
        t0 = time.time()
        significant, dpass, syn, deg, pfresh, pvals = 0, [], 0.0, 0.0, 0, []
        for seed in range(seeds):
            net = nw.binary_polymer(4, 2, 1.5, Generator(PCG64(SeedSequence(seed).spawn(5)[0])))
            ch = cp.channels(net)
            sq = [Generator(PCG64(s)) for s in SeedSequence(10_000 + seed).spawn(5)]
            fnd = pp.burn_in(net, kin, prm, prm.phases, sq[1], 4, ch)
            per = []
            for r in range(8):
                s = 100_000 + 100 * seed + r
                tr = drive(net, ch, kin, prm, fnd, s, "reacting", forced_every=1.0)
                fr = drive(net, ch, kin, prm, fnd, s, "fresh", forced_every=1.0,
                           times=[x.t for x in tr.snapshots])
                per.append(ob.persistence(tr, fr, 6, OMEGA))
                syn += tr.totals["syn"]
                deg += tr.totals["deg"]
            v = ob.verdict(per)
            pvals.append(v["p_pass"])
            significant += v["p_pass"] <= 0.05
            dpass.append(v["d_pass"])
            pfresh += v["p_fresh"] <= 0.05
        dp = np.array(dpass)
        se = dp.std(ddof=1) / np.sqrt(seeds)
        print(f"\n[control 3] {time.time() - t0:.0f}s seeds with p_pass<=0.05: {significant}/{seeds}; "
              f"mean d_pass={dp.mean():.4f} SE={se:.4f}; p_fresh<=0.05 in {pfresh}; "
              f"syn={syn} deg={deg}")
        self.assertEqual(syn, 0.0)
        self.assertEqual(deg, 0.0)
        self.assertLessEqual(significant, 6)
        self.assertLessEqual(abs(dp.mean()), 3 * se)


if __name__ == "__main__":
    unittest.main()
