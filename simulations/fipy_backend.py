"""Finite-volume transport implemented with FiPy mesh geometry.

Concentrations are in µM and lengths and times in µm and seconds.  Fields use
the public pulse-wash layout ``(species, label, *shape)``.
"""

from __future__ import annotations

import numpy as np
from fipy import Grid2D, Grid3D


class Transport:
    """Explicit upwind advection and two-point central diffusion on a FiPy grid.

    ``shape`` is ``(y, x)`` or ``(z, y, x)``.  The scalar velocity acts along
    x, with positive values flowing toward increasing x.  A 2D grid is given
    the requested physical thickness when converting face fluxes and cell
    contents to amounts.
    """

    def __init__(
        self,
        shape: tuple[int, ...],
        dx_um: float,
        depth_um: float,
        velocity_um_s: float,
        diffusion_um2_s: float,
    ) -> None:
        self.shape = tuple(int(n) for n in shape)
        if len(self.shape) not in (2, 3) or any(n < 1 for n in self.shape):
            raise ValueError("shape must be (y, x) or (z, y, x), with positive sizes")
        if dx_um <= 0 or depth_um <= 0 or diffusion_um2_s < 0:
            raise ValueError("dx and depth must be positive; diffusion must be nonnegative")

        self.dx_um = float(dx_um)
        self.depth_um = float(depth_um)
        self.velocity_um_s = float(velocity_um_s)
        self.diffusion_um2_s = float(diffusion_um2_s)
        if len(self.shape) == 2:
            ny, nx = self.shape
            self.mesh = Grid2D(nx=nx, ny=ny, dx=dx_um, dy=dx_um)
            thickness = self.depth_um
        else:
            nz, ny, nx = self.shape
            self.mesh = Grid3D(nx=nx, ny=ny, nz=nz, dx=dx_um, dy=dx_um, dz=dx_um)
            thickness = 1.0

        # FiPy stores each face as the cell on its negative-normal side and
        # the cell on its positive-normal side. Boundary's missing cell is
        # masked; -1 is convenient for numpy indexing and explicit masks.
        face_cells = np.ma.asarray(self.mesh.faceCellIDs).filled(-1)
        self.face0 = np.asarray(face_cells[0], dtype=np.intp)
        self.face1 = np.asarray(face_cells[1], dtype=np.intp)
        self.boundary = self.face1 < 0
        self.interior_ids = np.flatnonzero(~self.boundary)
        self.boundary_ids = np.flatnonzero(self.boundary)
        self.normals = np.asarray(self.mesh.faceNormals, dtype=np.float64)
        self.face_areas = np.asarray(self.mesh._faceAreas, dtype=np.float64) * thickness
        self.cell_volumes = np.asarray(self.mesh.cellVolumes, dtype=np.float64) * thickness
        self.face_distances = np.asarray(self.mesh._cellDistances, dtype=np.float64)

        # Face-normal x velocity is the signed volumetric velocity per area.
        # FiPy mesh coordinate order starts with x, including in 2D and 3D.
        self.normal_velocity = self.velocity_um_s * self.normals[0]
        self.inflow_ids = self.boundary_ids[self.normal_velocity[self.boundary_ids] < 0]
        self.outflow_ids = self.boundary_ids[self.normal_velocity[self.boundary_ids] > 0]
        self.inflow_cells = self.face0[self.inflow_ids]
        self.outflow_cells = self.face0[self.outflow_ids]
        self.inflow_rates = -self.normal_velocity[self.inflow_ids] * self.face_areas[self.inflow_ids]
        self.outflow_rates = self.normal_velocity[self.outflow_ids] * self.face_areas[self.outflow_ids]

        # Precompute the interior diffusion conductance and sparse divergence
        # indices. This is the orthogonal-mesh two-point finite-volume stencil.
        self.i0 = self.face0[self.interior_ids]
        self.i1 = self.face1[self.interior_ids]
        self.diffusion_face_gradient_factor = (
            self.diffusion_um2_s / self.face_distances[self.interior_ids]
        )

    def step(self, mobile: np.ndarray, feed: np.ndarray, dt: float) -> np.ndarray:
        """Advance all species and labels, modifying ``mobile`` in place.

        Returns ``(in_amol, out_amol)``, each shaped ``(2, 2)`` with axes
        species and label. Inflow is the prescribed upwind feed at inflow
        faces. Outflow is the local upwind cell concentration at outflow
        faces. Diffusion is zero through every external face.
        """
        mobile = np.asarray(mobile)
        feed = np.asarray(feed, dtype=np.float64)
        if mobile.dtype != np.float64 or mobile.shape != (2, 2, *self.shape):
            raise ValueError(f"mobile must be float64 with shape {(2, 2, *self.shape)}")
        if feed.shape != (2, 2):
            raise ValueError("feed must have shape (2, 2)")
        if dt <= 0:
            raise ValueError("dt must be positive")

        fields = mobile.reshape(4, -1)
        feeds = feed.reshape(4)
        delta = np.zeros_like(fields)
        inflow = np.zeros(4, dtype=np.float64)
        outflow = np.zeros(4, dtype=np.float64)

        # Fluxes are positive in each face's normal direction. For interior
        # faces, select the upwind cell from the sign of velocity dot normal.
        q = self.normal_velocity[self.interior_ids]
        left_upwind = q >= 0
        upwind = np.where(left_upwind[None, :], fields[:, self.i0], fields[:, self.i1])
        advective_flux = q[None, :] * upwind

        # Central diffusive flux on internal faces only; concentration is
        # constant over each cell and the centroid separation is orthogonal.
        if self.diffusion_um2_s:
            diffusive_flux = self.diffusion_face_gradient_factor[None, :] * (
                fields[:, self.i0] - fields[:, self.i1]
            )
        else:
            diffusive_flux = 0.0
        flux = advective_flux + diffusive_flux

        integrated_flux = flux * self.face_areas[self.interior_ids]
        np.add.at(delta, (slice(None), self.i0), -integrated_flux)
        np.add.at(delta, (slice(None), self.i1), integrated_flux)

        if self.inflow_ids.size:
            entering = feeds[:, None] * self.inflow_rates[None, :]
            np.add.at(delta, (slice(None), self.inflow_cells), entering)
            inflow = np.sum(entering, axis=1) * dt * 0.001
        if self.outflow_ids.size:
            leaving = fields[:, self.outflow_cells] * self.outflow_rates[None, :]
            np.add.at(delta, (slice(None), self.outflow_cells), -leaving)
            outflow = np.sum(leaving, axis=1) * dt * 0.001

        fields += dt * delta / self.cell_volumes[None, :]
        return inflow.reshape(2, 2), outflow.reshape(2, 2)
