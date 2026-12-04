"""Independent checks used by the pulse-wash replay driver."""
import unittest

import numpy as np

from simulations import verify


class PulseVerification(unittest.TestCase):
    def test_balance_and_double_counted_outflow(self):
        balanced = {
            "initial_amol": "1", "in_amol": "0", "substrate_amol": ".5",
            "product_amol": ".2", "uptake_amol": ".2", "out_amol": ".1",
            "out_substrate_amol": ".1", "out_product_amol": "0",
        }
        metrics = verify.ledger_metrics([balanced], reference_dose_amol=1.0)
        self.assertEqual(metrics["max_balance_relative"], 0)
        self.assertEqual(metrics["max_outflow_partition_error_amol"], 0)

        doubled = dict(balanced, out_amol=".2")
        metrics = verify.ledger_metrics([doubled], reference_dose_amol=1.0)
        self.assertAlmostEqual(metrics["max_balance_relative"], .1)
        self.assertAlmostEqual(metrics["max_outflow_partition_error_amol"], .1)

    def test_empty_label_uses_absolute_dose_tolerance(self):
        row = {
            "initial_amol": "0", "in_amol": "0", "substrate_amol": "1e-13",
            "product_amol": "0", "uptake_amol": "0", "out_amol": "0",
        }
        metrics = verify.ledger_metrics([row], reference_dose_amol=1.0)
        self.assertEqual(metrics["max_balance_relative"], 0)
        self.assertAlmostEqual(metrics["max_empty_balance_amol"], 1e-13)
        self.assertEqual(metrics["empty_balance_limit_amol"], 1e-12)

    def test_mixed_analytic_values_at_protocol_observations(self):
        old10, fresh10 = verify.mixed_reference(10)
        self.assertAlmostEqual(old10, .36787944117144233)
        self.assertAlmostEqual(fresh10, .6321205588285577)
        old15, fresh15 = verify.mixed_reference(15)
        self.assertAlmostEqual(old15, np.exp(-1.5))
        self.assertAlmostEqual(fresh15, (1 - np.exp(-1)) * np.exp(-.5))

        times = [0, 10, 15, 20, 30, 60]
        fields = np.empty((len(times), 2, 1, 1))
        for index, time_s in enumerate(times):
            fields[index, :, 0, 0] = verify.mixed_reference(time_s)
        self.assertLess(verify.mixed_observation_error(times, fields), 1e-15)
        fields[3, 1, 0, 0] += .002
        self.assertAlmostEqual(verify.mixed_observation_error(times, fields), .002)

    def test_block_average_2d_and_3d_preserves_observations_and_labels(self):
        field2d = np.arange(2 * 2 * 4 * 4, dtype=float).reshape(2, 2, 4, 4)
        averaged2d = verify.block_average(field2d, 2, 2)
        self.assertEqual(averaged2d.shape, (2, 2, 2, 2))
        self.assertEqual(averaged2d[1, 1, 1, 1], field2d[1, 1, 2:4, 2:4].mean())

        field3d = np.arange(2 * 2 * 4 * 4 * 4, dtype=float).reshape(2, 2, 4, 4, 4)
        averaged3d = verify.block_average(field3d, 2, 3)
        self.assertEqual(averaged3d.shape, (2, 2, 2, 2, 2))
        expected = field3d[0, 1, 2:4, 0:2, 2:4].mean()
        self.assertEqual(averaged3d[0, 1, 1, 0, 1], expected)

    def test_depth_mean_and_full_field_difference_cover_both_labels(self):
        plane = np.zeros((2, 2, 2, 2))
        volume = np.zeros((2, 2, 4, 2, 2))
        volume[:, :, :2] = .25
        volume[:, :, 2:] = .75
        projected = verify.depth_average(volume)
        np.testing.assert_array_equal(projected, np.full_like(projected, .5))
        fields_2d = {name: projected.copy() for name in verify.STATE_FIELDS}
        fields_3d = {name: projected.copy() for name in verify.STATE_FIELDS}
        difference, _name = verify.max_field_difference(fields_2d, fields_3d)
        self.assertEqual(difference, 0)
        fields_2d["substrate"][1, 1, 1, 1] = .8
        difference, name = verify.max_field_difference(fields_2d, fields_3d)
        self.assertAlmostEqual(difference, .3)
        self.assertEqual(name, "substrate")

    def test_schedule_dose_uses_total_volume_and_piecewise_feed(self):
        scenario = {
            "geometry": {"mode": "spatial", "dimension": 2, "cells_per_axis": 8,
                         "side_um": 10.0, "depth_um": 10.0},
            "transport": {"flow_um3_s": 100.0},
            "initial_uM": {"old": 1.0, "fresh": 0.0},
            "inlet": [
                {"until_s": 10.0, "old_uM": 0.0, "fresh_uM": 1.0},
                {"until_s": 60.0, "old_uM": 0.0, "fresh_uM": 0.0},
            ],
        }
        self.assertEqual(verify.reference_dose_amol(scenario), 1.0)
        self.assertEqual(verify._chamber_volume_um3(scenario), 1000.0)
        self.assertAlmostEqual(verify._cell_volume_um3(scenario), 1000 / 64)
        self.assertEqual(verify._expected_inlet(scenario, 10, "fresh"), 1.0)
        self.assertEqual(verify._expected_inlet(scenario, 15, "fresh"), 1.0)
        self.assertEqual(verify._expected_inlet(scenario, 60, "fresh"), 1.0)

    def test_saved_field_sum_uses_cell_volume_and_ledger_labels(self):
        scenario = {
            "geometry": {"mode": "spatial", "dimension": 2, "cells_per_axis": 8,
                         "side_um": 10.0, "depth_um": 10.0},
            "transport": {"flow_um3_s": 0.0},
            "initial_uM": {"old": 1.0, "fresh": 0.0},
            "inlet": [{"until_s": 1.0, "old_uM": 0.0, "fresh_uM": 0.0}],
        }
        ledger = []
        for label, amount in (("old", 1.0), ("fresh", 0.0)):
            ledger.append({
                "time_s": "0", "label": label, "initial_amol": str(amount), "in_amol": "0",
                "substrate_amol": str(amount), "product_amol": "0", "uptake_amol": "0",
            })
        fields = {
            "substrate": np.zeros((1, 2, 8, 8)),
            "product": np.zeros((1, 2, 8, 8)),
            "uptake": np.zeros((1, 2, 8, 8)),
        }
        fields["substrate"][0, 0] = 1.0
        result = {"times": np.array([0.0]), "fields": fields}
        metrics = verify._independent_record_checks(ledger, scenario, result, dose=1.0)
        self.assertEqual(metrics["max_schedule_dose_error_amol"], 0.0)
        self.assertEqual(metrics["max_field_inventory_relative"], 0.0)
        self.assertEqual(metrics["max_field_inventory_empty_amol"], 0.0)


if __name__ == "__main__":
    unittest.main()
