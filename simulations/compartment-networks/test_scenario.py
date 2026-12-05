import copy
import unittest

import scenario as sc


def mutated(path, value):
    s = sc.default_scenario()
    d = s
    for p in path[:-1]:
        d = d[p]
    d[path[-1]] = value
    return s


class Scenario(unittest.TestCase):
    def test_default_validates(self):
        sc.validate(sc.default_scenario())

    def test_rejections_name_path(self):
        cases = [
            (("network", "n_max"), 8, "network.n_max"),
            (("network", "food_max"), 6, "network.food_max"),
            (("population", "founders"), 7, "population.founders"),
            (("kinetics", "T_ref_K"), 200.0, "kinetics.T_ref_K"),
            (("numerics", "epsilon"), 0.2, "numerics.epsilon"),
            (("numerics", "epsilon"), 0, "numerics.epsilon"),
            (("kinetics", "drive"), -1, "kinetics.drive"),
            (("network", "n_max"), "6", "network.n_max"),
            (("numerics", "replicates"), True, "numerics.replicates"),
            (("compartment", "partition"), "even", "compartment.partition"),
            (("seed",), 1.5, "seed"),
            (("history", "phases"), [], "history.phases"),
            (("kinetics", "leak"), float("nan"), "kinetics.leak"),
        ]
        for path, value, name in cases:
            with self.assertRaises(ValueError, msg=str(path)) as cm:
                sc.validate(mutated(path, value))
            self.assertIn(name, str(cm.exception))

    def test_phase_and_keys(self):
        s = sc.default_scenario()
        s["history"]["phases"][0]["T_K"] = 500.0
        with self.assertRaisesRegex(ValueError, r"history\.phases\[0\]\.T_K"):
            sc.validate(s)
        s = sc.default_scenario()
        s["history"]["phases"][0]["duration"] = 0.07
        with self.assertRaisesRegex(ValueError, r"history\.phases\[0\]\.duration"):
            sc.validate(s)
        s = sc.default_scenario()
        s["network"]["extra"] = 1
        with self.assertRaisesRegex(ValueError, "network"):
            sc.validate(s)
        s = sc.default_scenario()
        del s["seed"]
        with self.assertRaisesRegex(ValueError, "scenario"):
            sc.validate(s)

    def test_checksum_order_stable(self):
        s = sc.default_scenario()
        r = dict(reversed(list(s.items())))
        r["network"] = dict(reversed(list(s["network"].items())))
        self.assertEqual(sc.checksum(s), sc.checksum(r))
        self.assertEqual(len(sc.checksum(s)), 64)
        t = copy.deepcopy(s)
        t["seed"] = 1
        self.assertNotEqual(sc.checksum(s), sc.checksum(t))


if __name__ == "__main__":
    unittest.main()
