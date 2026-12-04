# Source article and Figure 4 locator

Primary source: Peter Frantz and Steve Granick, “Exchange Kinetics of Adsorbed Polymer and the Achievement of Conformational Equilibrium,” *Macromolecules* 27(9), 2553–2558 (1994), DOI [10.1021/ma00087a025](https://doi.org/10.1021/ma00087a025). The PDF is the copy hosted in the Granick group publication archive at the University of Illinois. Its SHA-256 is `ff0217183b5c7bb21aa446b2e80914ef9e57afc236d9b734fd7ebfdf7059a6c8`.

Figure 4 is on PDF page 3, printed page 2555. The full page is provided as `page3-300dpi.png`; `figure4-crop.png` contains the graph and its full caption. The caption reads:

> Figure 4. Kinetics of exchange and the effect on displacement kinetics of changing the waiting time before replacing protio by deuterio polymer solution. The time-dependent normalized surface excess of PS-h is plotted logarithmically against linear time after replacement. Squares, 30-min aging; circles, 6-h aging; triangles, 12-h aging; diamonds, 24-h aging.

The horizontal axis is time after exchange in hours (linear). The vertical axis reads `Log (Γ/Γ₀)`; the caption says the normalized surface excess is plotted logarithmically. The caption/axis do not identify the logarithm base. The normalized quantity is PS-h surface excess relative to its pre-exchange surface excess, as stated in the surrounding article text. Therefore the figure is a verified graphical source, but it does not itself provide assumption-free raw numerical PS-h fractions.

Render provenance: `pdftoppm -f 3 -l 3 -r 300 -png -singlefile article.pdf page3-300dpi` (Poppler `pdftoppm` 25.03.0). Page dimensions are 2566 × 3340 px. Crop: `magick page3-300dpi.png -crop 1200x760+1300+150 +repage figure4-crop.png` (ImageMagick 7.1.1-43 Q16 x86_64); crop dimensions are 1200 × 760 px. Search scope and candidate decisions are in `search-log.md`; machine-readable provenance is in `source-manifest.json`.
