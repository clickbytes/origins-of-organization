# Review of the first formulation (D-0007), 5 December 2026

An independent read-only review of commit 4ec9c40, before the version was closed. It checked the formulation against I-0008's eligibility rule, the refutation criteria against D-0005, consistency across the records, rule compliance and overclaim.

Findings applied before release:

- **Origin senses.** The conjectures did not yet name their senses, and the senses were glossed in words that differ from the shared vocabulary. Each conjecture is now tagged. The senses are quoted in the vocabulary's words. The two-sense scheme is stated in D-0007 as the definition chosen.
- **H1's "none found" clause.** It treated non-observation as refutation, which contradicts the project's rule. It is replaced by a bounded rate R, fixed before the search, with a positive control and a route beyond a lifetime.
- **Routes beyond a lifetime (D-0005).** H1 and H5 had none. Each criterion now names one.
- **H2.** The computational clause was open to immunization; the parameter bounds are now to be fixed and dated in T-0013 before any run. H2's at-risk status is now stated in HYPOTHESIS.md.
- **H5.** The "better than chance" baseline is replaced by an accuracy fixed before the run. H5 is phrased as a proposal.
- **Overclaim.** The opening sentence no longer asserts that compartments host interacting networks.
- **Consistency.** D-0007 points to HYPOTHESIS.md for what would end each conjecture. The narrowing of H1's wording is recorded. C-0016 is noted as a criterion withdrawn only by decision.

Process: AGENTS.md says a change of the formulation needs the author's approval of the pull request. The author approved merging in the same session in which the decision was delegated.

Found sound: the eligibility rule is met once senses are named; C-0014 to C-0016 are well-formed; I-0008's prediction is untouched; `formulation: changed` is set; CHANGELOG, I-0008, Q-0001 and T-0001 agree.
