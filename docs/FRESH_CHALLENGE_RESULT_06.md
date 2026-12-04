# Fresh-A synthetic design execution, 4 December 2026

**Current status: complete synthetic design at repaired pin `3199a7173540e0856e71948ed5f176ebba308ab1`; 45/45 contrasts numerically resolved.** The first attempt below remains part of the execution history. Neither attempt is an empirical material test.

## First attempt, before serialization repair

The accepted synthetic controls passed, but the first OFAT attempt stopped at a checkpoint serialization error. The design is **incomplete**: no sensitivity ranking or complete contrast matrix is available from this attempt. This is an implementation failure, not a measured negative or an empirical test of Q-0004.

Source pin: `11f5596c7be5234f33663e60f12ae1826c1b1e57`. Python 3.13.5, NumPy 2.2.4; deterministic, seed null. Protocol SHA-256: `e379647bf25ab602df10d39465c1ff80e2931eb645db7b5c650de6877f1af551`. The working tree contained coordinator-owned record edits; the three implementation hashes match the accepted pilot. No code, historical outputs, records or tests were edited by this analysis pass.

Commands executed on 2026-12-04 from `/tmp/origins-plan`:

```sh
/tmp/origins-control-venv/bin/python -m analysis.fresh_challenge controls --protocol data/fresh_challenge/synthetic-protocol.json --out analysis/results/fresh-challenge-0.6/controls
/tmp/origins-control-venv/bin/python -m analysis.fresh_challenge design --protocol data/fresh_challenge/synthetic-protocol.json --pilot analysis/results/fresh-challenge-0.6/controls --out analysis/results/fresh-challenge-0.6/design
/tmp/origins-control-venv/bin/python research.py check C-0007
/tmp/origins-control-venv/bin/python research.py check C-0009
```

After failure, the entire first output directory was moved intact to `analysis/results/fresh-challenge-0.6-first-failure/`. The command paths above are the original execution paths; links below point to the preserved archive. The successful rerun created a new `fresh-challenge-0.6/` directory.


The controls command passed in 4.750976608 CPU s and 3.677580347 elapsed s. Its manifest records 52,750 bytes of hashed output excluding the manifest, actual 0.01/0.005 s intervals (3,000/6,000 steps per history) ending at 5, 10, 15, 17 and 30 s, restart errors and identical-state results. C-0007 and C-0009 replay checks separately passed. [Control manifest](../analysis/results/fresh-challenge-0.6-first-failure/controls/manifest.json).

The design command exited with `TypeError: Object of type bool is not JSON serializable` at `analysis/fresh_challenge.py:701`, through checkpoint serialization at lines 634 and 410. Six raw solver files and the preceding checkpoint remain untouched. That checkpoint has three retention rows, zero completed vectors and no contrasts. Its `incomplete: false` flag was written before the crash and must not be interpreted as completion. There is no final design manifest or ranking. [Failure record and hashes](../analysis/results/fresh-challenge-0.6-first-failure/failure.json); [last checkpoint](../analysis/results/fresh-challenge-0.6-first-failure/design/ofat-progress.json).

The preserved design files total 59,427 bytes. Completed-row solve totals are 2.165372240 CPU s and 1.133425673 elapsed s; total process times are unavailable because the exception prevented the final manifest. Independently summing initial + input − bulk − wall − effluent over every saved label and time in the six raw runs gives maximum absolute residual 1.602884492e-15 amol, below 2e-10 amol. Passing these balances does not complete the design. The 7,200 CPU s budget was not the observed cause of termination; budget enforcement remains checkpoint based rather than preemptive.

A repaired implementation must pass its independent gate and rerun into a new output directory, retaining this failure. Only a complete 45-row, 15-labelled-vector design (11 unique vectors, baseline repeated five times) can support the frozen conditional sensitivity ranking. Perturbations apply throughout preparation, challenge and wash: any eventual rank describes full-history synthetic sensitivity, not empirical uncertainty or identifiability.

For a predicted pairwise fractional separation Δ, allocate εnum at least the sum of that pair's observed step-halving changes, then require conservative measurement bounds `u_A + u_B < Δ − εnum`, or equal bounds `u < (Δ − εnum)/2` when Δ exceeds εnum. Step halving is numerical sensitivity, not a rigorous bound. Synthetic separations do not set a material assay threshold, power or replicate count.

