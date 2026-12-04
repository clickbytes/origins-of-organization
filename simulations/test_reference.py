"""Transport reference tests: nonuniform fields and measured boundary ledger."""

import unittest

import numpy as np

from simulations.reference import Transport


class TransportTests(unittest.TestCase):
    def test_nonuniform_field_boundary_flux_and_label_ledger(self):
        shape = (1, 3)
        transport = Transport(shape, dx_um=2.0, depth_um=5.0,
                              velocity_um_s=0.4, diffusion_um2_s=0.2)
        mobile = np.zeros((2, 2, *shape), dtype=np.float64)
        mobile[:, :, 0, :] = [[ [1.0, 0.5, 0.25], [0.2, 0.4, 0.8] ],
                              [ [0.0, 0.3, 0.6], [0.9, 0.6, 0.3] ]]
        feed = np.array([[2.0, 3.0], [4.0, 5.0]])
        initial = mobile.copy()
        dt = 0.1

        inflow, outflow = transport.step(mobile, feed, dt)

        face_area = 2.0 * 5.0
        np.testing.assert_allclose(inflow, feed * 0.4 * dt * face_area * 1e-3)
        np.testing.assert_allclose(outflow, initial[:, :, 0, -1] * 0.4 * dt * face_area * 1e-3)
        # Diffusion is internal, so each species and label closes against the
        # actual advective boundary fluxes, including on a nonuniform field.
        amount_change = (mobile - initial).sum(axis=(2, 3)) * (2.0 ** 2 * 5.0) * 1e-3
        np.testing.assert_allclose(amount_change, inflow - outflow, atol=1e-14)
        self.assertGreater(mobile[0, 0, 0, 0], initial[0, 0, 0, 0])
        self.assertGreater(mobile[0, 0, 0, 1], initial[0, 0, 0, 1])

    def test_diffusion_has_no_external_flux(self):
        mobile = np.zeros((2, 2, 2, 3), dtype=np.float64)
        mobile[0, 0, 0, 0] = 1.0
        mobile[1, 1, 1, 2] = 2.0
        initial_totals = mobile.sum(axis=(2, 3))
        transport = Transport((2, 3), dx_um=1.5, depth_um=4.0,
                              velocity_um_s=0.0, diffusion_um2_s=0.1)

        incoming, outgoing = transport.step(mobile, np.zeros((2, 2)), 0.2)

        np.testing.assert_array_equal(incoming, np.zeros((2, 2)))
        np.testing.assert_array_equal(outgoing, np.zeros((2, 2)))
        np.testing.assert_allclose(mobile.sum(axis=(2, 3)), initial_totals)
        self.assertTrue(np.any((mobile > 0) & (mobile < 2)))


if __name__ == "__main__":
    unittest.main()
