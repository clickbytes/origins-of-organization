import csv
import time
import unittest
from pathlib import Path

import numpy as np
from numpy.random import PCG64, Generator

import compartment as cp
import network as nw

CSV = Path(__file__).resolve().parents[2] / "analysis/results/dimensional-reduction.csv"
ONE = {"m_lig": 1.0, "m_cleave": 1.0}


def rng(seed):
    return Generator(PCG64(seed))


def small_net():
    return nw.binary_polymer(3, 2, 3.0, rng(7))


def kin_open(**kw):
    d = dict(k_lig=1.0, k_cleave=1.0, kappa=10.0, k_food=1.0, food_conc=0.5,
             leak=0.05, scaffold=40.0, volume_per_monomer=0.0)
    d.update(kw)
    return cp.Kinetics(**d)


def start(net, rg, scale=20):
    n = rg.integers(0, scale, len(net.names))
    return n.astype(np.int64), (n * net.length).astype(float)


class Conservation(unittest.TestCase):
    def test_closed_monomers_conserved(self):
        net = small_net()
        ch = cp.channels(net)
        self.assertTrue(((net.length * ~net.food) @ ch.V[:, :2 * len(net.pairs)] >= -10**9).all())
        kin = kin_open(k_food=0.0, leak=0.0, volume_per_monomer=0.01)
        n0, o0 = start(net, rng(1))
        n, o, t, led = cp.ssa(net, ch, kin, ONE, n0, o0, 40.0, rng(2))
        self.assertGreaterEqual(led["events"], 10_000)
        self.assertEqual(int(net.length @ n), int(net.length @ n0))
        self.assertAlmostEqual(o.sum(), o0.sum(), delta=1e-9)
        self.assertAlmostEqual(led["syn"] - led["deg"], float(ch.polyw @ n - ch.polyw @ n0))
        self.assertTrue((n >= 0).all())

    def test_labels_open_system(self):
        net = small_net()
        ch = cp.channels(net)
        n0, o0 = start(net, rng(3))
        for run in (0, 1):
            if run == 0:
                n, o, t, led = cp.ssa(net, ch, kin_open(), ONE, n0, o0, 3.0, rng(4))
                self.assertGreater(led["old_exported"], 0)
            else:
                nn, oo, led = cp.tau_leap(net, ch, kin_open(), ONE, np.tile(n0, (4, 1)),
                                          np.tile(o0, (4, 1)), 3.0, rng(5))
                o, n = oo, nn
                self.assertTrue((nn >= 0).all())
                for m in range(4):
                    self.assertAlmostEqual(oo[m].sum() + led["old_exported"][m], o0.sum(), delta=1e-9)
                continue
            self.assertAlmostEqual(o.sum() + led["old_exported"], o0.sum(), delta=1e-9)
            lost_poly = led["lost"]
            self.assertAlmostEqual(float(ch.polyw @ n - ch.polyw @ n0),
                                   led["syn"] - led["deg"] - lost_poly, delta=1e-9)

    def test_zero_propensity_when_reactant_missing(self):
        net = nw.from_pairs(["a", "b", "ab"], ["a", "b"], [("a", "b", "ab")], 1.0, [(0, "ab")])
        ch = cp.channels(net)
        kin = kin_open()
        a = cp.propensities(net, ch, kin, ONE, np.array([[0, 5, 0], [5, 0, 0], [3, 3, 0], [0, 0, 4]]))
        self.assertEqual(a[0, 0], 0)
        self.assertEqual(a[1, 0], 0)
        self.assertGreater(a[2, 0], 0)
        self.assertEqual(a[0, 1], 0)       # cleavage needs ab
        self.assertGreater(a[3, 1], 0)
        # homodimer: x = y needs two copies
        d = nw.from_pairs(["a", "aa"], ["a"], [("a", "a", "aa")], 1.0, [])
        ad = cp.propensities(d, cp.channels(d), kin, ONE, np.array([[1, 0], [2, 0]]))
        self.assertEqual(ad[0, 0], 0)
        self.assertGreater(ad[1, 0], 0)


class Divide(unittest.TestCase):
    def test_exact(self):
        rg = rng(9)
        n = rg.integers(0, 500, 30)
        old = n * 1.7
        w = rg.random(30)
        a, oa, b, ob, q = cp.divide(n, old, rg, poly_weight=w)
        self.assertTrue((a + b == n).all())
        self.assertTrue((a >= 0).all() and (b >= 0).all())
        np.testing.assert_allclose(oa + ob, old, atol=1e-9)
        self.assertAlmostEqual(q, float(a @ w) / float(n @ w))
        self.assertEqual(cp.divide(np.zeros(3, np.int64), np.zeros(3), rg)[4], 0.5)


