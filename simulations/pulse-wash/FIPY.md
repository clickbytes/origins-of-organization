# FiPy transport backend

`simulations/fipy_backend.py` implements the pulse-wash `Transport` interface
using FiPy `Grid2D` and `Grid3D` meshes and assembled PDE operators.
Concentration arrays use `(species, label, y, x)` in 2D and
`(species, label, z, y, x)` in 3D. Species and labels each have size two; the
caller can use those slots for A/P and old/fresh as appropriate.

The scalar velocity is along x. During construction, the backend assembles
FiPy `DiffusionTerm` and a selectable `UpwindConvectionTerm` or
`CentralDifferenceConvectionTerm` on a transient equation, then extracts
their sparse CSR spatial matrices once. Both schemes use the same explicit
stepper, conservative boundary ledger, and two-point central diffusion.
Central advection is accepted only when the x-cell Péclet number
`abs(v) * dx / D` is below 2. At larger values, it can create negative face
weights and nonphysical concentrations. The convection `FaceVariable` is
zero on exterior faces, so external transfers are kept out of the PDE
matrices.

At an inflow face, the step uses the matching feed concentration; at an
outflow face, it uses the adjacent cell concentration. Each measured transfer
both updates the field and contributes to the returned amol amount, so the
ledger matches the numerical boundary flux. Diffusion is zero through all
exterior faces. Reversing velocity swaps the inlet and outlet faces.

FiPy geometry is in µm. For 2D, its integrated PDE operator, face areas and
cell volumes are multiplied by `depth_um`, making the simulation a
depth-uniform slab. 3D geometry uses the mesh's native volumes and areas. The
`step()` method modifies the float64 mobile array in place and returns
`(in_amol, out_amol)`, each indexed by species and label. Amounts use
`0.001 amol / (µM µm³)`.

The grid can use different cell counts along x, y and z. Its cell widths must
be passed in array-axis order `(dy, dx)` or `(dz, dy, dx)`. The scenario runner
chooses the explicit time step from advection and diffusion rates on each
axis. The mesh and sparse operators are built once and reused across steps.
`simulations/test_fipy_backend.py` checks hand-calculated mixed-cell,
multi-cell advection in both directions, and diffusion across y and z faces.

The implementation currently reads FiPy's private `Mesh._faceAreas` geometry
and uses `Term._prepareLinearSystem()` plus the solver's matrix wrapper to
recover the sparse operator. It has been exercised with FiPy 4.0.3; changing
FiPy versions should rerun the standalone checks because those internal
interfaces may change.
