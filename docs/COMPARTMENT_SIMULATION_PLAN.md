# Compartment networks: simulation plan

**Status:** a plan for Q-0008, owed by T-0013 and T-0014. Nothing here has run, and no result is claimed.

**Date:** 2026-12-04.

## What it can and cannot decide

The rate constants of thousands of real reactions are unknown, so the simulation cannot say what a given chemistry produces. Its conclusions are kept to what depends on structure and on ratios of time scales, not on particular numbers:

- the catalysis per species needed for autocatalytic sets to appear,
- how fast a network must rebuild itself relative to fusion, division and dilution for its composition to persist,
- the compartment size below which noise destroys heredity,
- whether condition histories open regions that no constant condition opens.

## Levels

It adds two levels above the continuum chamber model of [SIMULATION_FRAMEWORK.md](SIMULATION_FRAMEWORK.md), step 6. Its compartments are *lineage compartments*, not the *reactor compartment* of step 3 (D-0004).

1. **Network.** An ensemble of random networks over A₁ … A_N, with N from 10 to 10⁴.
   - Ligation and cleavage reactions, with a stoichiometric matrix S.
   - Each reaction is catalysed by a random species with probability p.
   - Food species are supplied from outside.
   - RAF sets are detected with the Hordijk–Steel algorithm.
   - The result is always a fraction of the ensemble, never one network.
2. **Compartment.** Stochastic kinetics on counts of molecules (Gillespie, tau-leaping).
   - Growth with content.
   - Division at a threshold size, with binomial partition of the contents.
3. **Population.** Thousands of compartments, with fusion at rate f, dilution and serial transfer.
   - Conditions (temperature, drying, light, flow) form a sequence in time that scales the rates.
   - A passive-transfer null moves the same mass without reactions.

The observables are:
- persistence of composition along a lineage against the null,
- divergence between replicate lineages,
- separation of lineages after a change of environment.

## Controls, before any result

1. The RAF emergence threshold of Hordijk and Steel.
2. Weak compositional heredity, as in Vasas, Szathmáry and Santos (2010), and its partial rescue with several viable cores in compartments (Vasas et al. 2012).
3. No persistence above the null when there are no reactions.
4. Agreement with the A + B → P continuum result (C-0001) in the large-number limit of one reaction. This is the bridge between levels.

If any control fails, the implementation is rejected for Q-0008.

**A first result, not a control.** Independent lineages under similar conditions: do they converge in function while drifting apart in contingent composition? It bears, independently of the Qβ experiments on which that limit partly rests, on the limit that recurrent-abiogenesis Supplement E.3 places on the neutral-site test. T-0012 owes the readings that the first two controls rest on.

## Search

1. **Screening.** About twenty parameters and condition histories, sampled with a space-filling design (Latin hypercube or Sobol), followed by a Sobol sensitivity analysis.
2. **Refinement.** In the regions that stand out, Bayesian optimization and a genetic search over sequences of conditions.
3. **Records.** Every run records its seed, the checksum of its scenario and its command.

## Assumptions to record as claims before the first result

1. Mass-action kinetics with randomly assigned catalysis, as the model of chemistry.
2. Binomial partition of contents at division.
3. Arrhenius-type scaling of rates by conditions.

## Code layout

```
simulations/compartment-networks/
  README.md        what it computes, validity limits, how to reproduce
  network.py       random networks, stoichiometry, catalysis, RAF detection
  compartment.py   stochastic kinetics, growth, division
  population.py    fusion, transfer, condition histories, passive null
  scenario.py      validation of the JSON scenario
  sweep.py         screening and refinement, seeds, checksums
  test_*.py        the four controls
```

## Scale

The first version uses Python with NumPy and Numba. A run of 10³ compartments over 10³ transfers, repeated about 10⁵ times, takes days on tens of cores.

## Order in versions

1. **0.8:** the formulation (I-0008). The code may start on a research branch once identifiers are reserved.
2. **0.9:** the iteration on Q-0008, with its prediction written before the screen.
3. **0.10:** a consolidation pass on the novelty of the new claims. Much of this level has precedents: Vasas, Hordijk and Steel, Markovitch and Lancet.
