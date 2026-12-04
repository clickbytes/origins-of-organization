# Independent pilot acceptance — step 6

Status: **ready for the separately authorized synthetic OFAT calculation**. This acceptance covers the fixed synthetic pilot and its numerical gates, not empirical validity, OFAT results, or final release acceptance.

## Pinned inputs and environment

Reviewed/replayed commit `11f5596c7be5234f33663e60f12ae1826c1b1e57` from a new detached clean worktree `/tmp/origins-control-verify`. `git status --porcelain` was empty before and after the checks. Fresh virtual environment `/tmp/origins-control-venv`: Python 3.13.5, NumPy 2.2.4, Linux. Runs deterministic, seed null.

Synthetic JSON protocol SHA-256: `e379647bf25ab602df10d39465c1ff80e2931eb645db7b5c650de6877f1af551`. Manifest preserves hashes of both analysis modules and `simulations/surface.py`, input hash, actual integration intervals, CPU/elapsed times and artifact sizes/hashes. Raw outputs: `/tmp/fresh-verified-controls` (new directory).

The normative protocol was committed at `0b35d4f` on 2026-12-04 16:47:12 +01:00, before implementation commit `11f5596` at 17:10:50 +01:00 and this independent replay. Qualification/freeze preceded implementation; this is the chronology evidenced by Git, not an assertion about unrecorded actions. Independently recomputed all **184** hashes in `historical-sha256.json`: zero mismatches.

## Commands and outcomes

Executed from the clean worktree, using `/tmp/origins-control-venv/bin/python`:

```sh
python -m unittest tests.test_fresh_challenge tests.test_fresh_challenge_fit simulations.test_surface -v
python research.py check C-0007
python research.py check C-0009
python -m analysis.fresh_challenge controls --protocol data/fresh_challenge/synthetic-protocol.json --out /tmp/fresh-verified-controls
```

All 33 tests passed (22 fresh-challenge tests and 11 surface tests). The C-0007 restart and exchange-symmetry checks passed separately; the C-0009 archived-retention replay passed separately. Controls completed with `pilot_status: passed`, 4.792676906 CPU seconds and 3.735820587 elapsed seconds. The source is unchanged by these commands.

## Independent arithmetic and restart checks

Manual delivered fresh dose: `1 µM × 10 µm³/s × 2 s × 0.001 = 0.02 amol`; old-component dose `1 × 10 × 5 × 0.001 = 0.05 amol`.

For A→B at actual step 0.005 s and absolute time 30 s, the raw fresh-A ledger gives initial 0, integrated input 0.02000000000000006, bulk 0.0013914879953621636, wall 0.01269216923449924 and effluent 0.005916342770138589, all in amol. Independently subtracting bulk, wall and effluent from initial plus input gives `6.678685382510707e-17 amol`; independently dividing wall by the manually calculated dose gives `0.634608461724962`. Last-bit difference from the stored balance reflects subtraction order. Across every label and saved time in all six pilot ledgers, independent arithmetic gives maximum absolute residual `1.4502288259166107e-15 amol`, below `2e-10 amol`.

Independently constructed challenge/wash scenarios from the archived t=15 s bulk/wall inventories, converting each amount by `0.001 × 100 = 0.1`. Maximum restart errors, including **future effluent increments**, were A→B `6.938893903907228e-17`, B→A `4.85722573273506e-17`, simultaneous `7.45931094670027e-17 amol`, all below `1e-10`. Repeating exactly the A→B complete restart state and future forcing under each history label gave the identical fresh wall amount `0.01269216923449924 amol`.

Actual intervals end at 5, 10, 15, 17 and 30 s. All three histories used actual 0.01 s steps (3000 total) and actual 0.005 s steps (6000 total). Thus this pilot genuinely halves actual steps. Largest fractional step-halving change was `2.0761170560490427e-13`; the frozen tenfold threshold is `2.0761170560490427e-12`. All pairwise differences pass: A→B versus B→A `0.004566040209279865`, A→B versus simultaneous `0.0022925477115738335`, B→A versus simultaneous `0.002273492497706031`.

No-association and zero-capacity controls have zero wall amount. Closed equilibrium flux gap is `1.4085954624931674e-15 µM/s`. C-0007 is verified through its separate recorded checks rather than duplicated inside the controls command.

## Design gate and remaining limits

Inspected design implementation: it requires a passing pilot matching exact protocol and source hashes, checks artifact hashes/sizes and all three contrast flags, and requires all baseline histories. The passing test suite includes rejecting a tampered pilot and an injected exhausted-budget case with zero completed vectors, an incomplete checkpoint, and no ranking. Design archives each scenario before solving and each completed solver result, checkpoints partial rows, preserves the first failing run reference, and writes ranks only on completion. **No full OFAT run was performed by this reviewer.**

CPU enforcement is explicitly before/after each solve; a running solve is not preempted. This does not constitute a strict hard wall around arbitrary future pathological inputs; it is disclosed rather than represented as hard preemption. The fixed pilot solves are short. Step-halving is numerical sensitivity, not a rigorous error bound; synthetic contrasts do not establish a material assay threshold, empirical effect, monotonicity, or identifiability. Pilot ledgers are archived in full; restart controls were independently recomputed above, while their summary errors are in the manifest. Empirical missing/censored data remain rejected without a favorable subset score; no empirical dataset is accepted here.

The next separate analyst may execute the fixed OFAT design after coordinator authorization. A new independent final review is still required for results, claims, measurement-design interpretation and release artifacts.

## Acceptance addendum — serialization repair at 3199a71

Status: **ready for the separate analyst to resume the fixed synthetic design** at `3199a7173540e0856e71948ed5f176ebba308ab1`. The clean detached verification worktree was checked before switching from the prior pin and remains clean after verification. Python 3.13.5 / NumPy 2.2.4 environment unchanged.

Reviewed the source diff: the sole numerical-analysis code change is `resolved: bool(delta > threshold)` instead of `resolved: delta > threshold`. This converts a NumPy Boolean to a JSON-compatible Python Boolean without changing the contrast, threshold, comparison, parameters, solver, or tolerances. The protocol, synthetic protocol JSON, fit module and surface solver have no changes between the two reviewed pins.

Reran `python -m unittest tests.test_fresh_challenge tests.test_fresh_challenge_fit -v`: all **22 tests passed** in 7.661 seconds. The amended regression exercises the complete design control flow with mocked solver returns, including 15 completed vectors and 45 serialized Boolean contrasts. This is a serialization/control-flow test, not a new physical OFAT calculation. Budget exhaustion and pilot-tampering checks also passed.

Reran the exact controls command above into the new `/tmp/fresh-verified-controls-fixed` directory: `pilot_status: passed`, 4.851102098 CPU seconds, 3.747618086 elapsed seconds. All six raw pilot ledgers are identical to the previous accepted replay, as are the complete `contrasts.csv` and `controls.csv` bytes. The pilot-cases archive as a whole changes because its nested manifest identifies the new source commit; physical ledger values do not change. The new core SHA-256 is `995e334a200b890f8a826cbf53422878d110e391ea8af1818ae6cc9e8d61a20f`; the protocol and other source hashes are unchanged.

The first failed sweep remains explicitly incomplete in `analysis/results/fresh-challenge-0.6-first-failure/failure.json`; independently verified all seven listed checkpoint/run hashes against the preserved files in its `design/` directory. No ranking or complete-grid interpretation is assigned to that failed run. All **184 historical hashes** still match. No real full OFAT run was performed during this repair acceptance. Prior physical interpretation limits and the requirement for final independent review remain in force.
