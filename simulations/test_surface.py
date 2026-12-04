"""Numerical controls for the shared finite wall-site pool."""
import copy
import csv
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from .surface import ideal_replacement, ideal_replacement_retention, simulate


def case(**changes):
    s = dict(volume_um3=1000.0, flow_um3_s=10.0, capacity_uM=1.0,
             kon_A_uM_inv_s=0.8, kon_B_uM_inv_s=0.8, koff_A_s=0.2, koff_B_s=0.2,
             initial_uM={"old_A": 1.0, "old_B": 0.0, "fresh_A": 0.0},
             initial_wall_uM={"old_A": 0.0, "old_B": 0.0, "fresh_A": 0.0},
             inlet=[dict(until_s=2.0, old_A=0.0, old_B=0.0, fresh_A=1.0),
                    dict(until_s=10.0, old_A=0.0, old_B=0.0, fresh_A=0.0)],
             observations_s=[0.0, 2.0, 5.0, 10.0], max_dt_s=0.05)
    s.update(changes)
    return s


def by_label(result, t):
    return {r["label"]: r for r in result["ledger"] if r["time_s"] == t}


class SurfaceModel(unittest.TestCase):
    def test_order_challenge_matches_recorded_fractions(self):
        root = Path(__file__).resolve().parents[1]
        script = root / "simulations/surface-exchange/order_challenge.py"
        expected_path = root / "analysis/results/order-challenge-0.4/comparison.csv"
        env = os.environ.copy()
        env["OPENBLAS_NUM_THREADS"] = "1"
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "challenge"
            subprocess.run([sys.executable, str(script), str(output)], cwd=root, env=env,
                           check=True, capture_output=True, text=True)
            with (output / "comparison.csv").open() as stream:
                observed = list(csv.DictReader(stream))
        with expected_path.open() as stream:
            expected = list(csv.DictReader(stream))
        self.assertEqual(len(observed), len(expected))
        for actual, recorded in zip(observed, expected):
            for key, value in recorded.items():
                self.assertEqual(actual[key], value, (actual["history"], key))

    def test_per_label_mass_balance_and_shared_capacity(self):
        r = simulate(case())
        for row in r["ledger"]:
            self.assertAlmostEqual(row["balance_amol"], 0.0, delta=2e-10)
        fresh = by_label(r, 10.0)["fresh_A"]
        self.assertAlmostEqual(fresh["delivered_dose_amol"], 0.02)
        self.assertAlmostEqual(fresh["wall_fraction_of_dose"], fresh["wall_amol"] / 0.02)
        for t in r["times_s"]:
            rows = by_label(r, t)
            occupancy = sum(x["wall_amol"] for x in rows.values())
            self.assertGreaterEqual(occupancy, 0)
            self.assertLessEqual(occupancy, 1.0 * 1000 * .001 + 1e-10)

    def test_zero_capacity_prevents_binding(self):
        r = simulate(case(capacity_uM=0.0))
        self.assertTrue(all(row["wall_amol"] == 0 for row in r["ledger"]))

    def test_species_specific_rates_follow_old_b_and_fresh_a_labels(self):
        s = case(flow_um3_s=0.0, kon_A_uM_inv_s=0.0, kon_B_uM_inv_s=1.0,
                 koff_A_s=0.0, koff_B_s=0.0,
                 initial_uM={"old_A": 0.0, "old_B": 1.0, "fresh_A": 1.0},
                 inlet=[dict(until_s=1.0, old_A=0.0, old_B=0.0, fresh_A=0.0)],
                 observations_s=[0.0, 1.0])
        rows = by_label(simulate(s), 1.0)
        self.assertGreater(rows["old_B"]["wall_amol"], 0.0)
        self.assertEqual(rows["fresh_A"]["wall_amol"], 0.0)

    def test_closed_box_reaches_shared_site_equilibrium(self):
        s = case(flow_um3_s=0.0, initial_uM={"old_A": 1.0, "old_B": 0.0, "fresh_A": 0.0},
                 inlet=[dict(until_s=100.0, old_A=0.0, old_B=0.0, fresh_A=0.0)],
                 observations_s=[0.0, 100.0], max_dt_s=.01)
        row = by_label(simulate(s), 100.0)["old_A"]
        bulk, wall = row["bulk_amol"], row["wall_amol"]
        free = 1.0 - wall / (1000 * .001)
        c_bulk = bulk / (1000 * .001)
        c_wall = wall / (1000 * .001)
        self.assertAlmostEqual(s["kon_A_uM_inv_s"]*c_bulk*free, s["koff_A_s"]*c_wall, delta=1e-8)
        self.assertAlmostEqual(bulk + wall, 1.0, delta=1e-9)

    def test_desorption_wash_releases_loaded_wall(self):
        s = case(flow_um3_s=0.0, kon_A_uM_inv_s=0.0, kon_B_uM_inv_s=0.0,
                 initial_uM={"old_A": 0.0, "old_B": 0.0, "fresh_A": 0.0},
                 initial_wall_uM={"old_A": 0.0, "old_B": 0.0, "fresh_A": .4},
                 inlet=[dict(until_s=6.0, old_A=0.0, old_B=0.0, fresh_A=0.0)],
                 observations_s=[0.0, 1.0, 6.0])
        r = simulate(s)
        a, b = by_label(r, 1.0)["fresh_A"], by_label(r, 6.0)["fresh_A"]
        self.assertGreater(a["wall_amol"], b["wall_amol"])
        self.assertAlmostEqual(b["wall_amol"], a["wall_amol"]*math.exp(-s["koff_A_s"]*5), delta=2e-8)
        self.assertAlmostEqual(ideal_replacement_retention(5, s["koff_A_s"]), math.exp(-1))
        self.assertAlmostEqual(b["wall_fraction_of_initial"], math.exp(-1.2), delta=2e-8)

    def test_ideal_replacement_normalized_signal_is_exponential_in_hours(self):
        beta_per_hour = 0.2  # synthetic value for the analytic control, not a fit
        hours = np.array([0.5, 1.0, 2.0, 3.0])
        signal = np.array([ideal_replacement_retention(t*3600, beta_per_hour/3600) for t in hours])
        np.testing.assert_allclose(np.log(signal), -beta_per_hour*hours, rtol=0, atol=1e-14)

    def test_old_a_b_exchange_symmetry(self):
        s = case(flow_um3_s=5.,
                 initial_uM={"old_A": 0., "old_B": 0., "fresh_A": 0.},
                 inlet=[dict(until_s=1., old_A=1., old_B=0., fresh_A=0.),
                        dict(until_s=2., old_A=0., old_B=1., fresh_A=0.),
                        dict(until_s=3., old_A=0., old_B=0., fresh_A=1.),
                        dict(until_s=5., old_A=0., old_B=0., fresh_A=0.)],
                 observations_s=[0., 1., 2., 3., 5.])
        swapped = copy.deepcopy(s)
        swapped["inlet"][0]["old_A"], swapped["inlet"][0]["old_B"] = 0., 1.
        swapped["inlet"][1]["old_A"], swapped["inlet"][1]["old_B"] = 1., 0.
        a, b = simulate(s), simulate(swapped)
        for t in s["observations_s"]:
            x, y = by_label(a, t), by_label(b, t)
            for name in ("old_A", "old_B"):
                counterpart = "old_B" if name == "old_A" else "old_A"
                self.assertAlmostEqual(x[name]["wall_amol"], y[counterpart]["wall_amol"], delta=1e-10)
            self.assertAlmostEqual(x["fresh_A"]["wall_amol"], y["fresh_A"]["wall_amol"], delta=1e-10)

    def test_matched_state_restart_preserves_future_by_label(self):
        s = case(kon_A_uM_inv_s=.6, kon_B_uM_inv_s=.3,
                 koff_A_s=.1, koff_B_s=.2,
                 inlet=[dict(until_s=1., old_A=1., old_B=0., fresh_A=0.),
                        dict(until_s=3., old_A=0., old_B=1., fresh_A=1.)],
                 observations_s=[0., 1., 3.])
        full = simulate(s)
        at_switch = by_label(full, 1.)
        scale = s["volume_um3"] * .001
        restart = case(kon_A_uM_inv_s=.6, kon_B_uM_inv_s=.3,
                       koff_A_s=.1, koff_B_s=.2,
                       initial_uM={k: at_switch[k]["bulk_amol"]/scale for k in at_switch},
                       initial_wall_uM={k: at_switch[k]["wall_amol"]/scale for k in at_switch},
                       inlet=[dict(until_s=2., old_A=0., old_B=1., fresh_A=1.)],
                       observations_s=[0., 2.])
        suffix = by_label(simulate(restart), 2.)
        final = by_label(full, 3.)
        for label in at_switch:
            self.assertAlmostEqual(final[label]["bulk_amol"], suffix[label]["bulk_amol"], delta=1e-10)
            self.assertAlmostEqual(final[label]["wall_amol"], suffix[label]["wall_amol"], delta=1e-10)
            self.assertAlmostEqual(final[label]["effluent_amol"]-at_switch[label]["effluent_amol"],
                                   suffix[label]["effluent_amol"], delta=1e-10)

    def test_step_halving_converges_on_retention(self):
        s = case(max_dt_s=.1, flow_um3_s=1.0, kon_A_uM_inv_s=.01,
                 kon_B_uM_inv_s=.01, koff_A_s=.01, koff_B_s=.01,
                 initial_uM={"old_A": 0., "old_B": 0., "fresh_A": 0.},
                 inlet=[dict(until_s=2., old_A=0., old_B=0., fresh_A=1.),
                        dict(until_s=10., old_A=0., old_B=0., fresh_A=0.)])
        coarse = simulate(s)
        s["max_dt_s"] = .05
        fine = simulate(s)
        a = by_label(coarse, 10.)["fresh_A"]["wall_amol"]
        b = by_label(fine, 10.)["fresh_A"]["wall_amol"]
        self.assertNotEqual(coarse["manifest"]["intervals"][0]["steps"], fine["manifest"]["intervals"][0]["steps"])
        self.assertAlmostEqual(by_label(fine, 10.)["fresh_A"]["delivered_dose_amol"], .002)
        self.assertGreater(a, 0.)
        self.assertGreater(b, 0.)
        self.assertLess(abs(a-b), 1e-8)

    def test_ideal_replacement_returns_normalized_wall_and_effluent(self):
        rows = ideal_replacement([0., 1800., 3600., 7200., 10800.], .2/3600, 2.)
        self.assertEqual(rows[0]["old_A_wall_amol"], 2.)
        for row, hour in zip(rows, [0., .5, 1., 2., 3.]):
            self.assertAlmostEqual(row["normalized_wall_ratio"], math.exp(-.2*hour))
            self.assertAlmostEqual(row["old_A_wall_amol"] + row["old_A_effluent_amol"], 2.)


if __name__ == "__main__":
    unittest.main()
