# Compartment networks: implementation specification (draft for T-0013)

**Status:** draft, 2026-12-05. Not a record; it adopts nothing.

**Markers.**
- **[A]**: a modelling choice, to be recorded as an `assumption` claim before the first result.
- **[N]**: a numerical choice, recorded in the README.
- **[H]**: a house value or reading not yet checked against T-0012.

**Sources of numbers.** Values from `raf_proto.py` and `core_ode.py` come from throwaway scratchpad checks.

## 0. Ground rules
- **Dependencies.** Standard library plus numpy only; add `requirements.txt` with `numpy==2.2.4`.
  - numpy 2.2.4 is installed and already pinned for pulse-wash.
  - There is no SciPy, and no Numba (it is absent, so the plan's Numba assumption is dropped).
- **Imports.** Flat (`import network`), because the directory name has a hyphen.
- **Tests.** Run with `python -m unittest discover -s simulations/compartment-networks -t simulations/compartment-networks`, in under 3 min. The orchestrator adds the suite to `build.py`.
- **Randomness.** Only `np.random.Generator(PCG64)`.
  - Streams come from `SeedSequence(seed).spawn(5)`, in the order network, burn-in, dynamics, shadow, fresh.
  - The same seed gives the same bytes.
- **Errors.** `ValueError` naming the path, as in `simulations/scenario.py`.
- **Units.** Time `tu` = 1/k_cleave at T_ref; amounts in monomers; concentrations in ρ_p, the polymer-phase monomer density.

## 1. Modules

### network.py (~150 lines)
```python
@dataclass(frozen=True)
class Network:
    names: tuple[str, ...]  # length = len(name)
    length: np.ndarray      # int64[N]
    food: np.ndarray        # bool[N]
    pairs: np.ndarray       # int64[P,3] (x,y,z): ligation x+y->z, reverse cleavage z->x+y
    spont: np.ndarray       # float64[P] spontaneous factor (1.0 in the ensemble)
    cat: np.ndarray         # int64[K,2] unique (pair, catalyst)
binary_polymer(n_max, food_max, f, rng) -> Network
from_pairs(names, food_names, pairs, spont, catalysis) -> Network
stoichiometry(net) -> int64[N, 2P]      # ligations, then cleavages
catalyst_matrix(net) -> float64[P, N]
closure(net, active: bool[2P]) -> bool[N]
max_raf(net) -> bool[2P]
raf_probability(n_max, food_max, f, networks, seed) -> (p, se)
f_half(n_max, food_max, f_grid, networks, seed) -> float   # interpolated 0.5 crossing, else nan
```
- **Ensemble [A]: Kauffman's binary polymer model.**
  - Species are all binary strings of length 1..n_max, ordered by length, then lexicographically.
  - Each cut point of each string gives one pair. Food is every string of length ≤ 2.
  - Sizes: N = 2^(n+1) − 2 species and P = (n−2)·2^(n+1) + 4 pairs.
- **Catalysis [A].**
  - Every species catalyses each *pair* with probability p = f/P, food species included. Draw c_s ~ Binomial(P, p), then `rng.choice(P, c_s, replace=False)`.
  - A catalyst speeds both directions equally, so drive acts only through k_lig/k_cleave.
- **`max_raf` (Hordijk–Steel).**
  - Start with R′ = all directed reactions.
  - Repeat until R′ is unchanged: W = closure(R′); keep the reactions whose reactants and at least one catalyst lie in W.
- **Tests.**
  - `length @ S == 0`.
  - The N and P formulas hold.
  - A two-reaction RAF is found, and lost without its catalyst.
  - An unreachable catalyst gives no RAF.

### compartment.py (~260 lines)
```python
@dataclass(frozen=True)
class Kinetics:
    k_lig: float; k_cleave: float; kappa: float; k_food: float
    food_conc: float; leak: float; scaffold: float; volume_per_monomer: float
channels(net) -> Channels   # V:int64[N,C], C = 2P+2F+N; polymer gain per channel
propensities(net, ch, kin, mult, counts[M,N]) -> float64[M,C]
ssa(net, ch, kin, mult, counts[N], old[N], t_span, rng, stop_mass=inf) -> (counts, old, elapsed, ledger)
tau_leap(net, ch, kin, mult, counts[M,N], old[M,N], t_span, rng, eps=0.03) -> (counts, old, ledger)
divide(counts[N], old[N], rng) -> (a, old_a, b, old_b, q)
```
- **Volume [A].** Ω = Ω₀ + m_p·volume_per_monomer, where m_p is the polymer (non-food) monomer count.
  - Food exchanges with the outside; other species leave only by leak.
  - A value of 0 fixes the volume.
- **Propensities.** Let e_j = spont_j + κ·(concentration of j's catalysts). Then:
  - ligation: k_lig·m_lig·e_j·n_x(n_y − [x=y])/Ω;
  - cleavage: k_cleave·m_cleave·e_j·n_z;
  - food in: k_food·food_conc·Ω;
  - food out: k_food·n_f;
  - leak: leak·n_i.
- **SSA.** Gillespie direct method. It is exact, because Ω changes only at events. It stops at `t_span` or at `stop_mass`.
- **Tau-leap [N].**
  - Vectorized over compartments.
  - τ from the Cao–Gillespie–Petzold (2006) bound with ε = 0.03.
  - On a negative count, halve τ and redraw; after 30 halvings, raise `ArithmeticError`.
- **Labels [A].** `old[i]` holds founder monomers, as a per-species mean.
  - A firing moves the reactants' mean label to the products, in proportion to length.
  - Food out and leak export the label.
- **Ledger, per compartment.**
  - `syn` and `deg`: monomers moved from food to polymer, and back.
  - `lost` and `old_exported`.
  - `cat_prop` and `all_prop`: time-integrated catalysed and total ligation propensity.
  - `rejections`.
- **`divide` [A].** a_i ~ Binomial(n_i, ½); labels split by count. q is the share of polymer mass that goes to a.
- **Tests.**
  - Monomers are conserved exactly.
  - Σold + exported is constant to 1e−9.
  - A propensity is 0 when a reactant is missing.

### population.py (~280 lines)
```python
@dataclass(frozen=True)
class Phase: duration: float; T_K: float; drive_mult: float; fusion_mult: float
multipliers(phases, t, Ea_lig, Ea_cleave, T_ref, cycle=True) -> dict
time_average(phases, Ea_lig, Ea_cleave, T_ref) -> dict
@dataclass
class State: counts; old; shadow; ancestry: float64[M,K]; gen: float64[M]; t: float
burn_in(net, kin, params, phases, rng, K) -> int64[K,N]
found(net, kin, params, founders) -> State
fresh(net, kin, params) -> State
step(state, net, ch, kin, params, mult, rng, dt, forced_division=None) -> (State, events)
run(scenario, *, mode="reacting"|"fresh", reactions=True, forced_division=None, times=None) -> Trajectory
```
- **Conditions [A].** m_lig = drive_mult·exp(−Ea_lig/R·(1/T − 1/T_ref)); m_cleave likewise with Ea_cleave. Phases repeat, and their durations are multiples of `sync_dt`.
- **Burn-in [A].** Founders are states the network reaches.
  - K compartments start with polymer mass m_div/2, split by Dirichlet(1), plus food.
  - Each runs alone for B = 5 generations, keeping one daughter at each division.
- **`found`.** M/K copies of each founder. The shadow is the founder's non-food counts; ancestry is one-hot.
- **`fresh` [A].** The fresh-structure null of half-life-3 D-0008: compartments seeded from food only, under the same kinetics and history.
- **`step`, in order:**
  1. **Chemistry.**
  2. **Division** at m_p ≥ m_div, or `forced_division` (tests only). The shadow splits Binomial(shadow, q).
  3. **Shadow leak.**
  4. **Fusion [A].** Each compartment fuses with probability 1 − exp(−f·m_fusion·dt), with a uniform partner not yet fused. Contents, labels and shadows add. Ancestry and generation are averaged, weighted by polymer mass.
  5. **Serial transfer [A].** Every τ_T, or once the population exceeds 8M, keep M compartments chosen uniformly; record the dilution.
- **Passive null.** The shadow is the founder material moved through the same events with reactions off. Its concentration is shadow/Ω of its host, so growth dilutes it.
- **Snapshots.** At each integer median generation, and at the same times in the paired fresh run.
- **Tests.**
  - The ledger closes.
  - Ancestry rows sum to 1.
  - The shadow never exceeds the founders.

### observe.py (~170 lines; split out to keep packets small)
```python
similarity(c[..., n], ref[n]) -> float64[...]  # 1 - Bray-Curtis, non-food concentrations [A]
persistence(traj, fresh_traj, g) -> dict        # per founder: S_obs, S_pass, S_fresh, S_cross
sign_flip_p(d[R]) -> float                       # exact one-sided
verdict(per_replicate, alpha=0.05, min_effect=0.05) -> dict
divergence(trajs, g) -> (D_rep, D_between)
flows(traj, fresh_traj) -> dict
logistic(x, y) -> (x50, slope, width_decades)    # IRLS
```

### scenario.py (~110 lines)
Mirrors `simulations/scenario.py` and its exact key sets. `checksum(s)` is the sha256 of `json.dumps(s, sort_keys=True, separators=(",", ":"))`.
```json
{"format_version": 1, "units": {"time": "tu", "amount": "monomer", "concentration": "rho_p"},
 "network": {"model": "binary_polymer", "n_max": 6, "food_max": 2, "catalysis_per_species": 1.5},
 "kinetics": {"drive": 1.0, "enhancement": 1000, "food_exchange": 10, "food_conc": 0.1, "leak": 0.01,
              "scaffold_fraction": 0.05, "Ea_lig_kJ_mol": 50, "Ea_cleave_kJ_mol": 80, "T_ref_K": 298.15},
 "compartment": {"division_mass": 1000, "partition": "binomial"},
 "population": {"size": 96, "founders": 8, "burn_in_generations": 5, "fusion_rate": 0.01, "transfer_interval": 5.0},
 "history": {"cycle": true, "phases": [{"duration": 5.0, "T_K": 298.15, "drive_mult": 1.0, "fusion_mult": 1.0}]},
 "numerics": {"method": "tau_leap", "epsilon": 0.03, "sync_dt": 0.05, "test_generation": 10, "replicates": 8},
 "seed": 12345}
```
- **Fixed by definition.** k_cleave ≡ 1, so it has no key; k_lig = drive.
- **Checks.**
  - n_max ≤ 7, and food_max < n_max.
  - `founders` divides `size`.
  - T_K is in [250, 400] and ε in (0, 0.1].

### sweep.py (~150 lines)
```python
latin_hypercube(n, d, rng) -> float64[n,d]
saltelli(n, d, rng) -> (A, B, AB)
sobol_indices(fA, fB, fAB, boot, rng) -> dict   # S1 Saltelli 2010, ST Jansen 1999, 90% CI
scale(u, bounds) -> list[dict]                  # log | linear | int
run_point(scenario, out_dir) -> dict
main(argv)                                      # screen | scan PARAM | twin
```
- **CSV columns.**
  - `run_id`, `scenario_sha256`, `code_sha256` (the hash of the sources), `seed` and `command`.
  - The parameters.
  - `has_raf` and `raf_size`.
  - The §2 observables.
  - `rejections` and `wall_s`.
- **Scenarios** are saved under their checksums.
- **`twin`** adds a constant history at the time-averaged multipliers.

## 2. Observables
- **Inputs.** c_0k is founder k's non-food concentration vector. g is the median number of divisions since founding, 10 by default; by then passive old material is at most 2⁻¹⁰.
- **Persistence.** For each replicate, use the compartments with ancestry_k ≥ 0.5.
  - S_obs = mean sim(c, c_0k).
  - S_pass is the same quantity computed on the shadow.
  - S_fresh is computed over the paired fresh run.
  - S_cross is computed over other founders' compartments.
  - d_pass, d_fresh and d_spec are S_obs minus each of these, averaged over k. Each is tested by an exact one-sided sign-flip over the replicates.
  - **persists** requires p_pass ≤ 0.05, p_fresh ≤ 0.05, and both mean differences ≥ 0.05. This is an intersection–union test, so no correction is needed.
  - **Two verdicts, reported separately until the author rules** (a review of 5 December 2026). This repository's ending condition 4 for H2 uses the passive-transfer null alone. The fresh-structure null comes from half-life-3 D-0008 and has not been adopted here. Every result therefore states:
    - *persists against the passive null*: p_pass ≤ 0.05 and d_pass ≥ 0.05;
    - *persists against both nulls*: as above, and p_fresh ≤ 0.05 and d_fresh ≥ 0.05.

    Which one ends or keeps H2 is the author's decision.
  - Δ_spec is reported, not required. Requiring it for H2 would be a decision.
- **Divergence.**
  - D_rep: Bray–Curtis distance between replicates of the same founder.
  - D_between: the distance between founders within a replicate.
  - Heredity with drift gives D_rep < D_between. An attractor makes both small.
- **Threshold.**
  - `scan` runs 13 log-spaced drives over 10⁻²–10² (R = 8).
  - D* is the lowest drive above which every point persists.
  - The threshold is *sharp* if Δ_fresh rises from ≤ 10% to ≥ 90% of its maximum within one decade.
  - There is *none* if nothing persists, or if Δ_fresh moves by < 0.05 over four decades.
  - In the screen, fit a logistic of `persists` on log₁₀ drive (f > f_half), with a bootstrap CI on its width, ln 81/slope.
- **Flows** (isotope counterparts):
  - **F_old**, the old-label share of polymer mass; **F_shadow**, the intact founder share; **k_turn** = −d ln F_old per generation.
    - Persistence is read only where F_old ≤ 0.01, so a positive means form kept while material is replaced.
    - This is the replacement-versus-layering reading of bomb-pulse ¹⁴C.
  - **J_inc** = syn/(m_p·generation): the ¹³C/¹⁵N pulse-incorporation reading.
  - **x_fus**: polymer mass per generation exchanged by fusions between founders' compartments, read as stable-label exchange.
  - **φ_cat** = cat_prop/all_prop.
    - **k_up** and **k_down**: compartments per generation crossing 0.5.
    - In the fresh run, k_up is the upward flow from chemistry to an active network.
  - **T_gen**, **f·T_gen** and **δ·T_gen**: the rebuild ratios.

## 3. Controls (tests)
Any failure rejects the implementation for Q-0008. Expected outcomes are [H] until T-0012 has read the sources. A failing control is reported, never tuned.

1. **RAF threshold** (`test_network.py`). Hordijk and Steel 2004; Hordijk, Kauffman and Steel 2011 (Int J Mol Sci 12:3085), cited from memory: "1–2 reactions catalysed per molecule".
   - **Setup.** 200 networks for each f ∈ {0.75, 1, 1.25, 1.5, 2}.
   - **Assertions for n = 6, 7, 8.**
     - f_half ∈ [1, 2].
     - P(RAF | 2) ≥ 0.95.
     - P(RAF | 0.75) ≤ 0.40.
     - f_half(8) ≥ f_half(6) − 0.1.
   - **Prototype.** f_half ≈ 1.05, 1.2 and 1.25, in about 10 s.
   - **Convention.** If catalysis is drawn separately for each direction, f_half roughly doubles. The reading must settle which convention the sources use.
2. **Weak compositional heredity** (`test_controls.py`).
   - **Networks.** Food is {0, 1}. Pairs: r1 0+1⇌01, r2 01+01⇌0101, r3 1+0⇌10, r4 10+10⇌1010.
     - **S1** (one core): r1 and r2 are catalysed by 0101; r3 and r4 are uncatalysed; spont = 1 throughout.
     - **S2** (two cores): as S1, but r3 and r4 are catalysed by 1010, and spont(r2) = spont(r4) = 10⁻⁸.
   - **Fixed settings.**
     - drive 2;
     - κ = 100;
     - food_conc 0.5;
     - k_food 10;
     - leak 0;
     - Ω₀ = 50;
     - m_div = 1000;
     - M = 64, K = 2, R = 8, g = 10;
     - τ_T = 1;
     - sync_dt 0.02.
   - **Founders.** F1 = {0:25, 1:25, 01:100, 0101:50, 10:50}; F2 is its mirror. Both are given directly, with no burn-in.
   - **Preconditions.** S2 founders divide within 20 tu, and S1 descendants converge (BC < 0.1). The ODE gave an on-state tetramer fraction of about 0.32, against 0 in fresh compartments, and T_gen ≈ 0.47.
   - **Expected.**
     - (a) **S1** (Vasas et al. 2010: an attractor, not heredity):
       - persists is False;
       - |Δ_fresh| ≤ 0.05 and Δ_spec ≤ 0.05;
       - D_rep and D_between are both ≤ 0.1;
       - p_pass ≤ 0.05: the passive null alone gives a false positive, and the fresh null catches it.
     - (b) **S2, f = 0** (Vasas et al. 2012: several cores are heritable):
       - persists is True;
       - Δ_fresh ≥ 0.15 and Δ_spec ≥ 0.2;
       - ≥ 95% of F2 descendants hold 1010, and ≤ 5% of F1 descendants do.
     - (c) **S2, f = 5/T_gen(b):** Δ_spec(c) ≤ 0.5·Δ_spec(b).
3. **No persistence without reactions** (`test_controls.py`).
   - **Settings.**
     - k_lig = k_cleave = 0, leak 0.05;
     - `forced_division` 1 tu;
     - f = 0.5, τ_T = 2;
     - four Dirichlet founders, with no burn-in;
     - M = 64, R = 8, g = 6;
     - 40 seeds.
   - **Expected.**
     - p_pass ≤ 0.05 in at most 6 of the 40 seeds. A false failure has probability 0.34%.
     - |mean d_pass| ≤ 3 SE.
     - syn = deg = 0.
4. **Bridge to C-0001** (`test_compartment.py`).
   - **Setup.** A+B→P with k = 1 µM⁻¹ s⁻¹. No reverse reaction, catalysis, food or leak. The volume is fixed at Ω = n₀ molecules per µM, with n₀ = 602.214·V/µm³. Initially a = b = 1 µM.
   - **Expected.**
     - P(0.2 s) = 1/6 µM, within 4 SE + 2/n₀.
       - By SSA: 200 runs at each n₀ = 10³ and 10⁴.
       - By tau-leap: 50 runs at n₀ = 10⁶ with ε = 0.001. The tolerance gains 0.2ε for the leap's first-order bias, which a deterministic check put at 0.14ε µM, or 0.004 at ε = 0.03 [N].
     - P lies within 4.89e−4 + 4 SE + 2/n₀ of the `dimensional-reduction.csv` row (32, 2, uniform), 0.167155780163.
     - The ratio of standard deviations between n₀ = 10³ and 10⁴ is √10 ± 25%.
     - Two boxes without exchange give the sign of C-0001's ordering: "together" (1.9, 1.9)/(0.1, 0.1) > 1/6 > "opposed" (1.9, 0.1)/(0.1, 1.9).
   - **Scope of the claim.** A well-mixed compartment reproduces C-0001's homogeneous reference, and its spatial ordering only in sign; the claim must say so.

## 4. Bounds for T-0013 (fix and date before any run)
| Parameter | Range (scale) | Reasoning |
|---|---|---|
| n_max | 4–7; N = 30–254 | cost ∝ M·P·N; a negative result holds only for N ≤ 254 |
| f | 0.25–4 (log) | brackets f_half ≈ 1–1.3 |
| κ | 10–10⁴ (log) | weak to strong catalysis; the top is a stiffness ceiling |
| drive D = k_lig·ρ_p/k_cleave | 10⁻²–10² (log) | the medium rung's "wide change of drive"; includes uncatalysed growth (D ≈ 1 in the toy networks) |
| food_conc | 0.01–0.5 (log) | dilute to concentrated feed |
| k_food | 0.1–100 tu⁻¹ (log) | permeability relative to hydrolysis |
| leak δ | 10⁻³–1 tu⁻¹ (log) | outflow, degradation |
| fusion f | 10⁻³–10 tu⁻¹ (log) | quiescent vesicles to wet–dry cycling [H] |
| m_div | 10²–10⁵ monomers (log) | ~3·10² in a 100 nm vesicle at 1 mM, ~3·10⁵ at 1 µm; control 4 covers larger |
| τ_T | 0.5–20 tu (log) | frequent to rare transfer |
| temperature swing | 0–40 K | diel to hot-spring [H] |
| cycle period | 0.5–50 tu (log) | spans T_gen |
| drive swing a_D | 0–0.9 | 1 ± a_D in two phases; the mean is kept |

**Fixed values.**
- food_max = 2 and T_ref = 298.15 K.
- Ea_lig = 50 and Ea_cleave = 80 kJ mol⁻¹ [H].
- Ω₀ = 0.05·m_div.
- M = 96, K = 8, R = 8, g = 10, B = 5 (M must be a multiple of K; 100 in the first draft was corrected).
- ε = 0.03 and sync_dt ≤ T_gen/20. sync_dt is checked after each run; if the check fails, the run is repeated at half the step.

**Screen size.** 13 parameters are screened, not the plan's twenty, to save cost. A Saltelli design with n = 64 gives 960 points. Each point runs the reacting population, its shadow and the fresh null, with 8 replicates each.

## 5. Pre-registered predictions (first sweep)
Written into the iteration on Q-0008 before the screen. They apply to this model class within these bounds only.

- **P0.** All four controls pass at the committed revision before any row is read.
- **H2 is refuted for this model class** (against the null the author adopts; both verdicts are reported) if no point persists in the screen, nor in drive scans at the centre of the bounds and at the screen's top three points by Δ_fresh.
  - The record then states that the persisting region is smaller than 3/960 of the box, at 95%.
  - A point that passes the passive null but fails the fresh null is reported as "attractor-type: passes ending condition 4 only". Whether it keeps H2 alive is the author's decision (the fresh null is half-life-3 D-0008, not adopted here).
- **H2 survives in the model** if a point persists and does so again with 16 new replicates at ε = 0.01. The smaller ε guards against leap bias.
- **Threshold.**
  - **Supported** if a scan from a persisting point shows a breakpoint (segmented) model of persistence against log drive beating the best smooth monotone model (logistic, log-linear, power, saturating) by ΔAIC ≥ 10, across at least two decades of drive. This is the rule of the shared vocabulary (recurrent-abiogenesis docs/VOCABULARY.md, section 4a) and of half-life-3's claim B. A narrow logistic alone is a smooth model and is reported, not counted as a threshold.
  - **Refuted in the model** if persistence does not change across four decades of drive (the slope's CI includes 0).
- **History opens a region** if, among twin pairs, cycled-only persistence outnumbers constant-only persistence by an exact binomial test on the discordant pairs (p < 0.05). This is the in-model weak rung.
- **House expectations, which are not tests:**
  - persistence is rare (< 10% of points);
  - it needs f ≥ f_half, κ ≥ 10², f·T_gen ≲ 1 and m_div ≥ 10³;
  - fusion and f carry the largest total Sobol indices.
- **Contrary results** are recorded as such. Tests are never loosened, and rungs move only by the ladder's rule.

## 6. Packets
In order, each at most about 300 lines including tests. The writer is a mid-tier model; the reviewer is another model.

1. **P1: network.py and scenario.py.** Acceptance:
   - invariants;
   - the RAF hand cases;
   - control 1;
   - at least 8 scenario rejections, each naming its path;
   - a checksum stable under key order.
2. **P2: compartment.py.** Acceptance:
   - conservation over 10⁴ SSA events;
   - zero propensities;
   - exact `divide`;
   - SSA and tau-leap agree within 4 SE;
   - control 4.
3. **P3: population.py.** Acceptance:
   - Arrhenius values at T_ref ± 10 K;
   - the ledger closes;
   - ancestry rows sum to 1;
   - f = 0 never mixes ancestry;
   - transfer keeps M;
   - the shadow never exceeds the founders;
   - the same seed gives the same arrays.
4. **P4: observe.py and sweep.py.** Acceptance:
   - similarity on known cases: 1, 0, and 2λ/(1+λ) for a scaled copy;
   - a sign flip over eight positive values gives 1/256;
   - LHS stratification;
   - Ishigami Sobol indices within 0.05 at n = 4096;
   - logistic recovery;
   - controls 2 and 3;
   - a 4-point smoke screen with matching checksums.

**Assumption claims.** Before the first row, the orchestrator records the [A] items:
- the plan's three;
- the binary-polymer topology;
- paired catalysis;
- the volume model;
- the mean-field label;
- burn-in founders;
- Bray–Curtis similarity;
- uniform fusion and transfer;
- the fresh-structure null, whose adoption here is the author's decision.
