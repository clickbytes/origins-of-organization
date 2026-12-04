# Next measurements for Q-0004 and Q-0006

This design specifies observations needed to test the state-based shared-site explanation. It is not evidence that the explanation fits a physical material. The conditional calculation is reproducible with `analysis.fresh_challenge design`; its synthetic rates and uncertainty estimates must not be used as material calibration.

## Q-0004: fresh material after matched histories

Use separately prepared surfaces for A→B, B→A and simultaneous A+B; include A-only, B-only and unprepared controls. Fix the fresh challenge and wash endpoint from the assay protocol before examining response differences. Match total old-A/B doses, preparation duration, final solution, temperature and flow; report every deviation. Record material identity, label chemistry, surface area, chamber volume and mixing evidence. Verify old and fresh A have comparable kinetics with separate single-component controls, or retain label effects as an alternative explanation.

For each independent preparation preserve a stable ID and nested technical-read IDs. Immediately before challenge measure old A and old B on the wall and in the liquid. Record a documented zero for the fresh label before challenge rather than infer an unmeasured zero. Deliver distinguishable fresh A; measure the amount actually delivered, not only nominal syringe concentration. Collect timed effluent fractions through pulse and wash. At the specified post-wash endpoint measure fresh-A wall amount in absolute units, and divide by that preparation's delivered amount. Measure residual old A/B as a model diagnostic. Include blanks, detector response calibration, detection/quantification limits and uncertainty definitions, including confidence levels where relevant. Supply raw values and corrections separately.

Preserve complete B→A preparations as the test set. Freeze response-free test covariates and the checksum of the sealed response file; use A→B, simultaneous and the predeclared available controls for calibration. A record is one independent preparation; technical reads do not increase that denominator. Model predictions start from measured pre-challenge inventories. Full-history predictions can be compared separately, exposing errors in the history-to-state calculation rather than substituting assumed states.

## Q-0006: age and flow

Cross at least two documented preparation ages with at least two measured flow rates. Record absolute old wall amount, old bulk concentration and old cumulative effluent during exchange, together with fresh wall amount. Record actual fluid residence time, volume, inlet composition, temperature, sampling times and collection losses. Hold challenge dose and final wash conditions fixed where possible; otherwise use their measured histories in the model. Repeat old/new-label equivalence controls.

Flow-dependent wall loss with recovered old label in bulk/effluent supports transport or rebinding as a contributor. An age-dependent difference persisting after measured state and transport are accounted for is consistent with changed surface kinetics. Both may coexist; neither wall loss alone nor a failed forecast uniquely identifies aging. If the measured errors allow both explanations, the result remains non-identifiable.

## Precision, recovery and replication

Let Δ be the predicted fractional-retention difference between two histories, εnum the explicitly allocated numerical contrast-error budget, and u a conservative per-history measurement bound on retention. Require `2u + εnum < Δ` for non-overlapping conservative intervals; more generally require `u_A + u_B + εnum < Δ`. If Δ≤εnum, refine the numerical calculation first. Step-halving estimates sensitivity; it does not prove a rigorous bound. Use at least the sum of the two relevant observed step-halving changes when allocating εnum, and state what remains unbounded.

For wall amount W and delivered dose D with conservative absolute bounds uW and uD, the ratio lies within `[(W−uW)_+/(D+uD), (W+uW)/(D−uD)]` only when D>uD. A dose interval reaching zero cannot supply a finite upper retention bound. If covariance is known, a documented covariance-aware propagation may replace this conservative construction. Do not equate SD, SEM, a confidence interval, a detection limit and a digitization bound.

Check every label against initial amount + delivered amount = wall + liquid + recovered effluent, with independently characterized collection and detector losses. An imbalance can indicate incomplete recovery, calibration or sampling error; it is not evidence of a new mechanism.

Do not set a replicate count from the synthetic simulation. Estimate independent-preparation variability in a pilot, choose a scientifically relevant difference and an explicit confidence/power target, then determine sample size. Technical repeatability alone cannot determine the between-preparation sample size.

## Files to request

Request machine-readable raw instrument reads, calibration/blank and detection-limit files, preparation/technical-read identifiers, phase and sampling timestamps, actual feed concentrations and delivered/collected volumes, material/label specifications, wall/bulk/effluent inventories, uncertainty definitions, and the signal-to-amount transformation. Ask which series has already been used for fitting or project analysis. Keep the correspondence draft unsent for the author's decision.