No empirical dataset was eligible, and synthetic lock/score fixtures are only interface tests. Q-0004, Q-0005, Q-0006 and T-0006, T-0007, T-0008 remain open. Prioritize T-0007: measured pre-challenge wall and bulk inventories with matched, measured fresh doses and the prescribed histories. The experiment must also measure post-wash fresh wall amount and effluent, and document label kinetics, uncertainty and independent preparations. T-0008's age-by-flow measurements remain needed to distinguish transport/rebinding from age-dependent release. No claim about physical material follows from this partial calculation.

## Completed rerun after independent repair acceptance

On 4 December 2026 the separately accepted pin `3199a7173540e0856e71948ed5f176ebba308ab1` was run with the same two controls/design commands printed above, from `/tmp/origins-plan`, into the newly absent canonical `analysis/results/fresh-challenge-0.6` directory. The original directory had been moved intact to `analysis/results/fresh-challenge-0.6-first-failure`; paths inside its immutable failure record describe their original locations. The repair casts the contrast comparison to a Python Boolean for JSON serialization. It changes no solver, parameter, protocol or numerical criterion. [Independent acceptance addendum](../data/fresh_challenge/control-acceptance.md).

Python 3.13.5, NumPy 2.2.4, Linux, deterministic seed null. Protocol SHA-256 remains `e379647bf25ab602df10d39465c1ff80e2931eb645db7b5c650de6877f1af551`. The controls and design manifests archive exact source hashes. The fresh controls passed in **4.165557554 CPU s, 3.753419358 elapsed s**. Design finished in **17.844348712 CPU s, 16.827476101 elapsed s**, with `complete: true`, `cpu_budget_exceeded: false`. Its 7,200 CPU s limit is checked before and after each solve, without preempting an active solve.

The completed design contains **45 rows, 15 labelled vectors, 11 unique parameter vectors and 90 raw solver runs**. The baseline appears under all five parameter names and is repeated five times; these are deterministic repeats, not independent preparations. Each vector has all three histories and both requested resolutions. The design has 918,023 bytes of manifest-hashed outputs, or 934,705 bytes including its manifest. Controls have 59,205 bytes including their manifest. These byte counts exclude this report and the subsequent independent arithmetic audit files. Every manifest output hash and byte count was checked.

Every fine run actually used 0.005 s and 6,000 steps. Of 45 coarse runs, 39 used 0.01 s and 3,000 steps; the three capacity×2 runs used 0.009259259259 s and 3,240 steps, and the three kon_A×2 runs used 0.007142857143 s and 4,200 steps. All interval boundaries are exactly 5, 10, 15, 17 and 30 s. Total design steps: 270,000 fine plus 139,320 coarse = **409,320**. Thus six comparisons are requested-step refinement, not actual twofold halving. No Richardson error estimate is made.

The observable is fresh wall amount at absolute **30 s**, divided by delivered fresh dose **0.02 amol**. This is 15 s after challenge begins and 13 s after its 2 s pulse ends. Manual dose: `1 µM × 10 µm³/s × 2 s × 0.001 = 0.02 amol`; each old component receives 0.05 amol. Volume is 100 µm³, flow 10 µm³/s. Baseline capacity is 1 µM; kon_A/kon_B are 0.8/0.4 µM⁻¹s⁻¹ and koff_A/koff_B are 0.05/0.2 s⁻¹. Initial wall and bulk inventories are zero. Sequential feeds last 5 s each, simultaneous feeds are 0.5 µM each for 10 s; wash ends at 15 s, fresh pulse at 17 s, final wash at 30 s. Every varied parameter acts throughout preparation and challenge/wash. Pre-challenge states are computed, not measured.

Independent arithmetic reads the final fresh wall amount from each raw ledger and divides by the manually computed 0.02 amol, recomputes fine/coarse differences, all pair contrasts, baseline-relative maxima, and initial + input − bulk − wall − effluent for every saved label/time in all 90 runs. Maximum absolute balance residual is **1.700029006457271e-15 amol**, below 2e-10 amol. The same independent arithmetic over all six new pilot ledgers gives 1.450228825916611e-15 amol. Maximum fractional refinement change is **3.561595462997502e-13**. All **45/45** pairwise contrasts exceed their point-specific threshold of ten times that point's largest refinement change. All pair identities and resolved flags match the design output.

[Controls manifest](../analysis/results/fresh-challenge-0.6/controls/manifest.json), [design manifest and raw-run hashes](../analysis/results/fresh-challenge-0.6/design/manifest.json), [design rows](../analysis/results/fresh-challenge-0.6/design/ofat.csv), [design contrasts](../analysis/results/fresh-challenge-0.6/design/contrasts.csv), [checkpoint](../analysis/results/fresh-challenge-0.6/design/ofat-progress.json), [independent audit](../analysis/results/fresh-challenge-0.6/independent-audit.json). Full precision independent [absolute/normalized values](../analysis/results/fresh-challenge-0.6/independent-retention.csv) and [pair contrasts, numerical allocations and bound functions](../analysis/results/fresh-challenge-0.6/independent-contrasts.csv) support the rounded tables below.

