"""Independent small-grid checks for the optional FiPy transport backend."""

import unittest
import sys
from pathlib import Path

import numpy as np

try:
    import fipy  # noqa: F401
except ImportError as exc:  # FiPy is an optional research dependency.
    raise unittest.SkipTest(f"FiPy transport dependency unavailable: {exc}")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simulations.fipy_backend import Transport


class FiPyTransportTests(unittest.TestCase):
    def test_mixed_cell_accounts_inflow_and_outflow_in_update(self):
        transport = Transport((1, 1), 10, 10, 1, 0.1)
        mobile = np.zeros((2, 2, 1, 1), dtype=np.float64)
        mobile[0, 0, 0, 0] = 1.0
        feed = np.zeros((2, 2), dtype=np.float64)
        feed[0, 1] = 1.0

        incoming, outgoing = transport.step(mobile, feed, 0.02)

        self.assertAlmostEqual(incoming[0, 1], 0.002)
        self.assertAlmostEqual(outgoing[0, 0], 0.002)
        self.assertAlmostEqual(mobile[0, 0, 0, 0], 0.998)
        self.assertAlmostEqual(mobile[0, 1, 0, 0], 0.002)

    def test_advection_crosses_multiple_cells_in_both_directions(self):
        feed = np.zeros((2, 2), dtype=np.float64)
        feed[0, 1] = 2.0
        positive = Transport((1, 3), 1, 1, 1, 0)
        field = np.zeros((2, 2, 1, 3), dtype=np.float64)
        field[0, 0, 0] = [1.0, 2.0, 3.0]
        incoming, outgoing = positive.step(field, feed, 0.1)
        np.testing.assert_allclose(field[0, 0, 0], [0.9, 1.9, 2.9])
        np.testing.assert_allclose(field[0, 1, 0], [0.2, 0.0, 0.0])
        self.assertAlmostEqual(incoming[0, 1], 0.0002)
        self.assertAlmostEqual(outgoing[0, 0], 0.0003)

        negative = Transport((1, 3), 1, 1, -1, 0)
        field = np.zeros((2, 2, 1, 3), dtype=np.float64)
        field[0, 0, 0] = [3.0, 2.0, 1.0]
        incoming, outgoing = negative.step(field, feed, 0.1)
        np.testing.assert_allclose(field[0, 0, 0], [2.9, 1.9, 0.9])
        np.testing.assert_allclose(field[0, 1, 0], [0.0, 0.0, 0.2])
        self.assertAlmostEqual(incoming[0, 1], 0.0002)
        self.assertAlmostEqual(outgoing[0, 0], 0.0003)

    def test_central_diffusion_across_y_and_z(self):
        # Two y cells in a depth-2 slab have volume 2 and a shared face area 2.
        transport_2d = Transport((2, 1), 1, 2, 0, 0.2)
        field_2d = np.zeros((2, 2, 2, 1), dtype=np.float64)
        field_2d[0, 0, :, 0] = [1.0, 3.0]
        transport_2d.step(field_2d, np.zeros((2, 2)), 0.1)
        np.testing.assert_allclose(field_2d[0, 0, :, 0], [1.04, 2.96])

        # Two z cells in 3D have volume and shared area 1.
        transport_3d = Transport((2, 1, 1), 1, 1, 0, 0.3)
        field_3d = np.zeros((2, 2, 2, 1, 1), dtype=np.float64)
        field_3d[0, 0, :, 0, 0] = [1.0, 4.0]
        transport_3d.step(field_3d, np.zeros((2, 2)), 0.2)
        np.testing.assert_allclose(field_3d[0, 0, :, 0, 0], [1.18, 3.82])


if __name__ == "__main__":
    unittest.main()
