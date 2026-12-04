# What this work can produce on the way

**Status:** a list of side work, kept so that what the programme produces is not judged only by whether it finds an origin. Nothing here is a claim. Each item names what it needs from the main line, who could use it, and whether it can stand alone. The main line is [DIRECTION.md](DIRECTION.md).

**Date:** 2026-12-04.

**Why this file exists:** the central question may stay open for a long time, and a negative answer is likely within any range a project can search. The side work below is useful whatever the answer. Writing it down early lets it be planned, credited and split off, instead of being found by accident.

## Software

| Item | What it is | Stands alone | Who could use it |
| --- | --- | --- | --- |
| **Multiresolution framework** | Continuum, compartment and population levels behind one scenario contract, with a bridge test between levels | Yes | Origins-of-life modelling, protocell engineering, teaching |
| **Random reaction-network generator with RAF detection** | Ensembles of A₁ … A_N networks with catalysis, and detection of autocatalytic sets | Yes | Systems chemistry, theoretical biology |
| **Stochastic compartment simulator** | Gillespie and tau-leaping kinetics with growth, division and fusion | Yes | Synthetic cells, droplet microfluidics, cell-free expression |
| **Condition-history search** | Sobol screening, Bayesian optimization and genetic search over sequences of conditions, not over points | Yes | Any process where order of conditions matters: materials, formulation, fermentation |
| **Passive-transfer null models** | What a lineage of compartments carries without any reaction | Yes | Any claim of heredity or memory in non-living systems |

## Methods and standards

| Item | What it is | Stands alone |
| --- | --- | --- |
| **Heredity-above-null criterion** | A test that separates inheritance from carried material, with calibrated error | Yes. It is the shared weak point of *Project LIFE*, *Recurrent Abiogenesis* and this repository |
| **Control set for origin models** | RAF threshold, weak compositional heredity, null without reactions, continuum limit: a benchmark any model should pass | Yes |
| **Positive-control protocol** | Spiking a known replicator into a mixture to measure whether a pipeline would detect one | Yes |
| **Contamination accounting** | How to bound a biological source for any "abiotic" positive (isotope labels, blanks, blind reads) | Yes |
| **Record discipline** | Claims, questions, decisions and iterations with predictions fixed before results | Already shared across the sibling repositories |
| **Compositional analogue of the neutral-site test** | Contingent but heritable features of composition (trace ratios, isotopes, chance chiral excess, sister-lineage drift) as a test of independent origin for lineages without sequence | Yes |
| **Detection-limit calculator** | What a search of N sites over T years can exclude (rule of three) and which events are invisible because they take longer than the window to become detectable | Yes |

*Sense note: 'inheritance' at this point is ambiguous between `heredity:sequence` and `heredity:material-carryover`; see the vocabulary of likeness (https://github.com/clickbytes/recurrent-abiogenesis/blob/research/vocabulary/docs/VOCABULARY.md).*

## Data

- **A map of the parameter and history space:** where simulated networks persist above the null and where they do not. Valuable as a negative result as much as a positive one.
- **Numerical bounds:** thresholds of catalysis, time-scale ratios and compartment size, stated with their ranges. Bounds of this kind do not exist today.
- **An open set of runs,** with seeds and checksums, negatives included.

## Papers that could be written on the way

Each can stand on its own result, without the scenario being true.

1. **A benchmark for origin-of-life network models:** the four controls and how existing models fare on them.
2. **Composition against sequence:** where in parameter space compositional heredity fails, and how much a single copied template recovers (H2 against H6).
3. **History matters:** cases where a sequence of conditions opens a region that no constant condition opens.
4. **A null for heredity claims in non-living systems,** applied to published microgel, vesicle and droplet observations.
5. **Detectability:** what fraction of an independent lineage a given pipeline would see (H5), linked to the tracking and preservation tests of *Project LIFE*.

*Sense note: 'lineage' at this point is ambiguous between `lineage:genealogical` and `lineage:unit`; see the vocabulary of likeness (https://github.com/clickbytes/recurrent-abiogenesis/blob/research/vocabulary/docs/VOCABULARY.md).*

## Links to the sibling repositories

- **Project LIFE** needs the passive-transfer null and the heredity criterion for its carry-over and heredity questions.
- **Recurrent Abiogenesis** needs the detectability estimate for its frequency question and the definition of origin.
- **Fate of Carbon** needs the bounds on which steps can follow one another in one place (its Q-0011).

## Applications beyond the origin of life

These are possible directions, not plans.

- **Synthetic cells:** the conditions under which a minimal compartment keeps its function over divisions.
- **Directed chemical evolution:** selecting mixtures, not molecules, by serial transfer.
- **Materials with memory:** surfaces and gels whose response depends on the order of past exposures (Q-0004).
- **Astrobiology:** agnostic biosignatures defined by persistence above a null rather than by known biochemistry.

## How an item becomes work

A side item becomes work only through a record. Its rule:

1. A **task** if it is owed.
2. A **question** if it forks the thinking.
3. Code under `simulations/` or `tools/`, with tests.

An item that grows its own questions and readers may be split into its own repository, with a link kept here.
