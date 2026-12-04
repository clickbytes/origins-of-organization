# Independent preparation review V

status: needs_review

inputs:
- Checkout `/tmp/origins-plan`, HEAD `d045d0b95a4bc5b179b170c84b61d8f0a2fd9f9b`; branch version/0.6. Existing untracked qualification/search directories and replay-fresh.sh left untouched.
- AGENTS.md, build/BRIEF.md, Q-0004 context, verify-simulation skill and surface replay README; approved plan SHA256 `6e6d7f7c3549d7eb22afed9448592db207b703738632692835f19a0996480bfd`.
- Protocol draft SHA256 `a9edf2918f57581456e31a8d5b03acb479f818757e2db691cbe67569e171d229`.
- Interface proposal SHA256 `01b4f88a9fcc98562b2bd0d74fd8f404f3bab16d1fd0b1b94bb927d2fc3b0512` (its own stated source pin is older, 5d229617; this review inspected current engine).
- simulations/surface.py SHA256 `2e2534d4997db10d85c316802c3f29f7e1ca914d539b65bf5b52d7e6423bf08e`, test_surface.py SHA256 `359ea418291a3a385ed49d41d8c83d724107fa456a9945bd859d47e6b7f270f7`, and order_challenge.py.

artifacts: `/tmp/fresh-control-review.md` only.

checks:
- Source inspection and manual arithmetic only; no new deciding simulations, tests, implementations, record changes or publication.
- `python research.py work` unavailable because python is absent; `python3 research.py work` and `python3 research.py context Q-0004` passed. Git status/HEAD inspected. No .codegraph directory exists here, so ordinary source reads used.
- No numerical results newly verified. Final implementation requires fresh independent replay.

## Blockers to remove before freezing the implementation contract

1. Specify the empirical initial-value problem unambiguously. “Predict from actual histories and complete pre-challenge state” currently allows both (a) simulate history from an assumed clean surface, ignoring measured state, and (b) start from measured state at challenge. These test different claims. Use measured old-A/B bulk and wall at challenge as the conditional prediction start; use history-driven predictions as a separate diagnostic if wanted. Assert fresh-A bulk/wall zero from documented absence of earlier fresh label, or require those inventories explicitly; missing is not zero. Convert each inventory M to concentration M/(0.001 V). Shift future phase times to challenge start. Reject a candidate capacity below summed measured occupancy rather than clipping the state. State clearly that measured-state prediction tests sufficiency of that state, not the ability to predict it from history.

2. Make pre-test prediction freezing operational. The proposed lock accepts calibration only yet promises committed test predictions and test-hash verification before observation access. It cannot generate unit-specific forecasts without test covariates (geometry, measured state, forcing). Define an outcome-free test-design manifest supplied through the frozen protocol, with stable independent IDs and a custodian-held response-file hash. Generate/hash predictions from that design before score opens outcomes. Alternatively formally change the commitment to a frozen prediction function; do not claim precommitted numeric predictions that do not exist. Hashing response bytes is distinct from exposing their numeric contents.

3. Freeze grouping and the included history set. Independent_group_id may span several preparation records; scoring each record is pseudoreplication even if technical_replicates within each record are collapsed. Aggregate all same-unit endpoint reads across records once (reject incompatible conditions or cross-history groups). Specify the history set H, including whether unprepared and both single-component controls enter the objective and baseline, and require it in advance. Missing a required history must not silently renormalize H. Exact objective: E=(1/|H|) sum_h [(1/n_h) sum_i |Rhat_hi-R_hi|]; baseline B=(1/|H|) sum_h [(1/n_h) sum_i R_hi]. Average unit-level absolute errors, not absolute errors of history means. A unit's common dose should normalize its averaged wall reading once. If readings have different dose denominators, resolve why before aggregation.

4. Define the numerical contrast being gated. “A history contrast” and “largest absolute change” leave pair/time/history selection open. Freeze the primary A→B versus B→A contrast at 30 s, or explicitly require/report all three pairwise contrasts; do not choose the most separated pair after running. Define the OFAT ranking e.g. max over fixed histories and multipliers of |R(parameter multiplier)-R(base)|. The requirement for a nonzero contrast belongs to the base pilot, not every OFAT point: a genuine near-zero contrast at a sensitivity point is a scientifically valid result, not a solver failure. Record resolution-limited contrast separately from a failed conservation/physical-bound control.

## Confirmed mathematics and scope

