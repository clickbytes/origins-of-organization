# Fresh challenge analysis interface

`analysis.fresh_challenge` wraps the shared-site solver in `simulations.surface`. The synthetic fixture follows the frozen C-0009 protocol. Numerical values in that branch are synthetic assumptions and do not establish an empirical effect or assay tolerance.

## Commands

```sh
python3 -m analysis.fresh_challenge validate --data DATA.json --protocol PROTOCOL.json --role calibration
python3 -m analysis.fresh_challenge validate --data DATA.json --protocol PROTOCOL.json --role test
python3 -m analysis.fresh_challenge controls --protocol data/fresh_challenge/synthetic-protocol.json --out NEW_DIRECTORY
python3 -m analysis.fresh_challenge lock --calibration CALIBRATION.json --protocol PROTOCOL.json --out NEW_DIRECTORY
python3 -m analysis.fresh_challenge score --locked NEW_DIRECTORY/lock.json --test SEALED_TEST.json --out NEW_DIRECTORY
python3 -m analysis.fresh_challenge design --protocol data/fresh_challenge/synthetic-protocol.json --out NEW_DIRECTORY
```

Every output directory must be new. JSON inputs require UTF-8 and LF; writers preserve those conventions and refuse overwrite. `lock` receives calibration data and a protocol containing all response-free test covariates and the expected SHA-256 of the sealed test file. It writes the calibration input, protocol, every grid point, lock and hash sidecar. It does not open test responses. `score` verifies the lock sidecar, copied-input hashes, protocol-pinned test hash, covariates and full expected unit denominator before reading outcomes. It uses only locked predictions and cannot refit parameters.

The protocol uses exact numeric quantities with `{value, unit, origin, provenance_id}` objects. Every reference must resolve to a provenance item with an origin and locator. Missing values are null and are never interpreted as zero. Supported measurement units are `um3`, `um3/s`, `uM`, `s`, `amol`, and `fraction`. Each preparation has one record per independent group; technical reads are nested, must have unique IDs at the same required endpoint, and are averaged within a preparation before dose normalization. Censored required outcomes prevent a complete score. Unsupported or incomplete data are rejected rather than reduced to a favorable subset.

Empirical protocols must declare eligibility, the parameter provenance, sourced ranges for any varied existing parameter, the calibration history/unit set, and any measurement-derived thresholds. Ranges contain at most five parameters with low/mid/high values; geometric midpoints apply to positive ranges and arithmetic midpoints when a range includes zero. A missing threshold permits an MAE report but no pass/fail verdict. The grid is finite: its compatible forecast spread is sensitivity over tested vectors, not a continuous bound or confidence interval.

## Controls and design

`controls` records the three histories at requested maximum steps 0.01 and 0.005 s, actual interval steps, elapsed and CPU time, output sizes, independent phase-dose integrals, per-label inventory balances, restart inventory and future-effluent increments, identical-state/history-name control, exact phase-boundary sampling, no-association and zero-capacity controls, closed equilibrium, and the archived C-0009 replay. All three pairwise retention contrasts must exceed ten times the largest baseline step-halving change to pass the baseline resolution gate. The tolerances are numerical controls only.

`design` runs the fixed local one-factor-at-a-time sensitivity design for capacity and the four existing rates, with multipliers 0.5, 1, and 2, all other inputs fixed to C-0009. It records coarse/fine actual steps and pairwise contrasts for each point and ranks parameters by maximum absolute retention change. A near-zero contrast at an OFAT point is reported as unresolved at that numerical resolution, not as solver failure. The 7200 CPU-second exploration budget is checked before and after each solve; a running solve is not preempted. Reaching it yields an explicitly incomplete archive with completed points preserved and no sensitivity ranking. A finite local design does not establish monotonicity or empirical identifiability.

The synthetic record stores the pre-challenge state computed at absolute preparation time 15 s, then challenges and washes for 15 s to the absolute 30 s readout. Thus the readout is 30 s from preparation, 15 s after challenge begins, and 13 s after the 2 s fresh pulse ends. These time origins are kept explicit. A measured empirical pre-state is the initial state for its prediction; it must not be replaced with a model-generated preparation history.

Example replay tests and controls:

```sh
python3 -m unittest tests.test_fresh_challenge tests.test_fresh_challenge_fit -v
python3 -m analysis.fresh_challenge controls --protocol data/fresh_challenge/synthetic-protocol.json --out NEW_DIRECTORY
```

The default `design` command runs a fresh controls pilot first. Optional `--pilot PILOT_DIRECTORY` reuses a passing pilot only when its input, source and artifact hashes match. The project requires independent review before the first full sweep; the replay script reruns the accepted controls.
