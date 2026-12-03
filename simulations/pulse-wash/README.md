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

The [JSON example](scenario.json) is the smallest complete pulse-and-wash experiment. The same file runs with `--backend fipy`. Version 1 accepts a square slab with physical depth or a cube, a fixed positive-x flow (zero closes the chamber), central diffusion and spatially uniform labelled substrate at initialization and inlet. Set `geometry.dimension` to 3 for the cube, or set `mode` to `mixed` with one cell per axis for the stirred control. Spatial arrays use x as their fastest axis.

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
