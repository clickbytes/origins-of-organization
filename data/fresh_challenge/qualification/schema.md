# Fresh-challenge candidate qualification schema

Status: schema only; no candidate has been qualified by this file.

This procedure implements step 3 of `../approved-plan.md` for Q-0004. It does not change the question, protocol, model, or acceptance threshold. Classify each distinct candidate observation as `new_test`, `diagnostic`, or `ineligible`; do not infer missing measurements from abstracts, figures, or related studies.

## Evidence record for every candidate

Record one row per source candidate in the field-by-field matrix in `candidate-review.md`, with the fields below; `candidates.tsv` is a compact machine-readable index of candidate ID, classification, and provenance state. Use `unknown` when the source has not established a fact, `not reported` when the inspected source omits it, and `not inspected` when that portion was unavailable. Never encode a missing quantity as zero. Each evidence statement must point to a source locator (page, figure/table, dataset path, or URL plus inspected section) and reading level.

| Field | Required content |
| --- | --- |
| `candidate_id` | Stable ID assigned by source-search manifest; do not make competing IDs for duplicate reports of the same observations. |
| `source_id` / `citation` | Bibliographic identity and primary/secondary status. |
| `source_locator` / `reading_level` | Exact inspected material and `fulltext`, `abstract`, `extract`, `secondary`, or `not read`. |
| `source_sha256` / `retrieval_date` | Hash for each preserved input file and retrieval/access date; URLs alone do not establish provenance. |
| `study_or_series_id` | Stable identity of the physical series; explain whether repeated publications are the same observations. |
| `preparation_id` / `replicate_id` | Whether independent preparations can be distinguished from technical reads; provide source field/key or explain absence. |
| `history_order` | A→B, B→A, simultaneous, controls, or literal reported sequence; include supporting locator. |
| `history_doses` | Measured/nominal amounts for each preparation feed, units, and whether dose is delivered or merely concentration. |
| `history_timing` | Contact duration, transition/wash times, flow, and observation/wash endpoint, each with units. |
| `fresh_A_identity` | Evidence that challenge A is distinguishable from old A and that the measured channel is fresh A specifically. |
| `fresh_A_delivered` | Delivered challenge amount with units and provenance; do not substitute concentration × time without documented flow or a justified conversion. |
| `fresh_A_retained` | Post-wash surface amount and/or fraction of actually delivered dose, with units, time, source locator, and whether reported or digitized. |
| `old_A_prechallenge` / `old_B_prechallenge` | Surface and liquid amounts immediately before fresh challenge, separately, with units and evidence. Mark each component independently. |
| `geometry_and_conditions` | Surface, chamber/cell volume, temperature, flow, and solution conditions necessary to represent the scenario; identify missing items. |
| `calibration_and_assay` | Calibration procedure, blanks, detection limit, signal-to-amount mapping, label comparability, and uncertainty type (SD/SEM/CI/digitization bounds/etc.); distinguish experimental from extraction uncertainty. |
| `test_series_status` | Whether a whole preparation/series is unused, previously analyzed, visible during protocol selection, or unknown. State evidence and analyst access. |
| `transformations` | Every conversion, filtering, normalization, interpolation, or digitization required, with reproducible method; `none` only when verified. |
| `classification` | One of `new_test`, `diagnostic`, `ineligible`. |
| `classification_reason` | Explicit field-by-field basis, including all unresolved deficiencies and what limited question remains answerable. |
| `provenance_status` | `complete` only when source, locator, access level, and input hash or stable public dataset identity are present. |

An observation can be useful for estimating an order effect while lacking old A/B prechallenge states. Such a candidate may be `diagnostic`, but must not be described as testing whether those states explain the effect. A candidate measuring old-label displacement or bulk complex formation does not become a fresh-A retention dataset by analogy.

## Minimum bar for `new_test`

All of the following must be evidenced, not presumed:

