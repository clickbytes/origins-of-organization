> Preliminary interface proposal. The later decisions in protocol.md govern implementation where this proposal differs.

# Fresh challenge JSON interface proposal (P)

Inputs reviewed: pinned commit `5d229617991ccc805cb9df89a742f347f5e40c47`, approved plan steps 4–7, `simulations.surface`, `simulations/test_surface.py`, `analysis/surface_exchange.py`, and `simulations/surface-exchange/order_challenge.py`.

## Design boundary

Keep `simulations.surface` as the numerical engine. The new layer owns normalization, metadata validation, calibration/grid orchestration, scoring, output manifests, and design summaries. Do not edit the existing scenario contract or `lock/replay` implementation. A complete independently prepared surface is the scoring unit; repeated technical reads are nested under it and are reduced before scoring.

## Dataset JSON: version 1

Top level exact keys: `schema`, `dataset_id`, `source`, `split`, `protocol_id`, `preparations`. `schema` is `fresh-challenge-data/1`; split is `calibration`, `test`, or `diagnostic`. Source has stable `source_id`, `uri_or_citation`, `sha256` (or null when no immutable source bytes exist), `reading_level`, and `accessed_on`.

Each preparation has exact keys: `preparation_id`, `independent_group_id`, `history`, `conditions`, `pre_challenge`, `challenge`, `measurements`, `technical_replicates`, `provenance`.

- IDs are nonempty strings. `independent_group_id` groups technical reads and any records from the same independently prepared surface; IDs must not leak across calibration/test. `history` is `A_then_B`, `B_then_A`, `simultaneous`, `A_only`, `B_only`, or `unprepared`.
- `conditions` describes `volume_um3`, `flow_um3_s`, and ordered `phases`. Each phase has `start_s`, `end_s`, and concentrations for `old_A`, `old_B`, `fresh_A`; phases distinguish preparation, wash, and fresh challenge by `role`. A field is either null (unknown) or a quantity object.
- `pre_challenge` contains old A/B bulk and wall inventories at challenge start; do not infer absent amounts as zero. Each quantity is null or `{value, unit, value_type, provenance_id}`. `value_type` is `measured`, `source_reported`, `derived`, `fitted`, or `assumed`; nonnegative finite values only.
- `challenge` contains delivered fresh-A dose and its source inputs (concentration, flow, duration), plus `wash_time_s`. Numerically inconsistent dose components reject the record; do not silently substitute the declared dose.
- Each measurement has `observable` (`fresh_A_wall_amount` or `fresh_A_retention`), `time_s`, `quantity`, `uncertainty` and `censoring`. `uncertainty` is null or `{kind, value, unit, provenance_id}`, with kind `SD`, `SEM`, `CI`, `detection_limit`, or `digitization_bound`; preserve the kind. `censoring` is `none`, `left`, `right`, or `interval`; censored values carry explicit bounds and never become point estimates.
- `technical_replicates` are raw readings with their own IDs/quantities/provenance; collapse within preparation using the protocol rule. They never increase independent n.
- Provenance is a dictionary keyed by IDs. Every numeric quantity, timing, unit-bearing limit, and protocol numerical constant refers to provenance that states `origin` (`measured`, `source_reported`, `derived`, `fitted`, `assumed`), `source_id`/URI, locator or derivation, and optional source-byte SHA-256. `null` means unavailable, never zero. Reject a number without provenance.

IDs and categorical values are plain strings; numeric fields are finite JSON numbers or null. Reject NaN/Infinity, duplicate preparation/read IDs, invalid units, unsupported censoring, invalid time order, missing mandatory measurements, and unknown fields. No implicit imputation, unit conversion without an explicit derivation, or post-hoc removal of preparations.

## Protocol JSON: version 1

Top-level exact keys: `schema`=`fresh-challenge-protocol/1`, `protocol_id`, `observable`, `comparison`, `split_rule`, `score_rule`, `grid_rule`, `synthetic_control`, `limits`.

- Observable is fixed to fresh-A wall amount and its fraction of actually delivered dose at the documented wash time. Missing/zero dose makes the fraction undefined (null), not zero. Require a supported time and units.
- Comparison names all three primary histories and required matched-dose/condition fields, plus the same-state computational control. For empirical test use the entire `B_then_A` preparation group as held out by default; calibration contains the other histories/controls. If that whole-history split is unavailable, classify the dataset `diagnostic` and refuse predictive score.
- Score rule declares the calibration objective (MAE of retention, first equal history weights and then equal independent-preparation weights within history), deterministic tie order for parameter vectors, measurement threshold (nullable; null means report MAE only and no pass/fail), exact baseline rule (same-time calibration retention, equal history then equal preparation weight), and missing/censoring policy `refuse_full_score`.
- Grid rule caps empirical search at five unknown parameters and 3 values each (243 combinations). Values are explicit, provenance-linked low/mid/high; midpoint geometric for positive ranges, arithmetic if zero included. Fix directly measured parameters. Save every tested vector, including failed/incompatible runs; calibration-compatible set is retained for sensitivity. Never infer continuum coverage from grid envelope.
- Synthetic fallback is explicitly conditional: C-0009 scenario and 30 s observable, each of capacity, kon_A, kon_B, koff_A, koff_B varied OFAT at multipliers `[0.5, 1, 2]`, with all other values fixed to C-0009. Label as synthetic, not material evidence. Pilot first on three histories and two max steps; record wall time, actual step counts, output bytes; stop exploration at 7200 CPU seconds and mark incomplete.
- `limits` records numerical tolerance source, supported parameter ranges, maximum CPU seconds, and no-2D/3D scope. No measurement threshold is invented when instrument characterization is absent.

## CLI and output invariants

Keep planned commands verbatim: `validate --data DATA --protocol PROTOCOL`; `controls --protocol PROTOCOL --out NEW_DIRECTORY`; `lock --calibration DATA --protocol PROTOCOL --out NEW_DIRECTORY`; `score --locked LOCK --test DATA --out NEW_DIRECTORY`; `design --protocol PROTOCOL --out NEW_DIRECTORY`.

`lock` accepts only a calibration dataset path and validates its declared split before opening it; it has no test argument. It writes parameter grid, all calibration errors, selected vector, compatible vectors, baseline, protocol/data hashes, commit/dependency versions, solver actual interval/step metadata, and immutable lock hash. `score` verifies lock and test hashes/schema/split/protocol before reading observations, never invokes fitting/grid selection, refuses censored/missing required outcomes or mismatched hashes rather than selecting a favorable subset, then writes an immutable score with model and baseline MAE, denominators (independent preparations per history), absolute and fractional retentions, threshold/verdict-or-no-verdict, hashes, and runtime metadata. Do not mutate/overwrite lock or score outputs.

All output writers use UTF-8, explicit LF, deterministic JSON key ordering/serialization where practical, and create directories with exclusive semantics. Refuse existing output directory. Manifests include hashes of actual input bytes and source scripts, git commit, Python/numpy versions, command/options, actual integration intervals/steps, runtimes, output byte sizes, and seed (`null` if not used). Output artifacts are self-contained and replayable.

`controls` should expose C-0009 at 30 s, no-binding and zero-capacity results, per-label inventory balance, dose hand-check, phase-boundary sampling, restart/equal-state identity, and coarse/fine step-halving checks. Controls must compare states by labels and full inventories, not history labels. `design` reports required measurements and limiting unknowns with conditional sensitivity ordering; it makes no empirical prediction.
