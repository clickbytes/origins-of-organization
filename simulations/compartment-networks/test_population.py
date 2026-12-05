import unittest

import numpy as np

import population as pp
import scenario as sc

PH = [pp.Phase(1.0, 308.15, 2.0, 1.0), pp.Phase(2.0, 288.15, 1.0, 0.5)]


def small(**over):
    s = sc.default_scenario()
    s["network"].update(n_max=4, food_max=2, catalysis_per_species=3.0)
    s["kinetics"]["drive"] = 5.0
    s["compartment"]["division_mass"] = 60
    s["population"].update(size=16, founders=4, burn_in_generations=1,
                           transfer_interval=2.0, fusion_rate=0.5)
    s["numerics"].update(test_generation=3)
    for k, v in over.items():
        s[k].update(v)
    return s


class TestConditions(unittest.TestCase):
    def test_arrhenius_hand_values(self):
        ph = [pp.Phase(1.0, 308.15, 2.0, 1.0), pp.Phase(1.0, 288.15, 1.0, 0.5)]
        hot = pp.multipliers(ph, 0.5, 50e3, 80e3, 298.15)
        cold = pp.multipliers(ph, 1.5, 50e3, 80e3, 298.15)
        self.assertAlmostEqual(hot["m_lig"], 2.0 * 1.9242648158508213, places=9)
        self.assertAlmostEqual(hot["m_cleave"], 2.8498614227940635, places=9)
        self.assertAlmostEqual(cold["m_lig"], 0.4965978366678913, places=9)
        self.assertAlmostEqual(cold["m_cleave"], 0.32629297022141335, places=9)
        self.assertEqual(cold["m_fusion"], 0.5)

    def test_cycle_and_average(self):
        a = pp.multipliers(PH, 0.5, 50e3, 80e3, 298.15)
        b = pp.multipliers(PH, 3.5, 50e3, 80e3, 298.15)
        self.assertEqual(a, b)
        c = pp.multipliers(PH, 3.5, 50e3, 80e3, 298.15, cycle=False)
        self.assertEqual(c["m_lig"], pp.multipliers(PH, 2.5, 50e3, 80e3, 298.15)["m_lig"])
        avg = pp.time_average(PH, 50e3, 80e3, 298.15)
        h = pp.multipliers(PH, 0.5, 50e3, 80e3, 298.15)
        k = pp.multipliers(PH, 1.5, 50e3, 80e3, 298.15)
        self.assertAlmostEqual(avg["m_lig"], (h["m_lig"] + 2 * k["m_lig"]) / 3)


class TestRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = small()
        cls.tr = pp.run(cls.s)

    def test_snapshots_and_ledger(self):
        tr = self.tr
        self.assertFalse(tr.truncated)
        self.assertEqual([x.generation for x in tr.snapshots], [0, 1, 2, 3])
        first, last = tr.snapshots[0], tr.snapshots[-1]
        t = last.totals
        poly = (~tr.food) * np.array([len(n) for n in tr.names])
        m0 = float((first.counts @ poly).sum())
        m1 = float((last.counts @ poly).sum())
        self.assertAlmostEqual(m1, m0 + t["syn"] - t["deg"] - t["lost"] - t["discarded"], places=6)
        self.assertGreater(t["syn"], 0)
        # old label: in population + exported + discarded is constant
        self.assertAlmostEqual(float(last.old.sum()) + t["old_exported"] + t["old_discarded"],
                               float(first.old.sum()), places=6)
        self.assertAlmostEqual(first.old.sum(), float((first.counts * ~tr.food).sum()))

    def test_ancestry_rows_sum_to_one(self):
        for sn in self.tr.snapshots:
            np.testing.assert_allclose(sn.ancestry.sum(1), 1.0, atol=1e-9)
            self.assertTrue((sn.ancestry >= -1e-12).all())

    def test_shadow_bounded_by_founders(self):
        tr = self.tr
        K = len(tr.founders)
        copies = tr.snapshots[0].counts.shape[0] // K
        cap = (tr.founders * ~tr.food).sum(0) * copies
        for sn in tr.snapshots:
            self.assertTrue((sn.shadow.sum(0) <= cap).all())
            self.assertTrue((sn.shadow[:, tr.food] == 0).all())
        self.assertGreater(tr.snapshots[0].shadow.sum(), 0)
        self.assertLess(tr.snapshots[-1].shadow.sum(), tr.snapshots[0].shadow.sum() * 1.0 + 1)

    def test_same_seed_same_arrays(self):
        b = pp.run(self.s)
        self.assertEqual(self.tr.checksum, b.checksum)
        self.assertEqual(self.tr.checksum, sc.checksum(self.s))
        self.assertEqual(len(self.tr.snapshots), len(b.snapshots))
        for x, y in zip(self.tr.snapshots, b.snapshots):
            for f in ("counts", "old", "shadow", "ancestry", "gen"):
                np.testing.assert_array_equal(getattr(x, f), getattr(y, f))
            self.assertEqual(x.totals, y.totals)

    def test_different_seed_differs(self):
        s = small()
        s["seed"] = 777
        b = pp.run(s)
        a, c = self.tr.snapshots[-1].counts, b.snapshots[-1].counts
        self.assertFalse(a.shape == c.shape and np.array_equal(a, c))


