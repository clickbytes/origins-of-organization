"""Saved-field snapshot tests using a depth-heterogeneous synthetic run."""

import json
import tempfile
import unittest
from pathlib import Path

import matplotlib.image as mpimg
import numpy as np

from simulations.snapshots import common_scales, displayed_planes, physical_axes, render_runs


def write_run(root, run_id, times, base, shape=(3, 2, 4)):
    root.mkdir()
    (root / "scenario.json").write_text(json.dumps({"dx_um": 2.0}), encoding="utf-8")
    (root / "manifest.json").write_text(json.dumps({"run_id": run_id}), encoding="utf-8")
    fields = {}
    for quantity, offset in (("substrate", 0), ("product", 10), ("uptake", 20)):
        values = np.empty((len(times), 2, *shape), dtype=np.float64)
        for ti in range(len(times)):
            for label in range(2):
                # Depth slices differ, so z[n//2] is not the depth average.
                values[ti, label] = base + offset + ti + label + np.arange(shape[0])[:, None, None] * 2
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
        x, y = physical_axes(volume.shape, {"dx_um": 2.0})
        np.testing.assert_array_equal(x, [1.0, 3.0, 5.0, 7.0])
        np.testing.assert_array_equal(y, [1.0, 3.0])

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = write_run(root / "first", "vol-A", [0.25, 1.0], 1.0)
            second = write_run(root / "second", "vol-B", [0.5], 30.0)
            from simulations.snapshots import load_run
            runs = [load_run(first), load_run(second)]
            expected = common_scales(runs)
            self.assertEqual(expected["substrate"], (1.0, 35.0))

            scales, images = render_runs([first, second], root / "images")
            self.assertEqual(scales, expected)
            self.assertEqual(len(images), 3)
            self.assertTrue(any("0.25s" in image.name for image in images))
            for path in images:
                self.assertTrue(path.is_file())
                pixels = mpimg.imread(path)
                self.assertGreater(pixels.shape[0], 100)
                self.assertGreater(pixels.shape[1], 100)
                self.assertGreater(float(pixels.max() - pixels.min()), 0.1)


if __name__ == "__main__":
    unittest.main()
