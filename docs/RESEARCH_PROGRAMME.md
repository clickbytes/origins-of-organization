# Origins of Organization

**When materials from different sources meet, under what conditions does their contact change what happens to the next material that arrives? Which observation would let us tell how that change arose?**

Imagine two water samples that contain the same amounts of two polymers. In one sample, A arrived first and B settled onto it. In the other, the order was reversed. Send the same fresh, labelled portion of A through both samples. If one retains more of it after washing, we have a measurable difference to explain. The earlier contact might have exposed binding sites. One sample might also have retained a small piece of old material with an unusually large binding capacity. Those explanations call for different measurements.

This project investigates the physical and chemical steps by which existing materials acquire a measurable capacity together. Materials may form locally or travel between environments. Their sources may be geochemical, biological, mixed or unresolved. For each case, trace the origin of the ingredients and the origin of the capacity separately. This lets us study conditions relevant to early Earth and processes accessible in today's biosphere.

## First engineering objective

Develop a reusable simulation framework for physical transport, chemical reactions and biological source or response processes. Compare well-mixed, depth-resolved, planar and volumetric models on the same observable. With public data and analytical controls we can evaluate predictions without operating a laboratory. The [framework study](SIMULATION_FRAMEWORK.md) gives the implemented benchmarks, candidate engines and the order for adding processes. How the catalogue of interactions can be held as a loose model is a [proposal](LOOSE_MODEL.md) put to the author.

## What counts as an answer

Choose a property with a unit, an object or sample on which to measure it, and a time at which the histories predict different outcomes. A change in the uptake of fresh polymer, for example, can be measured as the fraction of a known dose retained after a specified wash. Compare the prediction from the contact history with what the age, amount and composition of the remaining material and the current environment can already explain.

Follow the strength of the observation. Formation requires evidence that a structure assembled at the site or a way to distinguish assembly from arrival. Persistence requires following the same object through an environmental change or material exchange. Transmission requires linking an identified parent to physically separate descendants and measuring the property again. An intact particle, a fragment and a vessel containing many particles are different observation units. An inference about independent abiogenesis would also require evidence about the origin of a hereditary capacity and its possible descent. Estimating how often this happens in nature would require field exposure and detection data.

Use `[?]` for an unresolved step. Name two histories compatible with the record and one observation on which they would differ. If a living organism helps interpret the case, specify its role, such as producer, host or functional analogue. A claim of common ancestry requires genealogical evidence.

## Three research directions

| Material system | Histories to distinguish | Measurement to look for |
| --- | --- | --- |
| Polymers and microgels | Earlier assembly changes uptake of fresh polymer. A surviving core or a difference in the source polymers explains the uptake. | Fresh material retained by the same aggregate after washing, old material remaining, and the binding capacity of a matched residual core. Natural marine gels serve as a test of the method. |
| Mineral surfaces and organic matter in flowing water | A later inflow supplies material for a new reaction product. An earlier deposit releases product that was already present. | Trace the later feed into the product and compare the time course with surface washout and an unused mineral surface. |
| RNA or DNA in droplets and gels | The same molecules remain confined. Molecules continually exchange while the total amount inside appears stable. | Measure the old and incoming fractions in an identified droplet alongside its total content. To test a functional effect, also measure a property such as the droplet lifetime. |

## Where an agent starts

1. **Find the live question.** Read the [brief](../build/BRIEF.md), run `python research.py work` and open the relevant record with `python research.py context ID`. The first implementation task is the [portable pulse and wash experiment](../tasks/T-0003.md). The [polymer data audit](../tasks/T-0002.md) supports the material-contact application. The author chooses the formulation to adopt through [T-0001](../tasks/T-0001.md).
2. **Work from the observation.** For a paper or dataset, record the exact figure, table or data file, reading depth, observation unit, delivery times, available controls and what the instrument could distinguish. Record missing measurements and competing histories. Preserve the search scope when no eligible series is found.
3. **Use a simulation when it can decide a comparison.** Start with one local volume, inflow, outflow and a record of each portion's origin. Check mass balance and an independent washout or decay control. Compare the full event history with the limited observations an instrument would return. Add space if surface accessibility matters, or connected environments if travel time matters. Record the input version, assumptions, command and seed.
4. **Leave a conclusion another agent can check.** For an inferential test, commit the prediction and its comparison before inspecting the deciding measurements. Record the result at the observed scale, the explanation it weakens, the alternatives still compatible with it and the next measurement that would separate them. Link the evidence and any reproducible analysis to the task or iteration. If an issue coordinates the work, link it to these records.

## Proposed first material-contact application

Compare A then B, B then A, and simultaneous delivery, followed by the same wash and the same distinguishable fresh dose of A. Match the total deliveries, final fluid and observation window. Measure how much old A and B is present just before the fresh dose. Even with equal deliveries, a component added earlier has had longer to leave. Single-component runs can estimate that effect.

The first application milestone is a prediction for a delivery history held out from fitting, or a demonstration that two specified mechanisms give indistinguishable readings under the available observation schedule. If the audit finds only endpoint measurements, its deliverable is the exact missing observation and where the team looked. That is enough to design the next comparison. A simulated outcome is conditional on the rules and inputs that produced it.

## Using the rest of LIFE

Use the main LIFE register to check prior claims about independent origins. Consult the microgel chamber before implementing polymer exchange, breakup or a simulated camera. Its scope decision identifies natural microgels as a setting for testing methods of tracking persistence and transmission. The photogranule supplement provides a comparison for a different ambiguity: late activity in a fragment is compatible with both continuing activity and recovery after a loss. Cite the revision and file for each reused result. Pin an external engine when an analysis actually runs it. [LIFE register](https://github.com/clickbytes/recurrent-abiogenesis/tree/1b92c4a53e2530ced9089e5585dd60c06cf2a9e7/register) · [Microgel scope decision](https://github.com/clickbytes/lifeform-wannabies/blob/6f47fe3ae638b9394d7b4615e67ea550cb2844cd/decisions/D-0003.md) · [Microgel chamber](https://github.com/clickbytes/lifeform-wannabies/tree/6f47fe3ae638b9394d7b4615e67ea550cb2844cd/simulations/microgel-chamber) · [Photogranule evidence](https://github.com/clickbytes/recurrent-abiogenesis-supplement/blob/a4668e3b2e5b900f65907e1ccba80bf59320757d/research/CLM-001.md)
