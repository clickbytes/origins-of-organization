# Analysis guide

How a reader reproduces each number. Every calculation the records or the manuscript quote has a row here: the claim, the script, its inputs, the command and what a run verifies. For a new or revised calculation, update its row in the same change.

## Rules for a calculation

- **Every random computation takes an explicit seed**, written in the script and in the iteration's method.
- **A table is written by its script and never typed.** A test regenerates it and compares it with the saved file; where a second implementation can check the result, it checks the newly generated table, not the saved one.
- **A figure that displays data is generated from the data**, not drawn.
- **An input records where it came from**: its source, its version or access date, and a checksum. Inputs that are not committed are listed in [`data/inputs.tsv`](../data/inputs.tsv).
- **A number is quoted with its denominator, its unit and its date.** A number with a time in it names what the time was.
- **Examples and self-tests are labelled as such**, and a missing input is named, not worked around.

## Guide

One table row per calculation, with these columns: the claim, the script, its inputs, the command, and what a run verifies.


## Simulations

A simulation lives in `simulations/<model>/` with a README that states the question it answers, its parameters, the command and the check. Report what the model shows and how sensitive that is to its parameters separately from empirical support: a simulation changes the status of no observation.

| Claim | Script and inputs | Reproduce | Check |
| --- | --- | --- | --- |
| [C-0001](../claims/C-0001.md) | [Reference sweep](../simulations/reaction-diffusion/benchmark.py), deterministic synthetic inputs from I-0001 | `python3 simulations/reaction-diffusion/benchmark.py` | `python3 research.py check C-0001` regenerates the 15 rows, compares the saved CSV and tests refinement, conservation, projection and ordering. |
| [C-0008](../claims/C-0008.md), independent solver check in I-0001 | [FiPy profile](../simulations/reaction-diffusion/depth_profile.py), same depth profiles, half-step and saved 3D means | [Environment and command](../simulations/reaction-diffusion/README.md) | In that environment, `python3 research.py check C-0008` recomputes all six rows, compares the archived table, and checks the fine-grid criterion and coarse-grid discrepancies. |
| [C-0002](../claims/C-0002.md) | [Chamber analysis](chamber_profiles.py), pinned [Matreux workbook](../data/matreux/README.md) | `python3 analysis/chamber_profiles.py` | `python3 research.py check C-0002` checks the input digest, reproduces the per-cell CSV and compares mean absolute errors. The same test checks the exploratory rankings using the two interior fractions per solute. |
| [C-0004](../claims/C-0004.md), [T-0003](../tasks/T-0003.md) research replay | [Verification driver](../simulations/verify.py), [synthetic scenario](../simulations/pulse-wash/scenario.json), fixed [protocol](../simulations/pulse-wash/PROTOCOL.md) | [One-command replay](../simulations/pulse-wash/README.md) or `python research.py check C-0004` in its environment | Recompute the [measurement table](results/pulse-wash.csv), test both backends and render saved fields. |
| [C-0005](../claims/C-0005.md), [I-0003](../iterations/I-0003.md) original old-label exchange forecast and score | [Forecast/replay script](surface_exchange.py), [calibration](../data/frantz_fig4_calibration.csv), [locked forecast](results/surface-forecast/forecast.json), [heldout extraction](../data/frantz_fig4_heldout_24h.csv) | From a clean checkout: `bash simulations/surface-exchange/replay.sh NEW_DIRECTORY` (isolated pinned NumPy and surface controls); with dependencies installed, `python3 -m analysis.surface_exchange replay --locked analysis/results/surface-forecast/forecast.json --test data/frantz_fig4_heldout_24h.csv --out NEW_DIRECTORY` | Verify both input hashes against the lock/score, reconstruct original model and 12-hour reference MAEs, the conditional old-A ledger, four-time comparison and SVG. [Committed score](results/surface-exchange/score.json) separates the numerical verdict from the scientific decision after the extraction audit. |
| [I-0003](../iterations/I-0003.md) post-lock extraction sensitivity | [Coordinate script](surface_exchange_sensitivity.py), [pixel anchors and extraction limits](../data/frantz_fig4_coordinate_audit.md), original calibration and heldout CSV | `python3 -m analysis.surface_exchange_sensitivity` | Regenerate [sensitivity cases](results/surface-sensitivity.csv) without changing the original forecast, original score or source-data files. Cases are post hoc and conditional on the committed test extraction. |
| [I-0003](../iterations/I-0003.md) calibration lock | [Surface-exchange forecast](surface_exchange.py), calibration-only [Frantz Fig. 4 extraction](../data/frantz_fig4_calibration.csv) | `python3 -m analysis.surface_exchange lock --out analysis/results/surface-forecast` | Fits one beta from 12 points at three calibration ages, writes four locked forecast values plus the 12-hour trace baseline and a conditional ideal-replacement amount ledger; records input digest and actual numerical controls. This command does not read the held-out age. |
| [C-0007](../claims/C-0007.md), shared-site restart and equal-kinetics order controls | [Finite-site model](../simulations/surface.py) and [three-label scenarios in the tests](../simulations/test_surface.py) | In the [surface environment](../simulations/surface-exchange/README.md), `python3 research.py check C-0007` | Compare each label after restart and the fresh wall amount after reversing the two preparation pulses. |
| [C-0009](../claims/C-0009.md), synthetic contact-order response | [Order challenge](../simulations/surface-exchange/order_challenge.py) and its [test](../simulations/test_surface.py) | `python3 research.py check C-0009` in the NumPy environment | Reproduce all six order and step-halving rows and compare them with the committed result. |
| [C-0010](../claims/C-0010.md), pulse-wash mesh and advection resolution | [Anisotropic solver](../simulations/run.py), [sweep driver](../simulations/pulse-wash/resolution.py), and [continuum reference](../analysis/results/continuum-pulse-wash.csv) | In the [pinned pulse-wash environment](../simulations/pulse-wash/README.md), run `python3 research.py check C-0010` | Reproduce all 22 configurations and compare them with the committed table. Regenerate the reference with `python3 simulations/pulse-wash/resolution-reference/continuum.py NEW_CSV`, using the pinned `mpmath` dependency in `simulations/pulse-wash/resolution-reference/requirements.txt`. |

