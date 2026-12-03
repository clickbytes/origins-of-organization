"""Saved-field snapshot tests using a depth-heterogeneous synthetic run."""

import json
import tempfile
import unittest
from pathlib import Path

import matplotlib.image as mpimg
import numpy as np

from simulations.snapshots import common_scales, displayed_planes, physical_axes, render_runs


def write_run(root, run_id, times, base, shape=(3, 2, 4), backend="reference",
              scenario=None, dx_um=2.0):
    root.mkdir()
    dimension = len(shape)
    if scenario is None:
        scenario = {
            "format_version": 1,
            "units": {"length": "um", "time": "s", "concentration": "uM", "amount": "amol"},
            "geometry": {"mode": "spatial", "dimension": dimension, "cells_per_axis": 2,
                         "side_um": 4, "depth_um": 6},
            "transport": {"flow_um3_s": 1, "diffusion_um2_s": 0.1,
                          "boundary": "x_feed_advective_outlet_reflecting_walls"},
            "initial_uM": {"old": 1, "fresh": 0},
            "inlet": [{"until_s": 1, "old_uM": 0, "fresh_uM": 1}],
            "processes": {}, "observations_s": list(times),
            "numerics": {"max_dt_s": 0.05},
        }
    (root / "scenario.json").write_text(json.dumps(scenario), encoding="utf-8")
    (root / "manifest.json").write_text(json.dumps({"run_id": run_id, "backend": backend,
                                                    "dx_um": dx_um, "shape": shape}), encoding="utf-8")
    fields = {}
    for quantity, offset in (("substrate", 0), ("product", 10), ("uptake", 20)):
        values = np.empty((len(times), 2, *shape), dtype=np.float64)
        for ti in range(len(times)):
            for label in range(2):
                # Depth slices differ, so z[n//2] is not the depth average.
                if dimension == 3:
                    gradient = np.arange(shape[0])[:, None, None] * 2
                else:
                    gradient = np.arange(shape[0])[:, None] * 2
                values[ti, label] = base + offset + ti + label + gradient
        fields[quantity] = values
    np.savez(root / "fields.npz", times_s=np.asarray(times, dtype=np.float64), **fields)
    return root


class SnapshotTests(unittest.TestCase):
    def test_mid_plane_axes_shared_scales_and_written_images(self):
        volume = np.arange(3 * 2 * 4, dtype=np.float64).reshape(3, 2, 4)
        planes = displayed_planes(volume)
        self.assertEqual(planes[0][0], "mid-plane z index 1")
        np.testing.assert_array_equal(planes[0][1], volume[1])
        self.assertEqual(planes[1][0], "depth mean")
        np.testing.assert_allclose(planes[1][1], volume.mean(axis=0))
        scenario = {"geometry": {"dimension": 3, "side_um": 4, "depth_um": 6}}
        manifest = {"dx_um": 2.0}
        x, y = physical_axes(volume.shape, scenario, manifest)
        np.testing.assert_array_equal(x, [1.0, 3.0, 5.0, 7.0])
        np.testing.assert_array_equal(y, [1.0, 3.0])

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = write_run(root / "first", "vol-A", [0.25, 1.0], 1.0)
            actual_scenario = {
                "format_version": 1,
                "units": {"length": "um", "time": "s", "concentration": "uM", "amount": "amol"},
                "geometry": {"mode": "spatial", "dimension": 2, "cells_per_axis": 8,
                             "side_um": 10, "depth_um": 10},
                "transport": {"flow_um3_s": 100, "diffusion_um2_s": 0.1,
                              "boundary": "x_feed_advective_outlet_reflecting_walls"},
                "initial_uM": {"old": 1, "fresh": 0},
                "inlet": [{"until_s": 10, "old_uM": 0, "fresh_uM": 1},
                          {"until_s": 60, "old_uM": 0, "fresh_uM": 0}],
                "processes": {}, "observations_s": [0, 10, 15, 20, 30, 60],
                "numerics": {"max_dt_s": 0.05},
            }
            second = write_run(root / "second", "plane-B", [0, 10, 15, 20, 30, 60], 30.0,
                               shape=(8, 8), backend="fipy", scenario=actual_scenario,
                               dx_um=1.25)
            from simulations.snapshots import load_run
            runs = [load_run(first), load_run(second)]
            expected = common_scales(runs)
            self.assertEqual(expected["substrate"], (1.0, 50.0))

            scales, images = render_runs([first, second], root / "images")
            self.assertEqual(scales, expected)
            self.assertEqual(len(images), 8)
            self.assertTrue(any("0.25s" in image.name for image in images))
            for path in images:
                self.assertTrue(path.is_file())
                pixels = mpimg.imread(path)
                self.assertGreater(pixels.shape[0], 100)
                self.assertGreater(pixels.shape[1], 100)
                self.assertGreater(float(pixels.max() - pixels.min()), 0.1)


if __name__ == "__main__":
    unittest.main()