class Agreement(unittest.TestCase):
    def test_ssa_vs_tau_leap(self):
        net = small_net()
        ch = cp.channels(net)
        kin = kin_open()
        n0, o0 = start(net, rng(11), 15)
        R, T = 120, 1.0
        s = np.array([ch.polyw @ cp.ssa(net, ch, kin, ONE, n0, o0, T, rng(100 + i))[0]
                      for i in range(R)])
        nl, _, _ = cp.tau_leap(net, ch, kin, ONE, np.tile(n0, (R, 1)), np.tile(o0, (R, 1)),
                               T, rng(12), eps=0.01)
        t = nl @ ch.polyw
        se = np.hypot(s.std(ddof=1), t.std(ddof=1)) / np.sqrt(R)
        self.assertLess(abs(s.mean() - t.mean()), 4 * se, (s.mean(), t.mean(), se))


def product_run(n0, a0, b0, t, runs, seed, method, eps=0.001):
    """A+B->P, k = 1 per uM per s, Omega = n0 per uM; returns P in uM."""
    net = nw.from_pairs(["A", "B", "P"], [], [("A", "B", "P")], 1.0, [])
    ch = cp.channels(net)
    kin = cp.Kinetics(1.0, 0.0, 0.0, 0.0, 0.0, 0.0, float(n0), 0.0)
    mult = {"m_lig": 1.0, "m_cleave": 0.0}
    start_n = np.array([round(a0 * n0), round(b0 * n0), 0], np.int64)
    rg = rng(seed)
    if method == "ssa":
        out = [cp.ssa(net, ch, kin, mult, start_n, start_n.astype(float), t, rg)[0][2]
               for _ in range(runs)]
    else:
        n, _, _ = cp.tau_leap(net, ch, kin, mult, np.tile(start_n, (runs, 1)),
                              np.tile(start_n.astype(float), (runs, 1)), t, rg, eps=eps)
        out = n[:, 2]
    return np.asarray(out, float) / n0


class Control4(unittest.TestCase):
    ref = 1 / 6
    csv_ref = 0.167155780163

    def test_csv_row(self):
        with open(CSV) as fh:
            rows = [r for r in csv.DictReader(fh)
                    if (r["cells_per_axis"], r["dimension"], r["case"]) == ("32", "2", "uniform")]
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(float(rows[0]["product_uM"]), self.csv_ref, places=11)

    def check(self, p, n0, extra=0.0):
        se = p.std(ddof=1) / np.sqrt(len(p))
        tol = 4 * se + 2 / n0 + extra
        self.assertLess(abs(p.mean() - self.ref), tol, (p.mean(), tol))
        self.assertLess(abs(p.mean() - self.csv_ref), 4.89e-4 + tol, (p.mean(), tol))
        return p.std(ddof=1)

    def test_ssa_and_scaling(self):
        s3 = self.check(product_run(10**3, 1, 1, 0.2, 200, 21, "ssa"), 10**3)
        s4 = self.check(product_run(10**4, 1, 1, 0.2, 200, 22, "ssa"), 10**4)
        self.assertLess(abs(s3 / s4 - np.sqrt(10)), 0.25 * np.sqrt(10), s3 / s4)

    def test_tau_leap(self):
        eps = 0.001
        self.check(product_run(10**6, 1, 1, 0.2, 50, 23, "tau", eps), 10**6, 0.2 * eps)

    def test_two_box_sign(self):
        n0, R = 10**3, 100
        t = product_run(n0, 1.9, 1.9, 0.2, R, 31, "ssa") + product_run(n0, 0.1, 0.1, 0.2, R, 32, "ssa")
        o = product_run(n0, 1.9, 0.1, 0.2, R, 33, "ssa") + product_run(n0, 0.1, 1.9, 0.2, R, 34, "ssa")
        t, o = t / 2, o / 2        # concentration averaged over equal boxes
        for v in (t, o):
            v.sort()
        mt, mo = t.mean(), o.mean()
        set_t, set_o = t.std(ddof=1) / np.sqrt(R), o.std(ddof=1) / np.sqrt(R)
        print(f"control 4 two-box: together {mt:.4f}, opposed {mo:.4f}, ref {self.ref:.4f}")
        self.assertGreater(mt - 4 * set_t, self.ref)
        self.assertLess(mo + 4 * set_o, self.ref)


if __name__ == "__main__":
    unittest.main()
