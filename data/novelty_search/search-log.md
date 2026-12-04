# I-0007 novelty search log

All queries run on 4 December 2026 with a general web search engine; PubMed was not queried. Two searchers worked in parallel on disjoint claim sets. **Reading level of every hit below is a search-result snippet unless stated otherwise**; no full text was opened in this pass. A snippet is below the `abstract` level the I-0007 rule requires, so a snippet hit cannot by itself set `known` or `reformulation`.

## Group A: C-0001, C-0002, C-0003, C-0004, C-0008, C-0010

| Claim | Query | Hits (snippet only) | What the snippet states |
| --- | --- | --- | --- |
| C-0001 | reactant segregation initial distribution bimolecular reaction yield compared to well-mixed nonlinear kinetics | Lindenberg, Romero, Sancho, arXiv:physics/9806012; Bolster et al., "long-range kinetics" (nd.edu PDF); Ovchinnikov–Zeldovich segregation literature (no paper opened) | correlated or segregated initial distributions make A+B kinetics faster or slower than the random/well-mixed case |
| C-0002 | thermophoresis chamber Matreux nucleobases fraction concentration profile exponential | doi:10.1038/s41586-024-07193-7; Duhr & Braun equilibrium thermophoresis (LMU PDF); PMC1750914 | thermophoretic steady state is exponential, so log-linear between endpoints |
| C-0003 | depth-averaged two-dimensional approximation advection-diffusion thin chamber Hele-Shaw validity depth-uniform | arXiv:2511.03956; arXiv:2411.04619; arXiv:2003.05818 | depth-averaging is a standard reduction; real Hele-Shaw flow is parabolic across depth, so a uniform velocity is a further simplification |
| C-0004, C-0010 | first-order upwind numerical diffusion mesh convergence advection-diffusion tracer washout verification analytical solution | TU Delft MUDE notes; arXiv:1608.06115; Donev, NYU CFD homework | upwind adds numerical diffusion; convergence is checked against analytic references |
| C-0008 | no separate query | — | exact reduction by lateral invariance; no source |

## Group B: C-0005, C-0006, C-0007, C-0009, C-0011, C-0012, C-0013

| Claim | Query | Hits | Reading level and what it states |
| --- | --- | --- | --- |
| C-0006 | adsorbed polymer exchange kinetics aging residence time slower desorption Granick | Frantz & Granick 1994, doi:10.1021/ma00087a025 ([S-0013](../../sources/S-0013.md)); Schneider & Granick, "Kinetic traps in polymer adsorption" (Illinois Experts listing) | S-0013 is held at `fulltext`: a single τ_off describes displacement for 1–3 h, and τ_off grows with adsorption age. Schneider: snippet only |
| C-0005 | same, and the digitizer query below | none stating this score | — |
| C-0011 | WebPlotDigitizer reliability validity data extraction accuracy study | Drevon, Fursa, Malcolm 2017, doi:10.1177/0145445516673998; Jelicic Kadic et al. 2016, PubMed 26780258 | abstract (Drevon), snippet (Jelicic Kadic): general intercoder reliability of digitizing; nothing on interval bounds for overlapping symbols in one figure |
| C-0009, C-0013 | Vroman effect sequential adsorption order dependence competitive Langmuir kinetics model | Wikipedia "Vroman effect"; LeDuc, Vroman, Leonard 1995, Ind Eng Chem Res 34:3488 (title only); Vilaseca, Dawson, Franzese 2013, arXiv:1202.3796 (snippet) | order and time dependence of competitive adsorption is established in general; nothing read ranks capacity against rate constants |
| C-0007, C-0012 | no query | — | follows from uniqueness of solutions to deterministic initial-value problems; no source read |
