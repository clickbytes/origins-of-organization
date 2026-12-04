# Origins of Organization: the hypothesis

**Version:** 0.8.0

**Status:** a research programme, not a confirmed theory. Unpublished and not peer reviewed.

This file holds the current formulation and nothing else: no number that a record holds, no history. A change to the statement below is a decision (`decisions/`) with `formulation: changed`; the version that introduced it shows it in [VERSIONS.md](VERSIONS.md). A new result that leaves the statement unchanged is recorded without that field.

## Statement

Adopted by D-0007 (4 December 2026), in part.

In present-day natural settings, compartments such as microgels, vesicles, coacervates and mineral pores host networks of many interacting species. The programme proposes two working conjectures and one of method:

- **H1.** In some natural compartments, such networks become autocatalytic.
- **H2.** When compartments fuse and divide, the composition of such a network is passed on to descendant compartments better than the same material moved passively would be.
- **H5.** A lineage of this kind can be told apart from a lineage of living cells, from abiotic look-alikes and from passive carry-over, by a stated twin vector and its rivals.

Each conjecture names the sense of *origin* it reaches: `origin:chemical`, with no material made by living things, or `new:unit-from-existing`, a new unit from pre-existing and possibly biological material. A result in the second sense does not count for the first. The wider [compartmentalized-network scenario](docs/COMPARTMENT_NETWORKS.md) keeps H3, H4 and H6 as directions of search, outside this formulation.

## What is assumed

Each assumption is a claim of type `assumption` with status `assumed`, kept apart from what is derived or computed.

- C-0014: the unit that meets is a network of many species, of which a pair is a special case.
- C-0015: the history of conditions is part of the system.
- C-0016: organization is judged against a passive-transfer null.
- D-0005 adds a rule of the core: every working conjecture names a route by which it could be refuted beyond a human window of observation.

## What would refute it

The observations that would end the hypothesis, as distinct from the ones that would end a single claim. Written before the results they concern, dated, and never reworded after a result without a decision saying so.

Written 4 December 2026, before any result:

1. **H1 ends**, in a given sense of origin, if every autocatalytic network found in a natural compartment traces its inputs to something a living thing made (for `origin:chemical`), or if none is found where a calibrated search could have found one (for both senses).
2. **H2 ends** if, after optical error and transfer variability are calibrated, descendant compartments in an independent series do not exceed the passive-transfer and site null; and, by computation, if no region of physically sensible parameters lets a network in a lineage compartment exceed that null (Q-0008).
3. **H5 ends** if the twin vector, applied to simulated lineages of known history, does not recover their causes better than chance; or if no observable separates such a lineage from passive carry-over within the limits of detection.
4. **The formulation ends** when H1 and H2 are both refuted in both senses of origin.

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