- 1 µM·µm³ = 10^-21 mol = 0.001 amol. Sequential old-component dose is 1×10×5×0.001=0.05 amol; simultaneous dose per component is 0.5×10×10×0.001=0.05 amol; fresh dose is 1×10×2×0.001=0.02 amol. Capacity is 1×100×0.001=0.1 amol. These are matched component doses, not matched concentration waveforms, as intended.
- Pre-challenge state is at 15 s, fresh pulse ends 17 s, final endpoint 30 s: wash duration after fresh pulse is 13 s. Encode whether wash_time_s means duration 13 or absolute endpoint 30; the interface currently permits confusion.
- Existing engine's dose field integrates the entire supplied scenario, including future phases. It is suitable at final endpoint here, but a general endpoint must not normalize by future undelivered fresh pulses. Require challenge-dose integration through the defined pulse/end time and distinguish nominal pump concentration from actually delivered dose; all prescribed synthetic feeds are exact assumptions.
- Wall and liquid for each of three labels determine future state given fixed kinetics/capacity/flow. Effluent is an accumulated counter, not feedback. Restart comparison must compare future effluent increments, adding the prior counter only for a full-run ledger. The existing restart test does this correctly.
- Correct per-label ledger is initial+inflow−bulk−wall−effluent. With zero fresh initial stock and 0.02 amol fresh dose, 2e-10 amol residual is 1e-8 of dose; 1e-10 amol restart tolerance is 5e-9 of dose. These are strict numerical controls, not experimental precision. Conservation alone is not accuracy: an inaccurate integrator can conserve exactly.
- Base solver scale is Q/V+max(koff)+max(kon)×(max initial bulk+max feed+capacity)=0.1+0.2+0.8×2=1.9 s^-1. Its internal step cap is 0.025/1.9≈0.01316 s, so both 0.01 and 0.005 requested caps really control base steps. At 2×kon_A the internal cap is 0.025/3.5≈0.00714 s: the proposed pair remains a refinement but is not literally a factor-two actual-step refinement. Inspect actual interval steps and do not infer a fourth-order Richardson error from requested steps.
- Positive-bound geometric midpoints and zero-bound arithmetic midpoints are well-defined. At most 3^5=243 combinations. Deduplicate identical endpoint/midpoint values; freeze canonical parameter-name ordering for ties. Finite accepted-grid spread is neither global identifiability nor continuous admissible bounds, correctly qualified in draft.
- Precision inequality is correct for deterministic conservative fractional-retention bounds: if numerical contrast uncertainty is εnum and each history bound is u, then 2u+εnum<Δ prevents interval overlap. It is not a power calculation. At minimum use δ_a+δ_b for the two step differences and disclose that these are sensitivity estimates, not proven error bounds. Do not treat SD/SEM/CI as u without a stated conversion and confidence basis. A rigorous conservative ratio interval from independent nonnegative bounds is [(W−uW)_+/(D+uD), (W+uW)/(D−uD)] when D>uD; when D≤uD, no finite upper bound follows. Covariance-aware propagation is appropriate only with supplied covariance and stated approximation.

## Improvements / implementation acceptance checks

- Include exact phase-boundary observations, particularly 5 s; existing C-0009 observations omit 5 s despite scheduler stepping exactly there. Verify no feed from the next phase is counted before its start.
- Do not use order_challenge.py's old-dose assertion as the sole independent balance check: it loops over the first two phases with hardcoded starts 0,5, including a zero-feed wash for simultaneous history. It happens to give the right doses here. Independently integrate all phases using preceding actual end times.
- Closed-equilibrium test currently uses one occupied species. Retain its analytic check, and add an exchange/multilabel analytic or stationary-flux check if convenient; conservation plus a small net derivative alone is weaker than a known equilibrium.
- Explicitly reject reused independent IDs across calibration/test and attempts to score non-B→A units; prove score never calls calibration selection. Preserve every failed grid point with failure reason and do not select a numerically invalid point.
- CI metadata needs confidence level and endpoints/asymmetry; interval censoring needs explicit bounds in the actual schema. Detection limits should not silently become symmetric measurement error.
- Protocol provenance requirements need a concrete way to represent numerical timing/phase constants and quantities consistently. This is a contract completeness issue, not permission to invent empirical values.

unresolved:
- Four contract blockers above need K decisions and protocol edits before implementation freeze. None requires new empirical data to resolve.
- Empirical eligibility and parameter ranges remain unestablished; real-data lock is appropriately prohibited.
- This review does not certify solver execution, empirical accuracy, or final implementation. No literature claims or new empirical facts were introduced.

## Follow-up wording review, 2026-12-04

Inspected revised draft SHA256 `8bc89d52b58bcea2e23645bb1bf84fd8d2fdbea0f1dcee98dc793e351118643a`. The appended “Prediction origin and immutable test covariates” section resolves blockers 1–3's central issues: measured-state prediction origin; outcome-free frozen test covariates and sealed file hash, explicit frozen nominal/compatible-grid predictions; unique independent-group record with nested reads, averaging wall before unit-dose normalization, fixed expected units. No simulations were run. The older findings above remain as an append-only review trail, not a claim that those issues remain unchanged.

Remaining freeze details: name the included calibration history set (especially treatment of unprepared control); define gated pairwise contrast and OFAT ranking and near-zero handling (blocker 4); document zero fresh prestate or supply it, reject impossible capacity/state combinations; distinguish wash duration from absolute endpoint. Final implementation review should verify these in concrete schema/code rather than infer them from prose.

## Final preparation review update, 2026-12-04

status: ready (protocol preparation only)

inputs: Revised `/tmp/fresh-protocol-draft.md`, SHA256 `363b8167849522bb19b2d8dffba1b9e0ff1007a12950688b76c810b3fc78ee89`, including “Fixed aggregation and resolution decisions”.

checks: Source-only review of the appended decisions against every remaining item. Calibration histories and expected units are now predeclared; both required histories are explicit, available controls enter under a fixed rule, and B_then_A alone is test. All three baseline pairwise contrasts are gated, whereas near-zero OFAT contrasts remain valid unresolved results. The ranking formula and finer-step choice are explicit. Fresh initial inventories, impossible capacity/state rejection, actual phase dose integration, phase-boundary control, restart effluent increments, actual time-step reporting, and all three synthetic time origins are now specified. No new simulations or repository edits.

artifacts: This report only.

unresolved: No remaining mathematical/scientific protocol blocker identified within this review scope. The JSON/interface implementation must adopt the revised protocol (the older interface proposal alone is insufficient). Real-data eligibility/ranges remain prerequisites; execution, numerical controls, schema enforcement, leakage prevention and immutable artifacts still require fresh independent implementation review. “Ready” authorizes coordinator acceptance of preparation, not a claim that those future checks have passed.
