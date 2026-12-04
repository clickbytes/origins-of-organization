"""Known synthetic calibration and adversarial immutable-score checks."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from analysis import fresh_challenge as core
from analysis import fresh_challenge_fit as fit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/fresh_challenge"


class FrozenChallengeFit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.protocol = json.loads((DATA / "synthetic-protocol.json").read_text())
        self.calibration = json.loads((DATA / "synthetic-calibration.json").read_text())
        self.test_raw = (DATA / "synthetic-test.json").read_bytes()
        self.protocol["parameter_ranges"] = {
            "kon_A_uM_inv_s": {"lower": .4, "upper": 1.6, "origin": "assumed", "provenance_id": "synthetic-source"}}
        self.protocol["calibration_threshold"] = None
        self.protocol["test_threshold"] = None
        self.protocol_path = self.root / "protocol.json"
        self.calibration_path = self.root / "calibration.json"
        self.test_path = self.root / "sealed-test.json"
        self.write_inputs()

    def write_inputs(self):
        core._write_json(self.protocol_path, self.protocol)
        core._write_json(self.calibration_path, self.calibration)

    def make_lock(self):
        # There is deliberately no response file available during calibration.
        self.assertFalse(self.test_path.exists())
        fit.lock(self.calibration_path, self.protocol_path, self.root / "locked")
        return self.root / "locked/lock.json"

    def test_known_grid_recovery_baseline_and_score_without_refitting(self):
        locked_path = self.make_lock()
        locked = json.loads(locked_path.read_text())
        self.assertEqual(locked["grid_points"], 3)
        self.assertAlmostEqual(locked["parameters"]["kon_A_uM_inv_s"], .8, places=14)
        self.assertLess(locked["calibration_mae"], 1e-10)
        self.assertIsNone(locked["calibration_threshold"])
        before = locked_path.read_bytes()
        self.test_path.write_bytes(self.test_raw)
        with patch.object(fit, "simulate", side_effect=AssertionError("score must use frozen forecasts")):
            fit.score(locked_path, self.test_path, self.root / "score")
        score = json.loads((self.root / "score/score.json").read_text())
        self.assertLess(score["model_mae_fractional_retention"], 1e-10)
        self.assertGreater(score["baseline_mae_fractional_retention"], 1e-4)
        self.assertEqual(score["n_independent_preparations"], 1)
        self.assertEqual(score["verdict"], "no_threshold_no_verdict")
        self.assertEqual(locked_path.read_bytes(), before)
        for p in (self.root / "locked").glob("*.json"):
            self.assertNotIn(b"\r", p.read_bytes())
        with self.assertRaises(FileExistsError):
            fit.score(locked_path, self.test_path, self.root / "score")

    def test_lock_tampering_is_rejected(self):
        locked_path = self.make_lock()
        obj = json.loads(locked_path.read_text())
        obj["predictions"][0]["predicted_retention"] = .123
        core._write_json(locked_path, obj)
        self.test_path.write_bytes(self.test_raw)
        with self.assertRaisesRegex(ValueError, "forecast hash"):
            fit.score(locked_path, self.test_path, self.root / "score")
        self.assertFalse((self.root / "score").exists())

    def test_wrong_test_bytes_are_rejected_before_scoring(self):
        locked_path = self.make_lock()
        self.test_path.write_bytes(self.test_raw + b"\n")
        with self.assertRaisesRegex(ValueError, "test-file hash"):
            fit.score(locked_path, self.test_path, self.root / "score")

    def test_calibration_covariates_cannot_be_substituted(self):
        self.calibration["preparations"][0]["volume_um3"]["value"] *= 2
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, "covariates"):
            self.make_lock()

    def test_independent_group_cannot_cross_the_split(self):
        self.protocol["expected_test"]["units"][0]["independent_group_id"] = self.protocol["expected_calibration_units"][0]["independent_group_id"]
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, "(independent|group)"):
            self.make_lock()

    def test_zero_association_prediction_uses_supplied_parameters(self):
        params = dict(self.protocol["parameters"], kon_A_uM_inv_s=0.)
        row = fit._predict(self.protocol["expected_test"]["units"][0], params, 2e-10)
        self.assertEqual(row["predicted_wall_amol"], 0.)
        self.assertEqual(row["predicted_retention"], 0.)
        self.assertAlmostEqual(row["predicted_dose_amol"], .02)

    def test_empirical_lock_requires_eligibility(self):
        self.protocol["kind"] = "empirical"
        self.protocol.pop("eligibility", None)
        self.write_inputs()
        with self.assertRaises(ValueError):
            self.make_lock()

    def test_empirical_lock_does_not_promote_assumed_measurements(self):
        self.protocol["kind"] = "empirical"
        self.protocol["parameter_ranges"] = {}
        self.protocol["eligibility"] = {"approved": True, "basis": "synthetic adversarial fixture"}
        self.protocol["provenance"]["rates"] = {"origin": "source_reported", "locator": "test only"}
        self.protocol["parameter_provenance"] = {k: "rates" for k in fit.PARAMETERS}
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, "cannot be assumed"):
            self.make_lock()

    def test_technical_repeats_keep_one_independent_test_unit(self):
        test = json.loads(self.test_raw)
        reads = test["preparations"][0]["technical_reads"]
        original = reads[0]["wall_amol"]["value"]
        extra = copy.deepcopy(reads[0])
        extra["read_id"] += "-technical-repeat"
        reads[0]["wall_amol"]["value"] = original - .0001
        extra["wall_amol"]["value"] = original + .0001
        reads.append(extra)
        self.test_raw = (json.dumps(test, sort_keys=True, indent=2) + "\n").encode("utf-8")
        self.protocol["expected_test"]["sha256"] = core.sha256_bytes(self.test_raw)
        self.write_inputs()
        locked_path = self.make_lock()
        self.test_path.write_bytes(self.test_raw)
        fit.score(locked_path, self.test_path, self.root / "score")
        score = json.loads((self.root / "score/score.json").read_text())
        self.assertEqual(score["n_independent_preparations"], 1)
        self.assertEqual(score["n_technical_reads"], 2)
        self.assertLess(score["model_mae_fractional_retention"], 1e-10)

    def test_finite_grid_midpoints_and_fixed_measured_parameters(self):
        p = copy.deepcopy(self.protocol)
        p["parameter_ranges"]["koff_A_s"] = {
            "lower": 0., "upper": .1, "origin": "assumed", "provenance_id": "synthetic-source"}
        vectors = fit._grid(p)
        self.assertEqual(len(vectors), 9)
        self.assertEqual(sorted({v["koff_A_s"] for v in vectors}), [0., .05, .1])
        self.assertAlmostEqual(sorted({v["kon_A_uM_inv_s"] for v in vectors})[1], .8)
        p["kind"] = "empirical"
        p["eligibility"] = {"approved": True, "basis": "synthetic schema test, not empirical evidence"}
        p["provenance"]["measured-control"] = {"origin": "measured", "locator": "test only"}
        p["parameter_provenance"] = {k: "measured-control" for k in fit.PARAMETERS}
        with self.assertRaisesRegex(ValueError, "measured parameters"):
            fit._grid(p)

    def test_independent_history_weighting_not_technical_read_count(self):
        observations = {"a": {"history": "A_then_B"}, "b": {"history": "A_then_B"},
                        "c": {"history": "simultaneous"}}
        # Mean within AB is .2; mean simultaneous is .8; equal history mean .5.
        self.assertAlmostEqual(fit._equal_history_mean({"a": .1, "b": .3, "c": .8}, observations,
                                                      ["A_then_B", "simultaneous"]), .5)

    def test_duplicate_histories_cannot_reweight_the_objective(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            fit._equal_history_mean({"a": 0., "b": 1.},
                                    {"a": {"history": "A_then_B"}, "b": {"history": "simultaneous"}},
                                    ["A_then_B", "simultaneous", "A_then_B"])

    def test_failed_grid_preserves_case_and_issues_no_lock(self):
        with patch.object(fit, "_predict", side_effect=ArithmeticError("independent injected balance failure")):
            with self.assertRaisesRegex(ArithmeticError, "grid incomplete"):
                self.make_lock()
        points = json.loads((self.root / "locked/grid.json").read_text())
        self.assertEqual(len(points), 3)
        self.assertTrue(all("balance failure" in p["failure"] for p in points))
        self.assertFalse((self.root / "locked/lock.json").exists())

    def test_budget_exhaustion_does_not_issue_partial_lock(self):
        with patch.object(fit.time, "process_time", side_effect=[0., 7201., 7202.]):
            with self.assertRaisesRegex(ArithmeticError, "grid incomplete"):
                self.make_lock()
        self.assertTrue((self.root / "locked/incomplete.json").exists())
        self.assertFalse((self.root / "locked/lock.json").exists())


if __name__ == "__main__":
    unittest.main()
