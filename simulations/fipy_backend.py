"""Finite-volume transport implemented with FiPy mesh geometry.

Concentrations are in µM and lengths and times in µm and seconds.  Fields use
the public pulse-wash layout ``(species, label, *shape)``.
"""

from __future__ import annotations

import numpy as np
from fipy import (
    CellVariable,
    CentralDifferenceConvectionTerm,
    DiffusionTerm,
    FaceVariable,
    Grid2D,
    Grid3D,
    TransientTerm,
    UpwindConvectionTerm,
)
from fipy.solvers.scipy import LinearLUSolver


class Transport:
    """Explicit upwind advection and two-point central diffusion on a FiPy grid.

    ``shape`` is ``(y, x)`` or ``(z, y, x)``.  The scalar velocity acts along
    x, with positive values flowing toward increasing x. Cell sizes may vary
    by axis. A 2D grid is given the requested physical thickness when
    converting face fluxes and cell contents to amounts.
    """

    def __init__(
        self,
        shape: tuple[int, ...],
        dx_um: float | tuple[float, ...],
        depth_um: float,
        velocity_um_s: float,
        diffusion_um2_s: float,
        advection_scheme: str = "upwind",
    ) -> None:
        self.shape = tuple(int(n) for n in shape)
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
            raise ValueError("dx and depth must be positive; diffusion must be nonnegative")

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
            ny, nx = self.shape
            dy, dx = self.cell_sizes_um
            self.mesh = Grid2D(nx=nx, ny=ny, dx=dx, dy=dy)
            thickness = self.depth_um
        else:
            nz, ny, nx = self.shape
            dz, dy, dx = self.cell_sizes_um
            self.mesh = Grid3D(
                nx=nx,
                ny=ny,
                nz=nz,
                dx=dx,
                dy=dy,
                dz=dz,
            )
            thickness = 1.0

        # Assemble before materializing FiPy's lazy geometry variables. This
        # avoids their evaluation order affecting FiPy's cached gradients.
        self._diffusion_operator = self._assemble_operator(include_diffusion=True)
        self._transport_operator = self._assemble_operator(include_diffusion=False)
        self._operator = (self._transport_operator + self._diffusion_operator).tocsr()
        self._operator.eliminate_zeros()

        # FiPy stores each face as the cell on its negative-normal side and
        # the cell on its positive-normal side. Boundary's missing cell is
        # masked; -1 is convenient for numpy indexing and explicit masks.
        face_cells = np.ma.asarray(self.mesh.faceCellIDs).filled(-1)
        face0 = np.asarray(face_cells[0], dtype=np.intp)
        face1 = np.asarray(face_cells[1], dtype=np.intp)
        boundary_ids = np.flatnonzero(face1 < 0)
        normals = np.asarray(self.mesh.faceNormals, dtype=np.float64)
        face_areas = np.asarray(self.mesh._faceAreas, dtype=np.float64) * thickness
        self.cell_volumes = np.asarray(self.mesh.cellVolumes, dtype=np.float64) * thickness

        # Face-normal x velocity is the signed volumetric velocity per area.
        # FiPy mesh coordinate order starts with x, including in 2D and 3D.
        normal_velocity = self.velocity_um_s * normals[0]
        self.inflow_ids = boundary_ids[normal_velocity[boundary_ids] < 0]
        self.outflow_ids = boundary_ids[normal_velocity[boundary_ids] > 0]
        self.inflow_cells = face0[self.inflow_ids]
        self.outflow_cells = face0[self.outflow_ids]
        self.inflow_rates = -normal_velocity[self.inflow_ids] * face_areas[self.inflow_ids]
        self.outflow_rates = normal_velocity[self.outflow_ids] * face_areas[self.outflow_ids]

    def _assemble_operator(self, *, include_diffusion: bool):
        """Return FiPy's spatial operator in integrated cell-flux form."""
        from scipy.sparse import csr_matrix, diags

        if (include_diffusion and self.diffusion_um2_s == 0) or (
            not include_diffusion and self.velocity_um_s == 0
        ):
            return csr_matrix((self.mesh.numberOfCells, self.mesh.numberOfCells))

        var = CellVariable(
            mesh=self.mesh, value=np.arange(self.mesh.numberOfCells, dtype=np.float64) + 1.0
        )
        if include_diffusion:
            equation = TransientTerm(var=var) == DiffusionTerm(
                coeff=self.diffusion_um2_s, var=var
            )
            boundary_conditions = ()
        else:
            velocity = (self.velocity_um_s,) + (0.0,) * (len(self.shape) - 1)
            face_velocity = FaceVariable(mesh=self.mesh, rank=1, value=velocity)
            face_velocity.setValue(0.0, where=self.mesh.exteriorFaces)
            convection_term = (CentralDifferenceConvectionTerm if self.advection_scheme == "centered"
                               else UpwindConvectionTerm)
            equation = TransientTerm(var=var) == -convection_term(coeff=face_velocity, var=var)
            boundary_conditions = ()

        solver = equation._prepareLinearSystem(
            var=var,
            solver=LinearLUSolver(),
            boundaryConditions=boundary_conditions,
            dt=1.0,
        )
        matrix = solver.matrix.matrix.tocsr()
        # With dt=1, assembled equation is M - A. FiPy cell-volume weights
        # are the diagonal transient matrix; subtracting recovers A. FiPy's
        # 2D mesh is an area mesh, so scale its integrated operator by slab
        # thickness together with the cell volume used during application.
        mass = diags(np.asarray(self.mesh.cellVolumes, dtype=np.float64), format="csr")
        operator = (mass - matrix).tocsr() * (
            self.depth_um if len(self.shape) == 2 else 1.0
        )
        operator.eliminate_zeros()
        return operator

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
        inflow = np.zeros(4, dtype=np.float64)
        outflow = np.zeros(4, dtype=np.float64)

        # The sparse FiPy matrices contain integrated interior fluxes.
        delta = np.asarray(self._operator.dot(fields.T).T, dtype=np.float64)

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
