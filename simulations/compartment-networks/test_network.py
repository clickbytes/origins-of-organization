import time
import unittest

import numpy as np
from numpy.random import PCG64, Generator

import network as nw


class Invariants(unittest.TestCase):
    def test_mass_balance_and_counts(self):
        for n in range(3, 8):
            net = nw.binary_polymer(n, 2, 1.5, Generator(PCG64(n)))
            self.assertEqual(len(net.names), 2 ** (n + 1) - 2)
            self.assertEqual(len(net.pairs), (n - 2) * 2 ** (n + 1) + 4)
            S = nw.stoichiometry(net)
            self.assertEqual(S.shape, (len(net.names), 2 * len(net.pairs)))
            self.assertFalse((net.length @ S).any())
            self.assertEqual(int(net.food.sum()), 6)
            self.assertEqual(nw.catalyst_matrix(net).sum(), len(net.cat))


class RafHandCases(unittest.TestCase):
    def test_found_and_lost(self):
        net = nw.from_pairs(["a", "b", "ab", "aab"], ["a", "b"],
                            [("a", "b", "ab"), ("a", "ab", "aab")], 1.0,
                            [(0, "a"), (1, "ab")])
        raf = nw.max_raf(net)
        self.assertEqual(raf.tolist(), [True] * 4)
        lost = nw.from_pairs(net.names, ["a", "b"], [("a", "b", "ab"), ("a", "ab", "aab")],
                             1.0, [(1, "ab")])
        self.assertFalse(nw.max_raf(lost).any())

    def test_unreachable_catalyst(self):
        net = nw.from_pairs(["a", "b", "ab", "z"], ["a", "b"],
                            [("a", "b", "ab")], 1.0, [(0, "z")])
        self.assertFalse(nw.max_raf(net).any())
        self.assertFalse(nw.closure(net, np.zeros(2, bool))[2])

    def test_cleavage_direction(self):
        # catalysed cleavage of food-reachable species: ab food, cleaves to a,b
        net = nw.from_pairs(["a", "b", "ab"], ["ab"], [("a", "b", "ab")], 1.0, [(0, "ab")])
        self.assertEqual(nw.max_raf(net).tolist(), [True, True])
        # ligation-only reachability: cleavage inactive, a and b unreachable
        self.assertFalse(nw.closure(net, [True, False])[0])


class Control1(unittest.TestCase):
    def test_raf_threshold(self):
        grid = [0.75, 1, 1.25, 1.5, 2]
        for n in (6, 7, 8):
            t0 = time.time()
            ps = [nw.raf_probability(n, 2, f, 200, 1000 + n)[0] for f in grid]
            half = nw.f_half(n, 2, grid, 200, 2000 + n)
            print(f"\ncontrol1 n={n} P(RAF)={ps} f_half={half:.3f} "
                  f"time={time.time() - t0:.1f}s")
            self.assertTrue(1 <= half <= 2, f"f_half({n})={half}")
            self.assertGreaterEqual(ps[-1], 0.95)
            self.assertLessEqual(ps[0], 0.40)
            if n == 8:
                self.assertGreaterEqual(half, self.h6 - 0.1)
            if n == 6:
                type(self).h6 = half


if __name__ == "__main__":
    unittest.main()