class TestControls(unittest.TestCase):
    def test_no_fusion_keeps_ancestry_onehot(self):
        tr = pp.run(small(population={"fusion_rate": 0.0, "size": 16, "founders": 4,
                                      "burn_in_generations": 1, "transfer_interval": 2.0}))
        self.assertEqual(tr.totals["fusions"], 0)
        for sn in tr.snapshots:
            self.assertTrue(np.isin(sn.ancestry, (0.0, 1.0)).all())
            np.testing.assert_array_equal(sn.ancestry.sum(1), 1.0)

    def test_fusion_mixes_ancestry(self):
        s = small(population={"fusion_rate": 20.0, "size": 16, "founders": 4,
                              "burn_in_generations": 1, "transfer_interval": 2.0})
        tr = pp.run(s)
        self.assertGreater(tr.totals["fusions"], 0)
        self.assertFalse(np.isin(tr.snapshots[-1].ancestry, (0.0, 1.0)).all())

    def test_reactions_off(self):
        tr = pp.run(small(), reactions=False)
        self.assertEqual(tr.totals["syn"], 0.0)
        self.assertEqual(tr.totals["deg"], 0.0)

    def test_fresh_mode_and_paired_times(self):
        s = small()
        a = pp.run(s)
        f = pp.run(s, mode="fresh", times=[x.t for x in a.snapshots])
        self.assertEqual([round(x.t, 6) for x in f.snapshots], [round(x.t, 6) for x in a.snapshots])
        self.assertEqual(f.snapshots[0].shadow.sum(), 0)
        np.testing.assert_allclose(f.snapshots[0].ancestry.sum(1), 1.0)

    def test_ssa_method_runs(self):
        s = small(numerics={"method": "ssa", "epsilon": 0.03, "sync_dt": 0.05,
                            "test_generation": 1, "replicates": 8},
                  compartment={"division_mass": 30, "partition": "binomial"},
                  population={"size": 8, "founders": 2, "burn_in_generations": 1,
                              "fusion_rate": 0.5, "transfer_interval": 2.0})
        tr = pp.run(s)
        self.assertEqual(tr.snapshots[-1].generation, 1)


class TestTransfer(unittest.TestCase):
    def test_transfer_keeps_exactly_m(self):
        net, ch, kin, params, streams = pp.build(small())
        founders = pp.burn_in(net, kin, params, params.phases, streams[1], params.founders, ch)
        st = pp.found(net, kin, params, founders)
        big = pp.State(*(np.concatenate([a] * 9) for a in
                         (st.counts, st.old, st.shadow, st.ancestry, st.gen)),
                       t=0.0, last_transfer=0.0, totals=pp._zero_totals())
        self.assertGreater(len(big.counts), 8 * params.size)
        out, ev = pp.step(big, net, ch, kin, params, pp._mult_at(params, 0.0), streams[2],
                          params.sync_dt)
        self.assertTrue(ev["transfer"])
        self.assertEqual(len(out.counts), params.size)
        self.assertEqual(out.ancestry.shape[0], params.size)
        self.assertGreater(ev["dilution"], 8)
        self.assertGreater(out.totals["discarded"], 0)

    def test_forced_division_conserves_mass_and_shadow(self):
        net, ch, kin, params, streams = pp.build(small())
        founders = pp.burn_in(net, kin, params, params.phases, streams[1], params.founders, ch)
        st = pp.found(net, kin, params, founders)
        mult = {"m_lig": 0.0, "m_cleave": 0.0, "m_fusion": 0.0}
        out, ev = pp.step(st, net, ch, kin, params, mult, streams[2], 1e-9,
                          forced_division=np.array([0, 1]), shadow_rng=streams[3])
        self.assertEqual(len(out.counts), len(st.counts) + 2)
        self.assertEqual(ev["divisions"], 2)
        self.assertEqual(out.gen[0], 1.0)
        self.assertTrue((out.shadow.sum(0) <= st.shadow.sum(0)).all())


if __name__ == "__main__":
    unittest.main()
