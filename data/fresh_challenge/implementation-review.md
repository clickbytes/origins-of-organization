# V implementation review — interim, 2026-12-04 16:03 UTC

Status: changes required; source inspection and targeted in-memory probes only. This is not a clean-checkout replay or final release acceptance. Repository /tmp/origins-plan, reported HEAD a602a1d, working files changed during review. No repository files changed by reviewer; no full OFAT run.

Inputs: AGENTS.md, build/BRIEF.md, research work/context I-0006, verify-simulation skill, normative data/fresh_challenge/protocol.md, both analysis modules, fit tests and interface docs. Protocol SHA256 cc529adc9d783fe4cf4d2303d184b54ca9c21ae61c72381289ce73a0c2d195b3. Initial core SHA256 7cb512976db1d82536d97cc7905c903cf4309c2fd26be0af70b984858780e528, later 10a8d8c8d06744b96661ffa20228299ac9775acac64c334f59bb2513a72eec57. Fit SHA256 60139da93870c97966f4bfbf9b2f06977a0b972520c5c6f0e4c432fd444d6d6c.

## Findings requiring resolution

1. validate_dataset rejects duplicate read times, while requiring every read at observation_s: more than one technical repeat cannot pass. In-memory probe confirmed after correcting fixture provenance only in memory. IDs, not endpoint timestamps, must distinguish repeats.
2. validate_dataset accepts only three HISTORIES; declared A_only/B_only/unprepared calibration controls fail, despite validate_covariates supporting them.
3. validate_protocol accepts duplicate aggregation.calibration_histories; fit iterates raw list and therefore changes history weights. Probe accepted duplicate AB; helper produced 1/3 rather than 1/2 for AB error 0 and simultaneous error 1.
4. Numerical tolerances merely finite: probe accepted balance_amol=1, restart_amol=1, contrast_factor=0. Freeze 2e-10, 1e-10, 10, or reject relaxation.
5. CI schema lacks level/lower/upper; a generic scalar CI is accepted, normative valid CI objects rejected. Censoring bounds have no supported representation. Missing/censored required endpoints currently raise without an incomplete output preserving expected denominator.
6. Empirical eligibility flag plus parameter source mapping does not require empirical pre-state inventories, dose, outcomes to be measurements/source quantities. An assumed complete state remains accepted despite normative measured-prestate requirement. Model correctly uses supplied state, but validates no distinction between a measured and assumed state for empirical eligibility.
7. Fit CPU checks occur before each prediction; a single long simulate can exceed budget and final forecast has no post-run check before issuing lock. Checkpointable/interruption-aware simulation or bounded worker needed for hard cap. Forecast integration failures are not archived with parameter/unit/failure context (grid calibration failures are).
8. C-0007 replay absent from inspected controls. Only six C-0009 rows compared.
9. Current fixture wall amounts origin=source_reported reference provenance synthetic-output origin=derived; quantity consistency fix makes fixture invalid. Confirmed direct validation failure.

## Already assigned to P, observed still pending in inspected version

Design pilot gate is only metadata; no actual pilot prerequisite; CPU checked only after all calculations; no per-point pairwise resolution; no partial archive; only fine balance value reported and no enforcement. Controls archive pilot ledgers, but restart/same-state/zero/closed control ledgers are not fully persisted. Failure preservation incomplete for nonpilot cases. Source was actively changing, so recheck current P output before treating these as outstanding.

## Additional checks / limits

Measured amounts converted using 0.001*volume, future challenge clock starts at zero, fit uses measured-state scenario rather than preparation history. Equal-unit then equal-history arithmetic is otherwise correct; baseline uses same wash duration. Grid uses canonical parameter order, deduplication and geometric/arithmetic midpoints; failed calibration grid vectors preserved and prevent lock. Score uses frozen predictions, raw sealed-file hash and covariate match; no simulate call. Occupancy exceeding capacity rejected by existing solver, not clipped at initialization. UTF-8 output writers use LF; raw input copies can retain CRLF, so blanket documentation statement that every output has LF is broader than implementation. Input quantities reject NaN/Inf; duplicate JSON keys rejected.

Outstanding final work: review revised immutable hashes, run meaningful adversarial regressions, independently replay controls from pinned clean checkout. No claim of physical correctness or final acceptance in this review.

## Coordinator response before the pinned control replay

The reported failures were reproduced and corrected: endpoint technical reads share a time but require unique IDs; all declared control histories are supported; CI level/endpoints and censor bounds are retained; history lists are unique; numerical gates and synthetic phases are fixed; origins must match provenance and empirical inputs cannot be assumed or fitted; copied lock/protocol/calibration/test bytes are checked. Calibration has a separate finite-grid implementation and equal-history baseline. Budget checkpoints now precede/follow solves, retain incomplete grids, and prohibit a full ranking or lock on exhaustion. A running solve is not forcibly preempted; this explicit robustness limit concerns future extreme inputs, not the short fixed C-0009 runs. The OFAT archive retains scenarios, ledgers, actual intervals, failed cases, and partial progress. C-0007 is replayed separately in the surface suite. Independent acceptance remains required; no full OFAT run preceded that acceptance.