[Depth comparison figure](results/depth-comparison.svg) uses the prescribed cosine profiles and the finest-grid rows from the reference and FiPy CSV files. Run `python3 analysis/plot_depth.py` with Matplotlib 3.10 and NumPy 2.2 to regenerate the SVG.

## Retrospective Figure 4 source audit (I-0005)

[C-0011](../claims/C-0011.md) is reproduced from the pinned [source/annotation package](../data/frantz_fig4_audit/protocol.md). Each output directory must be new:

```sh
python3 -m analysis.frantz_fig4_audit map --reading data/frantz_fig4_audit/reconciliation/accepted-annotations.json --out NEW_MAPPING
python3 -m analysis.frantz_fig4_audit score --curves NEW_MAPPING/accepted.csv --locked analysis/results/surface-forecast/forecast.json --out NEW_SCORE
python3 -m analysis.frantz_fig4_report --mapping NEW_MAPPING --locked analysis/results/surface-forecast/forecast.json --out NEW_DIAGNOSTICS
python3 -m unittest tests.test_frantz_fig4_audit tests.test_frantz_fig4_replay -v
```

The replay compares accepted and mapped CSVs, score CSV and semantic JSON fields, historical comparison, SVG and limits; it verifies every protected historical SHA-256. Synthetic tests exercise inverted axes, uncertain coordinates, missing endpoints, prohibited extrapolation, mandatory adjacency and threshold strictness. The original `lock/replay` interface is unchanged. Seven finite intervals and nine explicit gaps produce `incomplete_source`, not a changed four-time denominator. The old-reading diagnostic checks both ±0.05 h and ±0.04 plotted log units; direct marker-region comparisons are separate from interpolation comparisons. No random seed is used. Reading uncertainty is not experimental variability, and no logarithm base is inferred.

