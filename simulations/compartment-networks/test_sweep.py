import csv
import os
import tempfile
import unittest

import numpy as np

import sweep


def ishigami(x):
    x = x * 2 * np.pi - np.pi
    return np.sin(x[..., 0]) + 7 * np.sin(x[..., 1]) ** 2 + 0.1 * x[..., 2] ** 4 * np.sin(x[..., 0])


class TestDesigns(unittest.TestCase):
    def test_lhs_stratified(self):
        n, d = 50, 6
        u = sweep.latin_hypercube(n, d, np.random.default_rng(0))
        for j in range(d):
            self.assertEqual(sorted((u[:, j] * n).astype(int)), list(range(n)))

    def test_saltelli_shapes(self):
        A, B, AB = sweep.saltelli(10, 3, np.random.default_rng(0))
        self.assertEqual(AB.shape, (3, 10, 3))
        np.testing.assert_array_equal(AB[1][:, 1], B[:, 1])
        np.testing.assert_array_equal(AB[1][:, 0], A[:, 0])

    def test_scale(self):
        pts = sweep.scale(np.array([[0.0, 0.5, 0.999999, 0.0]]),
                          {"a": (1.0, 100.0, "log"), "b": (0.0, 10.0, "linear"),
                           "c": (4, 7, "int"), "d": (1, 10, "log")})
        p = pts[0]
        self.assertAlmostEqual(p["a"], 1.0)
        self.assertAlmostEqual(p["b"], 5.0)
        self.assertEqual(p["c"], 7)
        self.assertEqual(set(sweep.BOUNDS), set(sweep.extract_params(sweep.sc.default_scenario())))

    def test_ishigami_sobol(self):
        n, d = 4096, 3
        A, B, AB = sweep.saltelli(n, d, np.random.default_rng(7))
        r = sweep.sobol_indices(ishigami(A), ishigami(B), ishigami(AB), boot=100,
                                rng=np.random.default_rng(1))
        s1 = [0.3139, 0.4424, 0.0]
        st = [0.5576, 0.4424, 0.2437]
        np.testing.assert_allclose(r["S1"], s1, atol=0.05)
        np.testing.assert_allclose(r["ST"], st, atol=0.05)
        self.assertEqual(r["S1_ci"].shape, (3, 2))
        self.assertTrue((r["ST_ci"][:, 0] <= r["ST_ci"][:, 1]).all())


class TestScenarioMapping(unittest.TestCase):
    def test_apply_extract_roundtrip_and_twin(self):
        base = sweep.small_base()
        pt = {"drive": 3.0, "T_swing": 10.0, "period": 2.0, "a_D": 0.5, "m_div": 80.2}
        s = sweep.apply_params(base, pt)
        e = sweep.extract_params(s)
        self.assertEqual(e["drive"], 3.0)
        self.assertAlmostEqual(e["a_D"], 0.5)
        self.assertAlmostEqual(e["T_swing"], 10.0)
        self.assertEqual(e["m_div"], 80)
        t = sweep.twin_scenario(s)
        self.assertEqual(len(t["history"]["phases"]), 1)
        b = sweep.pp.build(t)[3]
        a = sweep.pp.time_average(sweep.pp.build(s)[3].phases, b.Ea_lig, b.Ea_cleave, b.T_ref)
        c = sweep.pp.multipliers(b.phases, 0.0, b.Ea_lig, b.Ea_cleave, b.T_ref)
        for k in ("m_lig", "m_cleave", "m_fusion"):
            self.assertAlmostEqual(a[k], c[k], places=9)


class TestSmoke(unittest.TestCase):
    def test_four_point_screen_reproducible(self):
        rows = []
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            for d in (d1, d2):
                sweep.main(["screen", "--design", "lhs", "--n", "4", "--small", "--out", d])
                with open(os.path.join(d, "results.csv")) as f:
                    rows.append(list(csv.DictReader(f)))
            self.assertEqual(len(rows[0]), 4)
            self.assertEqual(len(os.listdir(os.path.join(d1, "scenarios"))), 4)
            for a, b in zip(*rows):
                for k in sweep.COLUMNS:
                    if k not in ("wall_s", "command"):
                        self.assertEqual(a[k], b[k], k)
                self.assertEqual(len(a["scenario_sha256"]), 64)
                self.assertEqual(a["code_sha256"], sweep.code_sha256())
            self.assertEqual(list(rows[0][0]), list(sweep.COLUMNS))


if __name__ == "__main__":
    unittest.main()
