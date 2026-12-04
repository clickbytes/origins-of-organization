# Replay the labelled chamber

A researcher specifies one inlet history. The reference and FiPy adapters use that history to account for each label in substrate, product, uptake and discharged material. [T-0003](../../tasks/T-0003.md) and the [prediction](PROTOCOL.md) specify the observables and thresholds.

From a clean checkout with Git, Bash, Python 3.11–3.13, venv and package-index access, run:

```sh
bash simulations/pulse-wash/replay.sh /tmp/chamber-replay
```

Choose a new output directory for each replay. The command creates an isolated environment, installs the pinned scientific packages, runs controls and the mesh/time comparisons, then renders the open chamber from saved arrays. Elapsed time and disk usage depend on the machine. To run just one scenario with the installed environment:

```sh
/tmp/chamber-replay/venv/bin/python -m simulations.run simulations/pulse-wash/scenario.json --backend reference --out /tmp/one-chamber
/tmp/chamber-replay/venv/bin/python -m simulations.snapshots /tmp/one-chamber --out /tmp/chamber-images
```

## Scenario contract

The [JSON example](scenario.json) is the smallest complete pulse-and-wash experiment. The same file runs with `--backend fipy`. Version 1 accepts a slab with physical depth or a cube, fixed positive-x flow (zero closes the chamber), central diffusion and spatially uniform labelled substrate at initialization and inlet. Set `geometry.dimension` to 3 for the cube, or set `mode` to `mixed` with one cell per axis for the stirred control. Spatial arrays use x as their fastest axis. Existing scenarios use `cells_per_axis` for a uniform mesh. For directional refinement, replace it with `cells_xyz`, for example `[128, 8]` in 2D or `[128, 8, 8]` in 3D. Entries are counts along x, y and z, in that order. The physical x and y extents are `side_um`; the 3D z extent is `depth_um`.

`transport.advection_scheme` optionally selects `upwind` (the default) or `centered`. Centered advection is permitted only below x-cell Péclet number 2. It reduces numerical smearing in the low-Péclet regime and retains the same conservative flow ledger. The solver rejects a centered scheme outside that regime. Use `simulations/pulse-wash/resolution.py` to compare the requested observable against its saved continuum reference before selecting a mesh or scheme.

To reproduce the resolution sweep, install the packages from `requirements.txt`, set `FIPY_SOLVERS=scipy OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`, and run `python3 simulations/pulse-wash/resolution.py NEW_OUTPUT_DIRECTORY` from the repository root. This sweep uses an independent finite-bin continuum reference at the same six times and 32 axial readout bins. Its tolerance illustrates this synthetic readout and must not be transferred to a physical assay without its measurement uncertainty.

Feed concentrations apply from the previous phase end up to the listed `until_s`. An event exactly at a switch contains the full preceding dose. Observations must include zero and the last phase end. The scheduler partitions at the union of switches and observation times and subdivides each interval equally under the requested accuracy step and explicit positivity limit. The `intervals` in the manifest give the actual step counts and durations. For the one-cell comparison use `max_dt_s=0.02`.

All inputs are synthetic. Version 1 supports two optional entries in `processes`:

```json
{"conversion": {"k_s": 0.1}, "uptake": {"vmax_uM_s": 0.1, "km_uM": 0.5}}
```

Each step transports both mobile species, converts a fraction 1−exp(−k dt) of each label's local substrate to mobile product, then transfers dt Vmax S/(Km+S) to an immobile labelled uptake pool. S is the sum of both labels' remaining local substrate. Substrate fractions determine each share. The solver limits dt for explicit uptake. An empty processes object selects pure transport.

## Read the measurements

For every run, `scenario.json` contains the exact input bytes hashed in `manifest.json`. The latter records the revision, environment, grid, actual time steps, seed and maximum stepwise balance errors. Each row of `ledger.csv` is one label at one observation, in amol. Compare initial + inflow with retained substrate + retained product + uptake + outflow. Cumulative converted material equals retained product + discharged product in these scenarios. Adding cumulative conversion to retained product would count material twice. The 10 µm cube initially holds 1 amol old, takes in 1 amol fresh during 10 s and takes in neither label during washing.

`fields.npz` contains time in seconds and concentration in µM for substrate, product and local cumulative uptake, with axes time, label (old then fresh), then y,x or z,y,x. Replot multiple run directories in one snapshots invocation to share the color scale. A middle slice samples one plane. A depth mean averages equal-volume cells. In the earlier [depth experiment](../reaction-diffusion/README.md), initially identical projected concentrations hid opposite alignments of two reactants. Their local overlap changed the amount of product. That case supplies the comparison when interpreting this depth-uniform pulse.

The [FiPy mapping](FIPY.md) describes the external discretization. Both engines assume the same imposed velocity, diffusivity and synthetic reaction laws. Agreement tests numerical implementation for this chamber. Testing a material or organism requires measured inputs and a held-out observation.

## Development regression

On 3 December 2026 the one-cell fixture with a 0.07 s feed switch exposed a FiPy adapter that booked outlet flux after suppressing exterior convection in its matrix, but omitted the corresponding cell debit. At 0.09 s, retained plus discharged fresh material exceeded the 0.0028 amol dose by 0.0000105 amol. The adapter now applies the measured outlet to both the boundary cell and its ledger. Reproduce the regression check with `python -m unittest simulations.test_scenario.ScenarioContract.test_flux_uses_pre_switch_feed_and_hits_each_event` in the replay environment.

## Research replay on 3 December 2026

At revision `3c67359`, the clean Linux replay on CPython 3.13.5 produced 30 runs, 308 passing checks and 12 refinement measurements. The [saved summary](../../analysis/results/pulse-wash.csv) gives units, thresholds and run directories for each measurement. The replay compares regenerated rows with this table, allowing 1e-12 absolute or 1e-9 relative floating-point differences in the recorded metrics. Each scientific gate is evaluated on the unrounded measurements.

The largest stepwise relative label imbalance across the runs was 1.33e-14 or smaller. Maximum stirred-control error was 0.0003682 µM. Across six observation times on the 32-cell meshes, matching backend fields differed by at most 5.56e-16 µM and depth reduction differed by at most 1.00e-15 µM. Refinement changed the spatial prediction appreciably. Averaging the 32-cell field onto the 16-cell grid gave a maximum difference of 0.06422 µM at fixed dt. Halving dt on the 32-cell mesh changed the field by up to 0.00708 µM. Both adapters share the same upwind truncation error. These numbers characterize the prescribed open-chamber transport.

![Coupled FiPy chamber at 10 s showing each label in substrate, product and uptake](../../analysis/results/pulse-wash-at-switch.png)

The image uses the 8³ coupled run at the end of the pulse. Each row has a common scale across the four 2D and 3D coupled runs. Each run's ledger reports the fate of the two 1 amol doses. For example, after 60 s the reference 8² coupled chamber retained 0.435 amol of fresh material in the uptake pool and discharged 0.565 amol of fresh material, including 0.416 amol as product (rounded). The small mobile remainder is recorded in the ledger. For independent reproduction, the run directory is `comparison/coupled-spatial-2d-n08-dt0p050-reference`.
