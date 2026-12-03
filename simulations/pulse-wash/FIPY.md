# FiPy transport backend

`simulations/fipy_backend.py` implements the pulse-wash `Transport` interface
using FiPy's `Grid2D` and `Grid3D` mesh topology and geometry. Concentration
arrays use `(species, label, y, x)` in 2D and `(species, label, z, y, x)` in
3D. Species and labels each have size two; the caller can use those slots for
A/P and old/fresh as appropriate.

The scalar velocity is along x. On every interior face the implementation
uses the FiPy face normal to select the upwind cell, then adds a two-point
central diffusive flux computed from the adjacent cell concentrations and
FiPy's cell-centre distance. The integrated face flux is applied with opposite
signs to its two cells. Exterior faces have no diffusive term. At an inflow
face the flux uses the corresponding feed concentration; at an outflow face
it uses the adjacent cell concentration. Reversing the velocity automatically
reverses the inlet and outlet faces.

FiPy geometry is in µm. For 2D, face areas and cell volumes are multiplied by
`depth_um`, making the simulation a depth-uniform slab. 3D geometry uses the
mesh's native volumes and areas. Boundary fluxes are accumulated from the same
upwind numerical flux used in the cell update and converted to amol with
`0.001 amol / (µM µm³)`. The `step()` method modifies the float64 mobile array
in place and returns `(in_amol, out_amol)`, each indexed by species and label.

The scheme is explicit. Choose `dt` to satisfy the combined advection and
diffusion stability limits for the grid spacing. It does not impose a time
step limit or clip negative concentrations, so the caller is responsible for
stable inputs. The mesh and face stencils are built once and reused across
steps.
