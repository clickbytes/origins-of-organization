---
name: verify-simulation
description: Verify a material simulation or replay a pulse-and-wash result in this repository. Use for solver comparisons, conserved label balances and scientific interpretation of saved fields.
---

Read the task with `python3 research.py context ID`. Identify the actual observable, its units, sampling time and physical support (cell, cross-section, thickness average or discharged amount). For T-0003 follow [the replay guide](../../../simulations/pulse-wash/README.md) and its committed protocol.

Before a deciding run, fix the geometry, source history, reference control, error metric, normalization and tolerance in the prediction commit. Check one dose by hand from concentration × flow × time. For a 2D slab include its physical depth. Test exterior flux counters against an independently summed inventory per label, including product and immobile material.

Replay from a clean checkout into a new output directory. Read the actual scenario hash, commit, interval steps and dependency versions from its manifest. Compare the analytic mixed control, backend and projection errors, mesh refinement at fixed time step and time refinement at fixed mesh. Inspect both a middle slice and a depth mean of a saved volume. Use I-0001 to check whether a projected observation can erase reactant covariance.

Record the command, outcome, artifact location and physical limits under the task or iteration. For a failure, keep the first failing comparison and its inputs. Date any subsequent change to the protocol separately. Reserve a project claim for an independently reproduced result.
