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
        before = mobile.copy()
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

        incoming = np.zeros((2, 2), dtype=np.float64)
        outgoing = np.zeros((2, 2), dtype=np.float64)
        face_count = self._face_cell_count()
        feed_face = feed[(...,) + (None,) * (len(self.shape) - 1)]
        speed = abs(self.velocity_um_s)
        if speed and dt:
            xaxis = mobile.ndim - 1
            low = [slice(None)] * mobile.ndim
            high = [slice(None)] * mobile.ndim
            low[xaxis] = 0
            high[xaxis] = -1
            low, high = tuple(low), tuple(high)
            if self.velocity_um_s > 0:
                # Positive-x upwind fluxes between cells.
                left = [slice(None)] * mobile.ndim
                right = [slice(None)] * mobile.ndim
                left[xaxis] = slice(None, -1)
                right[xaxis] = slice(1, None)
                left, right = tuple(left), tuple(right)
                transfer = (speed * dt / self.dx_um * before[left])
                delta[left] -= transfer
                delta[right] += transfer
                incoming[:, :] = feed * speed * dt / self.dx_um * face_count
                outgoing[:, :] = before[high].sum(axis=tuple(range(2, before[high].ndim))) * speed * dt / self.dx_um
                delta[low] += feed_face * speed * dt / self.dx_um
                delta[high] -= before[high] * speed * dt / self.dx_um
            else:
                left = [slice(None)] * mobile.ndim
                right = [slice(None)] * mobile.ndim
                left[xaxis] = slice(None, -1)
                right[xaxis] = slice(1, None)
                left, right = tuple(left), tuple(right)
                transfer = speed * dt / self.dx_um * before[right]
                delta[left] += transfer
                delta[right] -= transfer
                incoming[:, :] = feed * speed * dt / self.dx_um * face_count
                outgoing[:, :] = before[low].sum(axis=tuple(range(2, before[low].ndim))) * speed * dt / self.dx_um
                delta[high] += feed_face * speed * dt / self.dx_um
                delta[low] -= before[low] * speed * dt / self.dx_um

        mobile += delta
        # Convert the concentration-volume boundary transfer to amol.
        factor = self.cell_volume_um3 * 1e-3
        return incoming * factor, outgoing * factor

    def _face_cell_count(self):
        """Number of cells tiled across an x-normal boundary face."""
        return int(np.prod(self.shape[:-1]))
