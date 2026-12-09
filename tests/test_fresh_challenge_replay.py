"""Replay the complete finite sensitivity design and verify its scientific rows."""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from analysis import fresh_challenge as fresh

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/fresh_challenge"
EXPECTED = ROOT / "analysis/results/fresh-challenge-0.6"


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class FreshChallengeReplay(unittest.TestCase):
    def test_independent_audit_bytes_are_reproduced_with_lf(self):
        from analysis.fresh_challenge_audit import audit
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "audit"
            audit(EXPECTED, out)
            for name in ("independent-retention.csv", "independent-contrasts.csv", "independent-audit.json"):
                self.assertEqual((out / name).read_bytes(), (EXPECTED / name).read_bytes())
                self.assertNotIn(b"\r", (out / name).read_bytes())
            with self.assertRaises(ValueError):
                audit(EXPECTED, out)

    def test_replay_conditional_sensitivity(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            fresh.controls(DATA / "synthetic-protocol.json", out / "controls")
            fresh.design(DATA / "synthetic-protocol.json", out / "design", pilot_path=out / "controls")
            manifest = json.loads((out / "design/manifest.json").read_text())
            self.assertTrue(manifest["complete"])
            self.assertEqual(manifest["completed_parameter_vectors"], 15)
            self.assertEqual(manifest["unique_parameter_vectors_planned"], 11)
            observed, expected = rows(out / "design/ofat.csv"), rows(EXPECTED / "design/ofat.csv")
            self.assertEqual(len(observed), 45)
            self.assertEqual(len(expected), 45)
            for actual, saved in zip(observed, expected):
                self.assertEqual(set(actual), set(saved))
                for key in actual:
                    if key in {"elapsed_seconds", "cpu_seconds"}:
                        # Runtime is measured anew, not a byte-reproducible scientific value.
                        self.assertGreaterEqual(float(actual[key]), 0.)
                    elif key in {"parameter", "history"}:
                        self.assertEqual(actual[key], saved[key])
                    else:
                        self.assertAlmostEqual(float(actual[key]), float(saved[key]), delta=2e-12, msg=key)
            for name in ("ranking.csv", "contrasts.csv"):
                current, saved = rows(out / "design" / name), rows(EXPECTED / "design" / name)
                self.assertEqual(len(current), len(saved))
                for a, b in zip(current, saved):
                    self.assertEqual(set(a), set(b))
                    for key in a:
                        if key in {"parameter", "history_a", "history_b", "resolved"}:
                            self.assertEqual(a[key], b[key])
                        else:
                            self.assertAlmostEqual(float(a[key]), float(b[key]), delta=2e-12, msg=key)
            runs = list((out / "design").glob("run-*.json"))
            self.assertEqual(len(runs), 90)
            for path in runs:
                run = json.loads(path.read_text())
                scenario, result = run["scenario"], run["result"]
                delivered, start = 0., 0.
                for phase in scenario["inlet"]:
                    delivered += phase["fresh_A"] * scenario["flow_um3_s"] * (phase["until_s"]-start) * .001
                    start = phase["until_s"]
                self.assertAlmostEqual(delivered, .02, delta=1e-14)
                for row in result["ledger"]:
                    residual = row["initial_amol"]+row["in_amol"]-row["bulk_amol"]-row["wall_amol"]-row["effluent_amol"]
                    self.assertLessEqual(abs(residual), 2e-10)
                endpoint = next(r for r in result["ledger"] if r["label"] == "fresh_A" and r["time_s"] == 30.)
                self.assertAlmostEqual(endpoint["wall_fraction_of_dose"], endpoint["wall_amol"] / delivered, delta=1e-12)
            for p in out.rglob("*"):
                if p.is_file():
                    p.read_bytes().decode("utf-8")
                    self.assertNotIn(b"\r", p.read_bytes(), str(p))
        historical = json.loads((DATA / "historical-sha256.json").read_text())
        for name, digest in historical.items():
            if not (ROOT / name).is_file() and (ROOT / name).parent.joinpath("REMOVED.md").is_file():
                print("skipped, not redistributed (see REMOVED.md):", name)
                continue
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest, name)


if __name__ == "__main__":
    unittest.main()
