"""Measure nonuniform depth fields and render planes on a shared physical scale."""
import json
from pathlib import Path
import tempfile
import unittest

import matplotlib.image as mpimg
import numpy as np

from .snapshots import common_scales, displayed_planes, load_run, physical_extent, render_runs


class Snapshots(unittest.TestCase):
    def test_middle_plane_and_depth_average(self):
        depth = np.array([0., 1., 9., 2.])[:, None, None] * np.ones((4, 3, 5))
        middle, projection = displayed_planes(depth)
        self.assertIn("index 2", middle[0])
        np.testing.assert_array_equal(middle[1], np.full((3, 5), 9))
        np.testing.assert_array_equal(projection[1], np.full((3, 5), 3))
        self.assertEqual(physical_extent(depth.shape, 2.), (0, 10, 0, 6))

    def test_render_uses_all_saved_runs_and_times(self):
        example = Path(__file__).parent / "pulse-wash/scenario.json"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = []
            for dim, backend in ((2, "reference"), (3, "fipy")):
                run = root / backend / "example"
                run.mkdir(parents=True)
                runs.append(run)
                scenario = json.loads(example.read_text())
                scenario["geometry"].update(dimension=dim, cells_per_axis=2)
                times = [0, .25]
                scenario["observations_s"] = times
                (run/"scenario.json").write_text(json.dumps(scenario))
                (run/"manifest.json").write_text(json.dumps({"dx_um": 5, "backend": backend}))
                field = np.zeros((2, 2, *(2,) * dim))
                field[-1, 0] = dim
                np.savez(run/"fields.npz", times_s=times, substrate=field, product=field, uptake=field)
            expected = common_scales([load_run(path) for path in runs])
            self.assertEqual(expected["substrate"], (0, 3))
            scales, images = render_runs(runs, root/"images")
            self.assertEqual(scales, expected)
            self.assertEqual(len(set(images)), 4)
            self.assertTrue(any("0.25s" in p.name for p in images))
            for path in images:
                self.assertGreater(mpimg.imread(path).std(), .01)
