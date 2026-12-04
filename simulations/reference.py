"""Explicit finite-volume transport reference for labelled concentrations."""

import numpy as np


class Transport:
    """Advect along x and diffuse isotropically on a rectangular cell grid.

    ``mobile`` stores species, label, then spatial axes. Its first two axes
    have length two (A/P and old/fresh). In two dimensions ``depth_um`` is
    the physical thickness represented by each cell.
    """

    def __init__(self, shape, dx_um, depth_um, velocity_um_s, diffusion_um2_s,
                 advection_scheme="upwind"):
        self.shape = tuple(shape)
        if len(self.shape) not in (2, 3) or any(n < 1 for n in self.shape):
            raise ValueError("shape must be (y, x) or (z, y, x), with positive sizes")
        if np.isscalar(dx_um):
            cell_sizes = (float(dx_um),) * len(self.shape)
        else:
            cell_sizes = tuple(float(size) for size in dx_um)
        if (len(cell_sizes) != len(self.shape)
                or any(not np.isfinite(size) or size <= 0 for size in cell_sizes)
                or not np.isfinite(depth_um) or depth_um <= 0
                or not np.isfinite(diffusion_um2_s) or diffusion_um2_s < 0):
            raise ValueError("cell size and depth must be positive; diffusion nonnegative")
        self.cell_sizes_um = cell_sizes
        self.dx_um = cell_sizes[-1]
        self.depth_um = float(depth_um)
        self.velocity_um_s = float(velocity_um_s)
        self.diffusion_um2_s = float(diffusion_um2_s)
        if advection_scheme not in ("upwind", "centered"):
            raise ValueError("advection_scheme must be upwind or centered")
        if self.diffusion_um2_s:
            peclet = abs(self.velocity_um_s) * self.dx_um / self.diffusion_um2_s
        else:
            peclet = 0.0 if self.velocity_um_s == 0 else np.inf
        if advection_scheme == "centered" and peclet >= 2:
            raise ValueError("centered advection requires cell Peclet number below 2")
        self.advection_scheme = advection_scheme
        if len(self.shape) == 2:
            self.cell_volume_um3 = float(np.prod(cell_sizes)) * self.depth_um
        else:
            self.cell_volume_um3 = float(np.prod(cell_sizes))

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
        for axis, cell_size in zip(range(2, mobile.ndim), self.cell_sizes_um):
            left = [slice(None)] * mobile.ndim
            right = [slice(None)] * mobile.ndim
            left[axis] = slice(None, -1)
            right[axis] = slice(1, None)
            left, right = tuple(left), tuple(right)
            transfer = (self.diffusion_um2_s * dt / cell_size ** 2
                        * (before[left] - before[right]))
            delta[left] -= transfer
            delta[right] += transfer

        # Amount crossing one x-normal face, in concentration × cell-volume units.
        # Apply these same transfers to the edge cells and to the external ledger.
        low, high = (0, -1) if self.velocity_um_s >= 0 else (-1, 0)
        courant = abs(self.velocity_um_s) * dt / self.dx_um
        if self.advection_scheme == "centered":
            face_value = (before[..., :-1] + before[..., 1:]) / 2
        else:
            face_value = before[..., :-1] if self.velocity_um_s >= 0 else before[..., 1:]
        internal = self.velocity_um_s * dt / self.dx_um * face_value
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
