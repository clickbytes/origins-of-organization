# Independent final acceptance — step 9

status: needs_review

Inputs: clean detached checkout `/tmp/origins-final-verify` at `de76f69`, fresh `/tmp/origins-final-env` with Python 3.13.5 and NumPy 2.2.4. Read AGENTS.md, the verify-simulation skill, approved plan, frozen protocol, qualifications, control acceptance, first-failure record, result report, implementation and tests. No source, record or historical artifact was edited by this review. This report is the only shared write.

The original result pin passes the checks below. Final acceptance awaits the separately announced reproducible independent-audit writer and closing-record inspection; this provisional status is not release acceptance.

## Checks completed at the original result pin

- `python build.py --check`: 55 records, 15 checks passed.
- `python build.py --test`: all configured suites passed; 56 validator/tools tests and release self-test. Init self-test explicitly skips because the project is already named.
- `python -m unittest simulations.test_surface -v`: all 11 passed.
- `python research.py check C-0007`, `C-0009`, `C-0012`: each recorded check passed separately.
- `python -m unittest tests.test_fresh_challenge_replay -v`: complete clean controls/design replay passed in 21.286 s. All 45 rows, pair contrasts, ranks and 90 run ledgers reproduced within the test's 2e-12 numeric tolerance; output UTF-8/LF assertions passed. Temporary outputs were isolated and removed by the test. The checkout remained clean.
- Independently recomputed all 184 historical SHA-256 values and seven preserved failure-artifact SHA-256 values: no mismatch. Verified 94 completed-design outputs, four completed-control outputs and four first-failure-control outputs against their manifest hashes and byte counts. Verified source bytes at each manifest's recorded commit, protocol hashes and completed design's pilot-manifest hash. First-failure source correctly precedes the Boolean serialization repair.

## Independent arithmetic

Manual fresh dose is `1 µM × 10 µm³/s × 2 s × 0.001 = 0.02 amol`; each old component receives `1 × 10 × 5 × 0.001 = 0.05 amol`. For capacity×0.5 A→B at 30 s, the finer raw ledger gives fresh wall `0.007965479854998932`, bulk `0.0023037043765837865`, effluent `0.00973081576841731`, input `0.02000000000000006`, initial zero, all in amol. Independent division gives R=`0.3982739927499466`; subtracting the three destinations from initial plus input closes at floating-point roundoff. Baseline A→B R=`0.634608461724962`; the difference is `0.23633446897501542`.

Independently rebuilt the five maxima from raw fine-run endpoint wall amounts divided by manual dose, without using the analysis ranking function: capacity `0.23633446897501542`, kon_A `0.1241620721006812`, koff_A `0.0793822632220359`, koff_B `0.02713840996877792`, kon_B `0.025549564976808603`. This reproduces the ranking. Independently summed all fine-ledger balances; maximum absolute residual `1.700029006457271e-15 amol`, below `2e-10`. Full replay checks independently sum both resolutions' ledgers.

## Protocol, interface and interpretation review

Git chronology is explicit: initial protocol `5d22961` at 2026-12-04 16:30:57 +01:00; synthetic qualification/freeze `0b35d4f` at 16:47:12; missing-observation documentation `a602a1d` at 16:56:11; implementation `11f5596` at 17:10:50; preserved first failure and Boolean repair `3199a71` at 17:16:09; completed result `de76f69` at 17:21:19. This establishes recorded commit ordering, not a claim about unrecorded human access.

Inspected validation of units, explicit all-label initial inventories, positive dose, integrated phase dose, post-pulse endpoint, duplicate JSON/preparation/group/read IDs, complete expected-unit denominators and missing/censored rejection. Quantities retain provenance; SD, SEM, CI endpoints/level, digitization bounds and detection limits are distinct. No missing value is substituted by zero. Existing output directories are refused. Calibration averages technical wall readings before dividing by unit dose, then weights preparations equally within histories and histories equally, including predeclared controls. The baseline uses the same wash duration. Whole B→A units are held out; group overlap is rejected. Lock reads calibration and response-free covariates; score verifies immutable lock/protocol/calibration/test hashes and uses frozen predictions without fitting or solver calls. Invalid grid vectors are preserved and block a complete lock. Synthetic fixtures are interface checks, not held-out empirical evidence.

The complete synthetic design has 45 rows, 15 labelled vectors, 11 unique parameter vectors and 90 runs. Five repeated baselines are deterministic duplicates, not independent preparations. Every one of 45 pairwise contrasts is numerically resolved under the frozen rule. Six coarse runs do not have an actual twofold time-step ratio; the report explicitly discloses their adaptive caps and makes no Richardson claim. The 7,200 CPU-second budget uses before/after-solve checkpoints rather than hard preemption; the completed design consumed 17.844348712 CPU seconds. No 2D/3D extension, aging mechanism or fitted extra parameter was introduced.