## Actual synthetic retention matrix

AB = A→B; BA = B→A; S = simultaneous. W is fresh wall amount in amol; R = W/0.02 is dimensionless. Columns use the finer requested step. The final column is the largest absolute fine/coarse R change among the three histories for that row.

| Parameter | × | W_AB | W_BA | W_S | R_AB | R_BA | R_S | Max refinement change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| capacity_uM | 0.5 | 0.0079654799 | 0.0080755689 | 0.0080177810 | 0.398273993 | 0.403778447 | 0.400889052 | 6.2617e-14 |
| capacity_uM | 1 | 0.0126921692 | 0.0127834900 | 0.0127380202 | 0.634608462 | 0.639174502 | 0.636901009 | 2.0761e-13 |
| capacity_uM | 2 | 0.0164182454 | 0.0164534033 | 0.0164360646 | 0.820912268 | 0.822670167 | 0.821803232 | 3.5616e-13 |
| koff_A_s | 0.5 | 0.0136473192 | 0.0138042731 | 0.0137285823 | 0.682365961 | 0.690213655 | 0.686429114 | 2.3193e-13 |
| koff_A_s | 1 | 0.0126921692 | 0.0127834900 | 0.0127380202 | 0.634608462 | 0.639174502 | 0.636901009 | 2.0761e-13 |
| koff_A_s | 2 | 0.0111708650 | 0.0111958448 | 0.0111823122 | 0.558543252 | 0.559792239 | 0.559115608 | 1.6864e-13 |
| koff_B_s | 0.5 | 0.0121953607 | 0.0122407218 | 0.0122179105 | 0.609768036 | 0.612036092 | 0.610895527 | 1.7897e-13 |
| koff_B_s | 1 | 0.0126921692 | 0.0127834900 | 0.0127380202 | 0.634608462 | 0.639174502 | 0.636901009 | 2.0761e-13 |
| koff_B_s | 2 | 0.0130897699 | 0.0131542856 | 0.0131225051 | 0.654488497 | 0.657714279 | 0.656125255 | 2.2993e-13 |
| kon_A_uM_inv_s | 0.5 | 0.0102089278 | 0.0103150002 | 0.0102647976 | 0.510446390 | 0.515750012 | 0.513239879 | 4.8961e-14 |
| kon_A_uM_inv_s | 1 | 0.0126921692 | 0.0127834900 | 0.0127380202 | 0.634608462 | 0.639174502 | 0.636901009 | 2.0761e-13 |
| kon_A_uM_inv_s | 2 | 0.0148598820 | 0.0149406052 | 0.0148996703 | 0.742994098 | 0.747030258 | 0.744983515 | 1.3900e-13 |
| kon_B_uM_inv_s | 0.5 | 0.0130576670 | 0.0130973315 | 0.0130752453 | 0.652883350 | 0.654866575 | 0.653762265 | 2.2937e-13 |
| kon_B_uM_inv_s | 1 | 0.0126921692 | 0.0127834900 | 0.0127380202 | 0.634608462 | 0.639174502 | 0.636901009 | 2.0761e-13 |
| kon_B_uM_inv_s | 2 | 0.0121811779 | 0.0123115181 | 0.0122498014 | 0.609058897 | 0.615575905 | 0.612490070 | 1.7997e-13 |

## All pairwise differences

Absolute fractional differences Δ; the resolution threshold is ten times the largest refinement change for the same vector. All three pair comparisons in each row are resolved. No unreported pair is omitted.