1. The outcome is specifically distinguishable fresh A retained on the surface after a specified wash, with actual delivered fresh-A dose available so absolute amount and normalized fraction can be reported.
2. Preparation identities support all three planned histories (A→B, B→A, simultaneous A+B), with matched or measured doses, timings, final solution, and wash. A documented subset may support a narrower diagnostic comparison, but cannot qualify as the main new test.
3. Independent preparation units and technical repeats can be separated; one complete preparation is available as a held-out test unit.
4. Calibration, blank/detection limit, measurement uncertainty and label/assay comparability are sufficiently documented to evaluate values without inventing a threshold. If no prespecified error threshold is justified from repeatability, report errors only and do not claim pass/fail.
5. To test the state-based explanation, old A and old B on surface and in liquid immediately before the challenge must be measured. If these are missing, the series cannot be `new_test` for the state-based Q-0004 prediction; it may only be diagnostic for the order effect.
6. Geometry and units suffice to construct model inputs without guessed conversions or undocumented transformations.
7. An entire B→A preparation is held out before model fitting; A→B, simultaneous A+B, and controls are the calibration set when that complete split is supported by the source. A source containing only a subset of the required comparison histories can support a narrower diagnostic comparison, but cannot replace the planned held-out B→A test. D may inspect response values to isolate/qualify the test and must record that access; D’s access alone does not disqualify an otherwise unused complete test preparation. Prior project calibration/evaluation, model-worker access, or response exposure before the protocol/parameter lock makes that series diagnostic.
8. Provenance is complete. Any missing mandatory item yields `diagnostic` when a narrower empirical comparison remains sound, otherwise `ineligible`.

## Deterministic main-set selection

Apply the following lexicographic ordering only across candidates that meet the `new_test` bar. Do not rank by effect magnitude, apparent model agreement, or outcome values.

1. Greater completeness of required observations: fresh-A retained and delivered dose; all histories; old A/B in both compartments; conditions; calibration/uncertainty; independent preparation IDs and untouched whole test preparation.
2. Numerical source data outrank digitized values. If digitization is unavoidable, require preserved source image/file, axis mapping and extraction uncertainty; this limitation remains explicit.
3. Better documented calibration and uncertainty outrank less complete calibration evidence.
4. If still tied, choose lexicographically smallest stable candidate ID (case-sensitive UTF-8 byte order). Do not use response values to break ties.

Record the ordered candidates and the first criterion that separated the selected candidate from each competitor in `selection.md`. Keep every other candidate and its classification visible. If no candidate meets the bar, record `no eligible empirical test set`; do not select a diagnostic fallback as the main test.

## New-test value isolation

The register may contain protocol metadata needed to determine eligibility, but must not contain fresh-A response values for a proposed held-out test preparation. Keep such values and any response-bearing raw files outside the qualification directory and outside calibration/model inputs until the protocol and parameter lock are recorded. The qualification report records only whether an intact test unit exists, how it is isolated, who accessed it, and the evidence for that access history. D’s access while qualifying or isolating the held-out unit is permitted by the plan; record it without automatic downgrade. Downgrade if the candidate is already used in project calibration/evaluation or if P/the calibration analyst sees response values before lock.

## Completeness and audit checks

- Every candidate ID in the source search catalog appears exactly once in the matrix in `candidate-review.md`, including duplicate/republication entries linked to their underlying observation series; `candidates.tsv` indexes the same set.
- Every candidate matrix row addresses all required fields with evidence or an explicit missing-state token; no blank is silently treated as a negative result.
- Every `new_test` classification passes each minimum criterion above, with source locators. A second reviewer can reproduce the selection from the register and rule order.
- Every search artifact and preserved source file is listed with a SHA-256 digest or stable dataset identifier, retrieval date, and access level in `provenance.tsv`.
- Selection is reproducible and independent of outcome magnitude. Test responses stay outside this directory and the model/calibration path.
- `unresolved.md` lists unknowns, their impact, owner, and whether they block test, diagnostic use, or only interpretation.