The result report limits the ranking to conditional full-history synthetic sensitivity over the finite prescribed perturbations. It does not assert empirical uncertainty, global dominance, monotonicity, identifiability or a material assay threshold. The precision inequality allocates numerical contrast sensitivity explicitly, includes dose uncertainty, and does not invent power or replicate counts. Matched complete-state restart is a deterministic model control, not a physical-history falsification.

Candidate qualifications retain 35 catalog IDs, 31 conservatively distinct substantive works and the one-work cap overrun. T-0006's 15 route checks and two diagnostic documents are not represented as 15 candidates or exhausted time/candidate limits. No eligible series was established within the inspected bounded search; there is no universal absence claim. Q-0004/Q-0005/Q-0006 and T-0006/T-0007/T-0008 remain unresolved; the physical hypothesis is not closed.

Unresolved: audit-writer verification and final closing-record checks, to be appended after a new pinned commit is supplied.

## Result acceptance addendum — baad359

status: ready for the proposed C-0013 synthetic result record and iteration-closing work; final closing-record inspection remains a separate gate.

Switched the still-clean detached checkout to `baad359`. Its only changes from the reviewed result pin are `analysis/fresh_challenge_audit.py`, its analysis-guide entry and a new byte-reproduction test. No solver, fit, protocol, numerical tolerance or archived result changed. Reviewed the writer: it independently reads archived ledgers without importing the solver, verifies manifest hashes/sizes and completeness, computes endpoint retention, balances, all pair contrasts, precision allocations and the five ranks, and refuses an existing output destination. CSV record terminators and JSON text are explicitly UTF-8/LF. This fixes the original analyst writer's CRLF output; Git had already stored canonical LF bytes. The test compares the actual newly written bytes with all three canonical artifacts, with no newline normalization.

`python -m unittest tests.test_fresh_challenge_replay.FreshChallengeReplay.test_independent_audit_bytes_are_reproduced_with_lf -v` passed in 0.047 s. `python build.py --check` passes (55 records, 15 checks). Earlier supplemental `python -m unittest tests.test_fresh_challenge tests.test_fresh_challenge_fit -v` passed all 22 tests in 7.647 s. The full numerical replay and complete configured build suites already passed at de76f69; the added writer does not change those implementation paths, so they were not redundantly rerun here.

The proposed C-0013 statement is supported: 45 rows, 15 labelled/11 unique OFAT vectors, five reported maxima in the stated order, and 45/45 resolved contrasts. Acceptance is restricted to this conditional full-history synthetic computation. It licenses no empirical effect or uncertainty claim and closes no physical hypothesis or outstanding measurement question. No unresolved blocker remains for recording this synthetic result. The final closed iteration, claim, changelog and generated records must still be inspected at their pinned commit before release acceptance.

## Final release-content acceptance — 6021606

status: ready

Reviewed the closing commit `6021606` from the clean detached verification checkout. C-0013 exactly records the accepted finite synthetic ranking, denominator, 45 rows, 15 labelled/11 unique vectors and 45 resolved contrasts; it includes both replay evidence methods, dependence on full preparation histories and alternative material explanations. Its title stands alone and its novelty remains unknown. I-0006 is closed neutrally without a formulation change, accurately preserves the search-cap deviation, early auxiliary stop, failed first execution and measurement gaps, and recommends T-0007 for the stated reason. Q-0004 and Q-0005 remain open, Q-0006 proposed, and T-0006/T-0007/T-0008 open. T-0009 correctly remains open for external publication checks; T-0010 retains an author choice and unsent correspondence. Reviewed the measurement design and its dose, inventory, label, uncertainty and replication limits.

`python build.py --check` passes: 56 records, 15 checks. `python research.py stat` reports 13 claims (2 assumed/11 computed), four open/proposed questions of six, six closed iterations and eight neutral changes. `python research.py check C-0013` exercised both evidence methods separately: full scientific replay passed in 20.169 s and byte-exact independent audit passed in 0.023 s. This also confirms that the new claim's recorded commands are executable. No solver, protocol or archived scientific input/output changed from the already accepted pins. The checkout remains clean.

Ran `python tools/findings.py` and inspected its actual JSON: schema remains `clickbytes-findings/1`, version 0.6.0; C-0013's full statement, limitations, both evidence methods and competing explanation survive export. The latest iteration is I-0006 with neutral direction, the hypothesis remains null, and exported open questions include Q-0004/Q-0005/Q-0006. Changelog, citation and generated version table agree with the repository's file-based release convention. Their released state does not establish that the external merge/tag/release already exists.

Also checked all three downloaded source PDFs with `sha256sum --check data/fresh_challenge/search/source-sha256.txt`: all match. Previous historical, preserved-failure and result-manifest checks remain applicable because those files are unchanged.

No blocker remains in the reviewed scientific result, code, data, report or closing records. This accepts the content for the planned publication process. External PR/CI (including Windows), merge commit, pipeline-created tag/release and index verification remain the coordinator's publication gate; none is represented here as completed. No contact was made and no physical hypothesis was closed.
