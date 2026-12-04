"""Schema, leakage, immutable-input and pilot-control tests for Q-0004."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from analysis import fresh_challenge as fresh

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/fresh_challenge"


class FreshChallengeValidation(unittest.TestCase):
    def setUp(self):
        self.protocol = json.loads((DATA / "synthetic-protocol.json").read_text(encoding="utf-8"))
        self.calibration = json.loads((DATA / "synthetic-calibration.json").read_text(encoding="utf-8"))
        self.test = json.loads((DATA / "synthetic-test.json").read_text(encoding="utf-8"))

    def test_committed_synthetic_inputs_validate(self):
        fresh.validate_protocol(self.protocol)
        fresh.validate_dataset(self.calibration, self.protocol, role="calibration")
        fresh.validate_dataset(self.test, self.protocol, role="test")

    def test_wrong_units_null_and_zero_are_distinct(self):
        bad = copy.deepcopy(self.test)
        bad["preparations"][0]["flow_um3_s"]["unit"] = "kg"
        with self.assertRaisesRegex(ValueError, "unit"):
            fresh.validate_dataset(bad, self.protocol, role="test")
        bad = copy.deepcopy(self.test)
        bad["preparations"][0]["pre_state"]["old_A"]["wall"] = None
        with self.assertRaises(ValueError):
            fresh.validate_dataset(bad, self.protocol, role="test")

    def test_cannot_change_sealed_covariates_or_history(self):
        bad = copy.deepcopy(self.test)
        bad["preparations"][0]["pre_state"]["old_A"]["wall"]["value"] += .001
        with self.assertRaisesRegex(ValueError, "covariates"):
            fresh.validate_dataset(bad, self.protocol, role="test")
        bad = copy.deepcopy(self.test)
        bad["preparations"][0]["history"] = "A_then_B"
        with self.assertRaises(ValueError):
            fresh.validate_dataset(bad, self.protocol, role="test")

    def test_duplicates_censoring_and_future_dose_are_rejected(self):
        bad = copy.deepcopy(self.test)
        bad["preparations"][0]["technical_reads"].append(copy.deepcopy(bad["preparations"][0]["technical_reads"][0]))
        with self.assertRaisesRegex(ValueError, "read IDs"):
            fresh.validate_dataset(bad, self.protocol, role="test")
        bad = copy.deepcopy(self.test)
        bad["preparations"][0]["technical_reads"][0]["censoring"] = "left"
        with self.assertRaisesRegex(ValueError, "censored"):
            fresh.validate_dataset(bad, self.protocol, role="test")
        bad = copy.deepcopy(self.test)
        bad["preparations"][0]["dose_amol"]["value"] = 0
        with self.assertRaisesRegex(ValueError, "dose"):
            fresh.validate_dataset(bad, self.protocol, role="test")

    def test_frozen_gates_histories_and_phase_inputs_cannot_drift(self):
        for mutation in (lambda p: p["numerical"].update(balance_amol=1.),
                         lambda p: p["aggregation"]["calibration_histories"].append("A_then_B"),
                         lambda p: p["histories"]["A_then_B"]["phases"][0].update(old_A=2.)):
            bad = copy.deepcopy(self.protocol)
            mutation(bad)
            with self.assertRaises(ValueError):
                fresh.validate_protocol(bad)

    def test_confidence_interval_keeps_its_level_and_endpoints(self):
        read = self.test["preparations"][0]["technical_reads"][0]
        lower, upper = copy.deepcopy(read["wall_amol"]), copy.deepcopy(read["wall_amol"])
        lower["value"] *= .9
        upper["value"] *= 1.1
        read["uncertainty"] = {"kind": "CI", "confidence_level": .95, "lower": lower, "upper": upper}
        fresh.validate_dataset(self.test, self.protocol, role="test")
        del read["uncertainty"]["confidence_level"]
        with self.assertRaises(ValueError):
            fresh.validate_dataset(self.test, self.protocol, role="test")

    def test_test_bytes_match_protocol_seal(self):
        import hashlib
        raw = (DATA / "synthetic-test.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), self.protocol["expected_test"]["sha256"])


class FreshChallengeControls(unittest.TestCase):
    def test_controls_pilot_replays_c0009_and_archives_actual_steps(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "pilot"
            fresh.controls(DATA / "synthetic-protocol.json", out)
            manifest = json.loads((out / "manifest.json").read_text())
            self.assertEqual(manifest["pilot_status"], "passed")
            self.assertEqual(len(manifest["intervals"]), 6)
            self.assertEqual(len(manifest["restart_errors"]), 3)
            self.assertTrue(all(x["max_restart_error_amol"] <= 1e-10 for x in manifest["restart_errors"]))
            self.assertEqual(len(list(csv_rows(out / "contrasts.csv"))), 3)
            self.assertEqual(len(list(csv_rows(out / "pilot.csv"))), 6)
            self.assertTrue(all("elapsed_seconds" in row and "cpu_seconds" in row for row in csv_rows(out / "pilot.csv")))
            with self.assertRaises(FileExistsError):
                fresh.controls(DATA / "synthetic-protocol.json", out)
            # A stopped exploration retains its empty checkpoint and issues no rank.
            with patch.object(fresh.time, "process_time", side_effect=[0., 7201., 7202.]), \
                 patch.object(fresh, "simulate", side_effect=AssertionError("no budget left to run")):
                fresh.design(DATA / "synthetic-protocol.json", Path(temp) / "limited", pilot_path=out)
            limited = json.loads((Path(temp) / "limited/manifest.json").read_text())
            self.assertFalse(limited["complete"])
            self.assertEqual(limited["completed_parameter_vectors"], 0)
            self.assertFalse((Path(temp) / "limited/ranking.csv").exists())
            # Regression for the first real sweep failure: numpy.bool_ in a
            # completed contrast checkpoint must become a JSON Boolean.
            result = fresh.simulate(fresh._scenario("A_then_B", self_protocol(), .005))
            with patch.object(fresh, "simulate", return_value=result):
                fresh.design(DATA / "synthetic-protocol.json", Path(temp) / "serialization", pilot_path=out)
            checkpoint = json.loads((Path(temp) / "serialization/ofat-progress.json").read_text())
            self.assertEqual(checkpoint["completed_vectors"], 15)
            self.assertEqual(len(checkpoint["contrasts"]), 45)
            self.assertTrue(all(type(r["resolved"]) is bool for r in checkpoint["contrasts"]))
            # Reusing a tampered pilot must fail before any exploration.
            (out / "pilot.csv").write_bytes((out / "pilot.csv").read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "hash/size"):
                fresh.design(DATA / "synthetic-protocol.json", Path(temp) / "tampered", pilot_path=out)


def self_protocol():
    return json.loads((DATA / "synthetic-protocol.json").read_text(encoding="utf-8"))


def csv_rows(path):
    import csv
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


if __name__ == "__main__":
    unittest.main()
