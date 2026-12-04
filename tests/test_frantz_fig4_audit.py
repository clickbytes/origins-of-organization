import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from analysis.frantz_fig4_audit import CSV_FIELDS, interpolation_envelope, map_reading, score


class AuditSyntheticTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "page.png").write_bytes(b"synthetic page")
        (self.root / "plot.png").write_bytes(b"synthetic crop")
        self.reading = self.root / "reading.json"
        self.out = self.root / "mapped"

    def tearDown(self):
        self.tmp.cleanup()

    def write_reading(self, markers=None):
        reading = {
            "schema": "frantz-annotations/1", "reader": "synthetic",
            "sources": [{"path": "page.png", "sha256": hashlib.sha256((self.root / "page.png").read_bytes()).hexdigest()},
                        {"path": "plot.png", "sha256": hashlib.sha256((self.root / "plot.png").read_bytes()).hexdigest()}],
            "coordinate_system": "synthetic crop pixels; origin top left",
            "series": {a: "synthetic" for a in ("0.5", "6", "12", "24")},
            "axes": {"x": [{"value": "0", "low": "0", "high": "0"}, {"value": "6", "low": "600", "high": "600"}],
                     "y": [{"value": "-1.6", "low": "160", "high": "160"}, {"value": "0", "low": "0", "high": "0"}]},
            "markers": markers if markers is not None else [
                {"id": f"{a}-{x}", "series": [a], "x_low": str(x*100), "x_high": str(x*100),
                 "y_low": str(x*10), "y_high": str(x*10), "status": "visible", "notes": "synthetic"}
                for a in ("0.5", "6", "12", "24") for x in (0, 1, 2, 3, 4, 5, 6)]}
        self.reading.write_text(json.dumps(reading), encoding="utf-8")

    def test_map_produces_sixteen_rows_and_inverts_pixel_y(self):
        self.write_reading()
        map_reading(self.reading, self.out)
        with (self.out / "accepted.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 16)
        at_one = next(r for r in rows if r["age_h"] == "24" and r["time_h"] == "1")
        self.assertEqual(at_one["log_low"], "-0.100000000000")
        self.assertEqual(tuple(rows[0]), CSV_FIELDS)

    def test_hash_mismatch_and_existing_output_are_rejected(self):
        self.write_reading()
        obj = json.loads(self.reading.read_text())
        obj["sources"][0]["sha256"] = "0" * 64
        self.reading.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            map_reading(self.reading, self.out)
        self.out.mkdir()
        with self.assertRaisesRegex(ValueError, "existing"):
            map_reading(self.reading, self.out)

    def test_duplicate_marker_id_is_rejected(self):
        marker = {"id": "x", "series": ["0.5"], "x_low": "50", "x_high": "50", "y_low": "10", "y_high": "10", "status": "visible"}
        self.write_reading([marker, marker])
        with self.assertRaisesRegex(ValueError, "unique"):
            map_reading(self.reading, self.out)

    def test_bad_tick_and_reversed_marker_bounds_are_rejected(self):
        self.write_reading()
        obj = json.loads(self.reading.read_text())
        obj["axes"]["x"].insert(1, {"value": "3", "low": "400", "high": "401"})
        self.reading.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, "intermediate tick"):
            map_reading(self.reading, self.out)
        self.out = self.root / "mapped2"
        self.write_reading()
        obj = json.loads(self.reading.read_text())
        obj["markers"][0]["x_low"], obj["markers"][0]["x_high"] = "5", "4"
        self.reading.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, "reversed"):
            map_reading(self.reading, self.out)

    def test_clipped_region_only_makes_affected_time_missing_and_no_extrapolation(self):
        markers = [{"id": f"{a}-{x}", "series": [a], "x_low": str(x*100), "x_high": str(x*100),
                   "y_low": str(x*10), "y_high": str(x*10), "status": "visible"}
                   for a in ("0.5", "6", "12", "24") for x in (1, 2, 3)]
        markers.append({"id": "edge", "series": ["24"], "x_low": "40", "x_high": "60", "status": "unreadable"})
        self.write_reading(markers)
        map_reading(self.reading, self.out)
        with (self.out / "accepted.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        age24 = {r["time_h"]: r for r in rows if r["age_h"] == "24"}
        self.assertEqual(age24["0.5"]["status"], "missing")
        self.assertEqual(age24["1"]["status"], "mapped")
        self.assertEqual(age24["3"]["status"], "mapped")
        self.assertEqual(age24["0.5"]["log_low"], "")

    def test_outward_rounding_negative_fraction(self):
        from fractions import Fraction as F
        from analysis.frantz_fig4_audit import _outward
        value = F(-1, 3)
        self.assertLessEqual(F(_outward(value)), value)
        self.assertGreaterEqual(F(_outward(value, upper=True)), value)

    def test_exact_frozen_threshold_is_not_persistent(self):
        curves = self.root / "exact.csv"
        rows = []
        for age in ("0.5", "6", "12", "24"):
            for t in ("0.5", "1", "2", "3"):
                rows.append({"age_h": age, "time_h": t, "log_low": "0", "log_nominal": "0", "log_high": "0", "status": "mapped", "point_ids": "synthetic"})
        with curves.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CSV_FIELDS, lineterminator="\n"); w.writeheader(); w.writerows(rows)
        locked = self.root / "threshold.json"
        threshold = 0.13505263157894737
        locked.write_text(json.dumps({"score_threshold_log": threshold, "predictions": [{"time_h": t, "model_log": threshold, "reference_12h_log": 0} for t in (0.5, 1, 2, 3)]}))
        out = self.root / "threshold-score"
        score(curves, locked, out)
        report = json.loads((out / "report.json").read_text())
        self.assertEqual(report["verdict"], "inconclusive")

    def test_score_uses_locked_predictions_and_missing_means_incomplete(self):
        self.write_reading()
        map_reading(self.reading, self.out)
        curves = self.out / "accepted.csv"
        locked = self.root / "locked.json"
        locked.write_text(json.dumps({"score_threshold_log": 0.13505263157894737,
            "predictions": [{"time_h": t, "model_log": -0.5, "reference_12h_log": -0.5} for t in (0.5, 1, 2, 3)]}))
        scored = self.root / "scored"
        score(curves, locked, scored)
        report = json.loads((scored / "report.json").read_text())
        self.assertIn(report["verdict"], {"persistent_discrepancy", "inconclusive", "accurate"})
        with (scored / "score.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 4)
        # A missing 24 h interval cannot shrink the denominator.
        with curves.open(newline="") as f:
            source_rows = list(csv.DictReader(f))
        for row in source_rows:
            if row["age_h"] == "24" and row["time_h"] == "3":
                row.update(log_low="", log_nominal="", log_high="", status="missing")
        with curves.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, lineterminator="\n"); writer.writeheader(); writer.writerows(source_rows)
        incomplete = self.root / "incomplete"
        score(curves, locked, incomplete)
        report = json.loads((incomplete / "report.json").read_text())
        self.assertEqual(report["verdict"], "incomplete_source")
        self.assertIsNone(report["model_mae_bounds"])

    def test_historical_time_tolerance_envelope_keeps_both_dimensions(self):
        from fractions import Fraction as F
        points = [{"x": (F(0), F(0)), "y": (F(-1, 10), F(-1, 10))},
                  {"x": (F(2), F(2)), "y": (F(-3, 10), F(-3, 10))}]
        lo, hi = interpolation_envelope(points, F(19, 20), F(21, 20))
        self.assertLessEqual(lo, F(-1, 5))
        self.assertGreaterEqual(hi, F(-1, 5))

    def test_unknown_adjacent_endpoint_cannot_be_bypassed(self):
        from fractions import Fraction as F
        from analysis.frantz_fig4_audit import _estimate
        def point(x, y, optional=False):
            return {"id": str(x), "x": (F(x), F(x)), "y": None if y is None else (F(y), F(y)), "optional": optional}
        p = [point(0, 0), point(1, None), point(3, 0)]
        self.assertIsNone(_estimate(p, F(2)))
        p.append(point('1.5', 0))
        self.assertEqual(_estimate(p, F(2))[:2], (F(0), F(0)))
        self.assertIsNone(_estimate([point(0,0,True), point(3,0,True)], F(2)))

    def test_mandatory_kink_cannot_be_skipped(self):
        from fractions import Fraction as F
        points = [{"id":str(x), "x":(F(x),F(x)), "y":(F(y),F(y))} for x,y in [(0,0),(1,1),(3,0)]]
        self.assertEqual(interpolation_envelope(points,F(2),F(2)),(F(1,2),F(1,2)))

    def test_nonzero_pixel_box_inverted_y_encloses_both_edges(self):
        self.write_reading()
        obj=json.loads(self.reading.read_text())
        for p in obj['markers']:
            p['y_high']=str(int(p['y_low'])+2)
        self.reading.write_text(json.dumps(obj))
        map_reading(self.reading,self.out)
        with (self.out/'accepted.csv').open() as f:
            r=next(r for r in csv.DictReader(f) if r['age_h']=='24' and r['time_h']=='1')
        self.assertEqual(r['log_low'],'-0.120000000000')
        self.assertEqual(r['log_high'],'-0.100000000000')


if __name__ == "__main__":
    unittest.main()
