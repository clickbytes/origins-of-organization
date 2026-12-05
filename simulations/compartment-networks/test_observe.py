import unittest

import numpy as np

import observe as ob


class TestSimilarity(unittest.TestCase):
    def test_known_cases(self):
        a = np.array([0.2, 0.0, 0.5, 0.3])
        self.assertAlmostEqual(float(ob.similarity(a, a)), 1.0)
        self.assertAlmostEqual(float(ob.similarity(np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))), 0.0)
        for lam in (0.25, 0.5, 2.0):
            self.assertAlmostEqual(float(ob.similarity(lam * a, a)), 2 * min(lam, 1 / lam) / (1 + min(lam, 1 / lam)))
        self.assertAlmostEqual(float(ob.similarity(0.5 * a, a)), 2 * 0.5 / 1.5)

    def test_batch_axis(self):
        c = np.array([[1.0, 0], [0, 1.0], [1.0, 0]])
        np.testing.assert_allclose(ob.similarity(c, np.array([1.0, 0])), [1, 0, 1])


class TestSignFlip(unittest.TestCase):
    def test_eight_positives(self):
        self.assertAlmostEqual(ob.sign_flip_p(np.arange(1, 9.0)), 1 / 256)

    def test_symmetric_and_null(self):
        self.assertEqual(ob.sign_flip_p(np.array([1.0, -1.0])), 0.75)
        self.assertAlmostEqual(ob.sign_flip_p(-np.ones(8)), 1.0)


class TestVerdict(unittest.TestCase):
    def test_two_verdicts_never_merged(self):
        pos = [{"d_pass": 0.2, "d_fresh": 0.0, "d_spec": 0.1}] * 8
        v = ob.verdict([dict(r, d_fresh=d) for r, d in zip(pos, [-0.01, 0.01] * 4)])
        self.assertTrue(v["persists_passive"])
        self.assertFalse(v["persists_both"])
        self.assertNotIn("persists", v)
        both = ob.verdict([{"d_pass": 0.2, "d_fresh": 0.2, "d_spec": 0.1}] * 8)
        self.assertTrue(both["persists_both"] and both["persists_passive"])
        small = ob.verdict([{"d_pass": 0.01, "d_fresh": 0.01, "d_spec": 0.0}] * 8)
        self.assertFalse(small["persists_passive"])  # significant but below min_effect


class TestLogistic(unittest.TestCase):
    def test_recovery(self):
        rng = np.random.default_rng(3)
        x = np.repeat(np.linspace(-2, 2, 9), 2000)
        slope, x50 = 3.0, 0.4
        y = (rng.random(len(x)) < 1 / (1 + np.exp(-slope * (x - x50)))).astype(float)
        a, b, w = ob.logistic(x, y)
        self.assertAlmostEqual(a, x50, delta=0.05)
        self.assertAlmostEqual(b, slope, delta=0.2)
        self.assertAlmostEqual(w, ob.LN81 / b)


class TestThreshold(unittest.TestCase):
    x = np.linspace(-2, 2, 13)

    def test_step_detected(self):
        rng = np.random.default_rng(1)
        y = (self.x > 0.1) * 1.0
        for noise in (0.0, 0.02):
            r = ob.threshold(self.x, y + noise * rng.standard_normal(13))
            self.assertTrue(r["rule_met"], r)
            self.assertAlmostEqual(r["breakpoint"], self.x[self.x > 0.1][0] - 1 / 6, delta=0.2)

    def test_smooth_logistic_not_threshold(self):
        y = 1 / (1 + np.exp(-self.x / (3 / ob.LN81)))
        r = ob.threshold(self.x, y)
        self.assertFalse(r["rule_met"])
        self.assertEqual(r["best_smooth"], "logistic")

    def test_short_span_cannot_meet_rule(self):
        x = np.linspace(0, 1.5, 13)
        self.assertFalse(ob.threshold(x, (x > 0.7) * 1.0)["rule_met"])

    def test_flat_has_no_threshold(self):
        self.assertFalse(ob.threshold(self.x, np.full(13, 0.3))["rule_met"])


if __name__ == "__main__":
    unittest.main()
