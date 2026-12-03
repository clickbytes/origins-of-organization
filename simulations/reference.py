"""Explicit finite-volume transport reference for labelled concentrations."""

import numpy as np


class Transport:
    """Advect along x and diffuse isotropically on a uniform cell grid.

    ``mobile`` stores species, label, then spatial axes. Its first two axes
    have length two (A/P and old/fresh). In two dimensions ``depth_um`` is
    the physical thickness represented by each cell.
    """

    def __init__(self, shape, dx_um, depth_um, velocity_um_s, diffusion_um2_s):
        self.shape = tuple(shape)
        if len(self.shape) not in (2, 3) or any(n < 1 for n in self.shape):
            raise ValueError("shape must be (y, x) or (z, y, x), with positive sizes")
        if dx_um <= 0 or depth_um <= 0 or diffusion_um2_s < 0:
            raise ValueError("cell size and depth must be positive; diffusion nonnegative")
        self.dx_um = float(dx_um)
        self.depth_um = float(depth_um)
        self.velocity_um_s = float(velocity_um_s)
        self.diffusion_um2_s = float(diffusion_um2_s)
        if len(self.shape) == 2:
            self.cell_volume_um3 = self.dx_um ** 2 * self.depth_um
        else:
            self.cell_volume_um3 = self.dx_um ** 3

    def step(self, mobile, feed, dt):
        """Advance concentrations in place and return boundary amounts.

        Returned ``(in_amol, out_amol)`` arrays are indexed by species and
        label. The conversion is 1e-3 amol per (µM µm³).
        """
        if not isinstance(mobile, np.ndarray) or mobile.dtype != np.float64:
            raise TypeError("mobile must be a float64 numpy array")
        if mobile.shape != (2, 2, *self.shape):
            raise ValueError("mobile must have shape (2, 2, *shape)")
        feed = np.asarray(feed, dtype=np.float64)
        if feed.shape != (2, 2):
            raise ValueError("feed must have shape (2, 2)")
        if dt < 0:
            raise ValueError("dt must be nonnegative")
        dt = float(dt)
        before = mobile  # all changes accumulate in delta until every face has been read
        delta = np.zeros_like(mobile)

        # Each internal diffusive face is counted once. The centered flux
        # produces D*dt/dx² times the concentration difference on each side.
        for axis in range(2, mobile.ndim):
            left = [slice(None)] * mobile.ndim
            right = [slice(None)] * mobile.ndim
            left[axis] = slice(None, -1)
            right[axis] = slice(1, None)
            left, right = tuple(left), tuple(right)
            transfer = (self.diffusion_um2_s * dt / self.dx_um ** 2
                        * (before[left] - before[right]))
            delta[left] -= transfer
            delta[right] += transfer

        # Amount crossing one x-normal face, in concentration × cell-volume units.
        # Apply these same transfers to the edge cells and to the external ledger.
        low, high = (0, -1) if self.velocity_um_s >= 0 else (-1, 0)
        courant = abs(self.velocity_um_s) * dt / self.dx_um
        upstream = before[..., :-1] if self.velocity_um_s >= 0 else before[..., 1:]
        internal = self.velocity_um_s * dt / self.dx_um * upstream
        delta[..., :-1] -= internal
        delta[..., 1:] += internal
        feed_face = feed.reshape((2, 2) + (1,) * (len(self.shape) - 1))
        entering = np.broadcast_to(feed_face, before[..., low].shape) * courant
        leaving = before[..., high] * courant
        delta[..., low] += entering
        delta[..., high] -= leaving
        mobile += delta
        axes = tuple(range(2, entering.ndim))
        factor = self.cell_volume_um3 * 1e-3
        return entering.sum(axis=axes) * factor, leaving.sum(axis=axes) * factor