## Fresh-A challenge and conditional sensitivity (I-0006)

[Protocol](../data/fresh_challenge/protocol.md), [qualification](../data/fresh_challenge/qualification/selection.md),
[interface](../docs/FRESH_CHALLENGE_INTERFACE.md) and [measurement design](../docs/MEASUREMENT_PLAN_06.md).
No eligible empirical dataset was established in the bounded search. The JSON calibration/test fixtures are explicitly synthetic interface tests, not an unused material experiment.

From a clean checkout, run the accepted controls and conditional sensitivity in a new pinned environment:

```sh
bash simulations/surface-exchange/replay-fresh.sh NEW_DIRECTORY
```

Or with NumPy 2.2.4 installed:

```sh
python3 -m analysis.fresh_challenge controls --protocol data/fresh_challenge/synthetic-protocol.json --out NEW_CONTROLS
python3 -m analysis.fresh_challenge design --protocol data/fresh_challenge/synthetic-protocol.json --pilot NEW_CONTROLS --out NEW_DESIGN
python3 -m unittest tests.test_fresh_challenge tests.test_fresh_challenge_fit tests.test_fresh_challenge_replay -v
```

[C-0012](../claims/C-0012.md) records the identical-state control and [C-0013](../claims/C-0013.md) the conditional sensitivity ranking; its fresh wall amount is divided by the actual 0.02 amol synthetic dose. The final [results](results/fresh-challenge-0.6/) retain all run scenarios, per-label ledgers, actual intervals, pilot gates, the finite OFAT table and its ranking. The [result report](../docs/FRESH_CHALLENGE_RESULT_06.md) supplies scope and interpretation. Replay compares scientific values separately from newly measured runtime metadata and also checks raw UTF-8/LF output bytes. Repeated multiplier-one rows are repeated baselines, not independent observations. Runtime and artifact sizes describe the recorded machine/run, not performance guarantees.

The first failed sweep is retained in [its own package](results/fresh-challenge-0.6-first-failure/), including the exact serialization failure and raw computed cases. The fix converts a NumPy comparison to a JSON Boolean; it changes no scientific criterion. The [control acceptance](../data/fresh_challenge/control-acceptance.md) records independent replays before either attempted full sweep. Budget enforcement checks CPU before and after each solve; a running solve is not preempted. Incomplete explorations preserve completed points and issue no full ranking or predictive lock.

The future-data interface also supports `validate --data DATA --protocol PROTOCOL`, `lock --calibration DATA --protocol PROTOCOL --out NEW_DIRECTORY`, and `score --locked LOCK_DIRECTORY/lock.json --test DATA --out NEW_DIRECTORY`, all under `python3 -m analysis.fresh_challenge`. Calibration/test independent groups cannot overlap, complete response-free covariates and input hashes are frozen, technical reads are averaged within preparations, and the baseline gives equal weights to histories and then preparations. No measurement threshold is inferred from synthetic numerical tolerances. Empirical eligibility, sourced parameter ranges and measured pre-challenge state are required before empirical calibration.

The independent arithmetic tables and summary are reproduced from the archived raw ledgers with `python3 -m analysis.fresh_challenge_audit --results analysis/results/fresh-challenge-0.6 --out NEW_AUDIT`. The writer specifies LF CSV record separators; the replay test compares all three audit artifacts byte-for-byte without newline normalization. The initial ad hoc audit CSV writer emitted CRLF in the working tree; this permanent writer fixes that output path and reproduces the repository's LF artifacts.

## Novelty consolidation (I-0007)

No script and no number. The queries, hits and their reading levels are in [data/novelty_search/search-log.md](../data/novelty_search/search-log.md); the values follow the rule fixed in [I-0007](../iterations/I-0007.md).
