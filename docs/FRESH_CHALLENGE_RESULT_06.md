# Fresh-A synthetic design execution, 4 December 2026

The accepted synthetic controls passed, but the first OFAT attempt stopped at a checkpoint serialization error. The design is **incomplete**: no sensitivity ranking or complete contrast matrix is available from this attempt. This is an implementation failure, not a measured negative or an empirical test of Q-0004.

Source pin: `11f5596c7be5234f33663e60f12ae1826c1b1e57`. Python 3.13.5, NumPy 2.2.4; deterministic, seed null. Protocol SHA-256: `e379647bf25ab602df10d39465c1ff80e2931eb645db7b5c650de6877f1af551`. The working tree contained coordinator-owned record edits; the three implementation hashes match the accepted pilot. No code, historical outputs, records or tests were edited by this analysis pass.

Commands executed on 2026-12-04 from `/tmp/origins-plan`:

```sh
/tmp/origins-control-venv/bin/python -m analysis.fresh_challenge controls --protocol data/fresh_challenge/synthetic-protocol.json --out analysis/results/fresh-challenge-0.6-first-failure/controls
/tmp/origins-control-venv/bin/python -m analysis.fresh_challenge design --protocol data/fresh_challenge/synthetic-protocol.json --pilot analysis/results/fresh-challenge-0.6-first-failure/controls --out analysis/results/fresh-challenge-0.6-first-failure/design
/tmp/origins-control-venv/bin/python research.py check C-0007
/tmp/origins-control-venv/bin/python research.py check C-0009
```

The controls command passed in 4.750976608 CPU s and 3.677580347 elapsed s. Its manifest records 52,750 bytes of hashed output excluding the manifest, actual 0.01/0.005 s intervals (3,000/6,000 steps per history) ending at 5, 10, 15, 17 and 30 s, restart errors and identical-state results. C-0007 and C-0009 replay checks separately passed. [Control manifest](../analysis/results/fresh-challenge-0.6-first-failure/controls/manifest.json).

The design command exited with `TypeError: Object of type bool is not JSON serializable` at `analysis/fresh_challenge.py:701`, through checkpoint serialization at lines 634 and 410. Six raw solver files and the preceding checkpoint remain untouched. That checkpoint has three retention rows, zero completed vectors and no contrasts. Its `incomplete: false` flag was written before the crash and must not be interpreted as completion. There is no final design manifest or ranking. [Failure record and hashes](../analysis/results/fresh-challenge-0.6-first-failure/failure.json); [last checkpoint](../analysis/results/fresh-challenge-0.6-first-failure/design/ofat-progress.json).

The preserved design files total 59,427 bytes. Completed-row solve totals are 2.165372240 CPU s and 1.133425673 elapsed s; total process times are unavailable because the exception prevented the final manifest. Independently summing initial + input − bulk − wall − effluent over every saved label and time in the six raw runs gives maximum absolute residual 1.602884492e-15 amol, below 2e-10 amol. Passing these balances does not complete the design. The 7,200 CPU s budget was not the observed cause of termination; budget enforcement remains checkpoint based rather than preemptive.

A repaired implementation must pass its independent gate and rerun into a new output directory, retaining this failure. Only a complete 45-row, 15-labelled-vector design (11 unique vectors, baseline repeated five times) can support the frozen conditional sensitivity ranking. Perturbations apply throughout preparation, challenge and wash: any eventual rank describes full-history synthetic sensitivity, not empirical uncertainty or identifiability.

For a predicted pairwise fractional separation Δ, allocate εnum at least the sum of that pair's observed step-halving changes, then require conservative measurement bounds `u_A + u_B < Δ − εnum`, or equal bounds `u < (Δ − εnum)/2` when Δ exceeds εnum. Step halving is numerical sensitivity, not a rigorous bound. Synthetic separations do not set a material assay threshold, power or replicate count.

No empirical dataset was eligible, and synthetic lock/score fixtures are only interface tests. Q-0004, Q-0005, Q-0006 and T-0006, T-0007, T-0008 remain open. Prioritize T-0007: measured pre-challenge wall and bulk inventories with matched, measured fresh doses and the prescribed histories. The experiment must also measure post-wash fresh wall amount and effluent, and document label kinetics, uncertainty and independent preparations. T-0008's age-by-flow measurements remain needed to distinguish transport/rebinding from age-dependent release. No claim about physical material follows from this partial calculation.