| Parameter | × | Δ_AB,BA | Δ_AB,S | Δ_BA,S | Threshold | Resolved |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| capacity_uM | 0.5 | 0.005504454 | 0.002615060 | 0.002889395 | 6.2617e-13 | 3/3 |
| capacity_uM | 1 | 0.004566040 | 0.002292548 | 0.002273492 | 2.0761e-12 | 3/3 |
| capacity_uM | 2 | 0.001757899 | 0.000890964 | 0.000866935 | 3.5616e-12 | 3/3 |
| koff_A_s | 0.5 | 0.007847694 | 0.004063153 | 0.003784541 | 2.3193e-12 | 3/3 |
| koff_A_s | 1 | 0.004566040 | 0.002292548 | 0.002273492 | 2.0761e-12 | 3/3 |
| koff_A_s | 2 | 0.001248987 | 0.000572356 | 0.000676630 | 1.6864e-12 | 3/3 |
| koff_B_s | 0.5 | 0.002268056 | 0.001127491 | 0.001140565 | 1.7897e-12 | 3/3 |
| koff_B_s | 1 | 0.004566040 | 0.002292548 | 0.002273492 | 2.0761e-12 | 3/3 |
| koff_B_s | 2 | 0.003225782 | 0.001636758 | 0.001589024 | 2.2993e-12 | 3/3 |
| kon_A_uM_inv_s | 0.5 | 0.005303622 | 0.002793490 | 0.002510133 | 4.8961e-13 | 3/3 |
| kon_A_uM_inv_s | 1 | 0.004566040 | 0.002292548 | 0.002273492 | 2.0761e-12 | 3/3 |
| kon_A_uM_inv_s | 2 | 0.004036160 | 0.001989416 | 0.002046744 | 1.3900e-12 | 3/3 |
| kon_B_uM_inv_s | 0.5 | 0.001983225 | 0.000878915 | 0.001104310 | 2.2937e-12 | 3/3 |
| kon_B_uM_inv_s | 1 | 0.004566040 | 0.002292548 | 0.002273492 | 2.0761e-12 | 3/3 |
| kon_B_uM_inv_s | 2 | 0.006517009 | 0.003431173 | 0.003085836 | 1.7997e-12 | 3/3 |

## Conditional measurement priority

For each parameter p the frozen score is `max over histories h and multipliers m of |R(p×m,h) − R(baseline,h)|`, using the finer requested step and multipliers 0.5, 1, 2. This is sensitivity to the fixed, full-history perturbation; it is not empirical parameter uncertainty, identifiability, a fitted confidence interval, monotonicity or global dominance.

| Rank | Parameter | Maximum absolute change in R |
| ---: | --- | ---: |
| 1 | capacity_uM | 0.236334468975 |
| 2 | kon_A_uM_inv_s | 0.124162072101 |
| 3 | koff_A_s | 0.079382263222 |
| 4 | koff_B_s | 0.027138409969 |
| 5 | kon_B_uM_inv_s | 0.025549564977 |

Capacity is the leading conditional kinetic/capacity measurement priority within this specific design. This does not displace **T-0007's measured pre-challenge inventories and matched, measured fresh doses as the first experimental requirement**: absent those quantities, order differences cannot test the state-based prediction. Q-0004, Q-0005, Q-0006, T-0006, T-0007 and T-0008 remain open. No lock/score operation is needed for this synthetic branch, and fixture interface tests provide no empirical forecast.

## Precision function and limits

For a predicted separation Δ and allocated numerical contrast budget εnum, use `u_A + u_B < Δ − εnum`; for equal conservative per-history bounds use **`u < (Δ − εnum)/2`**, requiring Δ>εnum. In the independent contrast artifact, εnum is explicitly allocated as the sum of the two relevant observed refinement changes. This satisfies the prescribed minimum allocation, but those changes are sensitivity estimates, not rigorous bounds on truncation or other model errors. At baseline:

| Pair | Δ | Allocated εnum | Strict equal-history u upper limit |
| --- | ---: | ---: | ---: |
| A_then_B / B_then_A | 0.004566040209280 | 3.973488205133435e-13 | 0.002283020104441 |
| A_then_B / simultaneous | 0.002292547711574 | 3.920197499951428e-13 | 0.001146273855591 |
| B_then_A / simultaneous | 0.002273492497706 | 4.098943406916078e-13 | 0.001136746248648 |

These are numerical demonstrations of a precision function, **not material assay thresholds**. Choose an empirical separation and precision only from the documented measurement protocol and justified model inputs. Propagate both wall and delivered-dose uncertainty, retaining covariance where known: with conservative absolute bounds uW,uD and D>uD, retention lies in `[(W−uW)_+/(D+uD), (W+uW)/(D−uD)]`. A dose bound reaching zero gives no finite upper ratio bound. SD, SEM, confidence limits, censoring and detection limits stay distinct. No power target or replicate count can be inferred from these deterministic runs; independent-preparation variability must be measured.

The synthetic histories differ in residual state; the accepted identical-state restart control has the same response under every history label. No new history-memory or aging mechanism is established. A well-mixed shared-site model and assumed label kinetics are the physical scope. The next empirical programme requires T-0007's inventories, fresh dose, fresh wall readout and effluent, and T-0008's age-by-flow measurements. Independent final replay and review of results/claims remain separate gates.
