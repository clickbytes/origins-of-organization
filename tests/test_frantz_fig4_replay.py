"""Replay the retrospective Figure 4 audit and protect its historical inputs."""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from analysis.frantz_fig4_audit import map_reading, score
from analysis.frantz_fig4_report import report

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/frantz_fig4_audit'
RESULT=ROOT/'analysis/results/frantz_fig4_audit'

class FrozenAuditReplay(unittest.TestCase):
    def test_frozen_audit_replays_and_protected_inputs_match(self):
        manifest=json.loads((DATA/'protected_manifest.json').read_text())
        for name,digest in manifest['sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest,name)
        if not (DATA/'source/page3-300dpi.png').is_file():
            self.skipTest('source PNGs are not redistributed (see source/REMOVED.md); fetch them from source to replay the audit')
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            map_reading(DATA/'reconciliation/accepted-annotations.json',path/'map')
            for name in ('accepted.csv','mapped_markers.csv'):
                self.assertEqual((path/'map'/name).read_bytes(),(DATA/'accepted'/name).read_bytes(),name)
            lock=ROOT/'analysis/results/surface-forecast/forecast.json'
            score(path/'map/accepted.csv',lock,path/'score')
            self.assertEqual((path/'score/score.csv').read_bytes(),(RESULT/'score/score.csv').read_bytes())
            got=json.loads((path/'score/report.json').read_text());want=json.loads((RESULT/'score/report.json').read_text())
            for field in ('forecast_file','curve_file'):got.pop(field);want.pop(field)
            self.assertEqual(got,want)
            report(path/'map',lock,path/'diagnostics')
            for name in ('historical-comparison.csv','diagnostic.svg','limits.md'):
                self.assertEqual((path/'diagnostics'/name).read_bytes(),(RESULT/'diagnostics'/name).read_bytes(),name)
            with (path/'map/accepted.csv').open() as f:
                curves=list(csv.DictReader(f))
            self.assertEqual(len(curves),16)
            self.assertEqual(sum(r['status']=='mapped' for r in curves),7)
            self.assertEqual(got['verdict'],'incomplete_source')
            self.assertIsNone(got['model_mae_bounds'])
            self.assertIsNone(got['reference_12h_mae_bounds'])

if __name__=='__main__':unittest.main()
