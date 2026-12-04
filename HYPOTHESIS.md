# Origins of Organization: the hypothesis

**Version:** 0.8.0

**Status:** a research programme, not a confirmed theory. Unpublished and not peer reviewed.

This file holds the current formulation and nothing else: no number that a record holds, no history. A change to the statement below is a decision (`decisions/`) with `formulation: changed`; the version that introduced it shows it in [VERSIONS.md](VERSIONS.md). A new result that leaves the statement unchanged is recorded without that field.

## Statement

Adopted by D-0007 (4 December 2026), in part; revised on review before release (5 December 2026).

Natural compartments such as microgels, vesicles, coacervates and mineral pores can hold many chemical species at once; whether these interact as networks is part of H1. Two senses of a new start are kept apart, in the words of the shared vocabulary (D-0006):

- **Sense A**: `new:to-nature` with non-biological `origin:provenance`, that is, nothing in the system was made by a living thing.
- **Sense B**: `new:unit-from-existing`, "a new unit of propagation formed from pre-existing, possibly biological, material". (`new:unit-from-existing` is a sense of *new*, not of *origin*.)

A result in sense B does not count for sense A.

The working conjectures:

- **H1** [senses A and B]. In some natural compartments, such networks become autocatalytic.
- **H2** [senses A and B, stated separately]. When compartments fuse and divide, the composition of such a network is passed on to descendant compartments better than the same material moved passively would be. H2 is adopted at risk: the carry-over and heredity tests of Project LIFE so far came out against it.
- **H5** [method; sense-neutral]. A lineage of this kind is proposed to be distinguishable from a lineage of living cells, from abiotic look-alikes and from passive carry-over, by a stated twin vector and its rivals.

The wider [compartmentalized-network scenario](docs/COMPARTMENT_NETWORKS.md) keeps H3, H4 and H6 as directions of search, outside this formulation. Its H1 wording ("arise spontaneously") is narrowed here to "become autocatalytic". Where the scenario's lists of what would end a conjecture differ from the section below, the section below governs.

## What is assumed

Each assumption is a claim of type `assumption` with status `assumed`, kept apart from what is derived or computed.

- C-0014: the unit that meets is a network of many species, of which a pair is a special case.
- C-0015: the history of conditions is part of the system.
- C-0016: organization is judged against a passive-transfer null.
- D-0005 adds a rule of the core: every working conjecture names a route by which it could be refuted beyond a human window of observation.

## What would refute it

The observations that would end the hypothesis, as distinct from the ones that would end a single claim. Written before the results they concern, dated, and never reworded after a result without a decision saying so.

Written 4 December 2026, before any result; revised on review on 5 December 2026, before any result. Each criterion names its route beyond a human window of observation, as D-0005 requires.

1. **H1, sense A, ends** if every autocatalytic network found in a natural compartment traces its inputs to something a living thing made.
2. **H1, rate, in both senses.** H1 is refuted for a stated class of compartments if a calibrated search, with a positive control, excludes a rate above R per compartment per unit time. R and the class are fixed before the search. This is the only clause that ends sense B. Its route beyond a lifetime is space for time across many sites, or acceleration in cycled reactors. A search that finds nothing without a stated R counts neither way.
3. **H2 ends**, by observation, if descendant compartments in an independent series do not exceed the passive-transfer and site null, after optical error and transfer variability are calibrated.
4. **H2 ends**, by computation (the route beyond a lifetime, Q-0008), if no region within the parameter bounds fixed and dated in T-0013 before any run lets a network in a lineage compartment exceed that null.
5. **H5 ends**, by computation (its route beyond a lifetime), if the twin vector, applied to simulated lineages of known history, does not recover their causes with an accuracy fixed before the run. It also ends if no observable separates such a lineage from passive carry-over within the limits of detection.
6. **The formulation ends** when H1 and H2 are both refuted in both senses.

## What is meant by the words

Each term is defined once, where it is introduced. When a word has several meanings that the evidence can reach separately, name them here and make every claim say which one it reaches.

The levels of the programme are named by D-0004:
- **research programme**: the whole, with a core held fixed and working conjectures that are tested and replaced;
- **core**: assumptions of direction no single observation tests, listed in [docs/DIRECTION.md](docs/DIRECTION.md);
- **scenario**: a possible route, stated without the claim that it happened;
- **working conjecture**: a statement that one observation, computation or proof can end, such as H1 to H6 of the [compartmentalized-network scenario](docs/COMPARTMENT_NETWORKS.md).

Two meanings of *compartment* are kept apart:
- a **reactor compartment** of the continuum framework, a region of a chamber that releases or consumes material;
- a **lineage compartment** of the population level, a unit that grows, divides and fuses.

**(vocabulary of likeness, 4 December 2026)** The words of likeness (homology, convergence, twin, new, arise) and the senses of the general words (origin, independent, heredity, lineage, alive, new, arise, twin) follow the shared vocabulary of likeness: https://github.com/clickbytes/recurrent-abiogenesis/blob/main/docs/VOCABULARY.md. In this repository "lineage compartment" is `lineage:unit`. "Origin" in the scenario is to be read with a stated sense (for example `origin:chemical` or `origin:lineage`); where a record does not state it, the sense is unresolved.

## What remains

The queue of the programme: the open questions in the order they should be taken, each with the first step that would decide it. The full list is generated in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md); this section holds only the order and the reason for it.

1. Q-0008: map where a network in lineage compartments keeps its composition beyond passive transfer; the first test of H2 by computation, and so first in the queue since D-0007. It waits on the sources (T-0012) and on a model that passes its controls (T-0013).
2. Q-0004: test whether finite wall capacity makes fresh uptake depend on the order of earlier exposures. It waits on empirical data (T-0007, T-0010).
3. Q-0007: finish the novelty consolidation by reading the snippet hits (T-0011).

