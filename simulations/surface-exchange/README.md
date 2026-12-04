# Finite shared-site surface model

For the empirical 0.3 old-label exchange comparison, run from a clean checkout with Python 3, venv and package-index access into a **new** directory:

```sh
bash simulations/surface-exchange/replay.sh /tmp/surface-exchange-replay
```

This installs pinned NumPy in an isolated temporary environment, runs the surface controls, verifies the calibration bytes against the committed numerical lock, and reproduces the conditional old-label ledger, forecast, held-out comparison, score and [scale-labelled SVG](../../analysis/results/surface-exchange/comparison.svg). The original numerical score and the scientific extraction qualification appear together in `score.json`. The original lock is [here](../../analysis/results/surface-forecast/forecast.json), and [I-0003](../../iterations/I-0003.md) explains the access chronology and limits.

Run the illustrative synthetic scenario from the repository root:

```sh
python3 -m simulations.surface simulations/surface-exchange/scenario.json --out /tmp/surface-run
```

The core model is a well-mixed chamber of volume `volume_um3` with flow `flow_um3_s` and a single shared wall-site pool of capacity `capacity_uM`. Bulk concentrations and wall occupancy are expressed in µM and the chamber volume gives their concentration-equivalent amol. Each label also has an effluent counter in amol. One µM·µm³ is 0.001 amol. `old_A` and `fresh_A` use A kinetics; `old_B` uses B kinetics. Association constants `kon_*_uM_inv_s` have units µM⁻¹ s⁻¹, and dissociation constants `koff_*_s` have units s⁻¹. Competitive binding is `kon_species * bulk_label * free_sites`, and desorption is `koff_species * wall_label`.

`initial_uM` and `initial_wall_uM` define the complete state at time zero. They can encode a matched pre-challenge state after different earlier histories; this model then predicts only the response from that state onward. Phase entries give all three inlet concentrations until their listed end time. The scheduler cuts at every phase end and observation, and records the actual interval step count and size. Reduce `max_dt_s` to check numerical convergence.

Each `ledger.csv` row reports one label's initial material, inflow, bulk amount, wall amount and effluent. The residual is initial + inflow − bulk − wall − effluent. `wall_fraction_of_initial` is supplied when an initially loaded wall label is present, for example old-A excess normalized at the challenge start. `delivered_dose_amol` and `wall_fraction_of_dose` provide the fresh-A wall/dose observable at each readout; the model does not prescribe an instrument transform. `manifest.json` stores the scenario hash, commit, Python/NumPy versions, seed (`null` for deterministic integration), actual steps and maximum absolute balance residual.

`ideal_replacement(times_s, koff_A_s, initial_old_wall_amol)` returns the exact geometry-free old-A wall amount, cumulative immediate effluent, and normalized wall ratio for each time. The ratio is `exp(-koff_A_s * t)`, the limit with old-A bulk held at zero and no rebinding or direct displacement; it does not infer a chamber geometry from an exchange experiment. In a finite flowing chamber, old A can desorb into bulk and rebind; the full ledger represents that separately. A fitted `koff_A` in an idealized interpretation is an effective timescale unless independent measurements establish a material desorption constant.

The example numbers are synthetic controls, not empirical inputs or fitted parameters. Instrument calibration and comparison with held-out data belong in a separate protocol and analysis.
