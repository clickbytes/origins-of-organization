# Frantz & Granick Fig. 4 calibration extraction

Source: Frantz and Granick, *Macromolecules* 27(9), 2553–2558 (1994), Fig. 4, DOI 10.1021/ma00087a025. Public primary PDF: https://groups.mrl.illinois.edu/granick/Publications/PDF%20files/1994/Granick%20group%20-%2061%20-%20exchange%20kinetics%20-%20ma00087a025.pdf

- SHA-256 of downloaded source PDF: `ff0217183b5c7bb21aa446b2e80914ef9e57afc236d9b734fd7ebfdf7059a6c8`
- The full six-page PDF was read; Fig. 4 is a scanned raster, not a vector plot.
- Axis: time after exchange in hours (ticks 0, 2, 4, 6); ordinate `log(Γ/Γ0)` (ticks 0.0, −0.5, −1.0). The paper does not specify whether `log` is base 10 or natural. Values remain in the displayed log units.
- The source caption assigns squares to 30 min, circles to 6 h, triangles to 12 h, diamonds to 24 h. The CSV contains only calibration ages 0.5, 6, 12 h.
- Extraction: render the PDF page containing Fig. 4 at 300 dpi; calibrate a linear pixel-to-axis transform from the printed x/y ticks; read centers of the visible calibration markers and interpolate linearly between adjacent plotted markers to the committed times 0.5, 1, 2, 3 h. No model fit or heldout curve was used in the interpolation.
- Bound: ±0.04 in `log(Γ/Γ0)` and ±0.05 h, estimated to cover raster/marker thickness and manual pixel mapping/interpolation. These are digitization bounds, not experimental errors. There are no Fig. 4 error bars or stated replicates.
- The 30 min trace is only plotted to about 3 h; hence 0.5–3 h is the common support.
- `Γ0` is the run-specific pre-exchange surface excess used to normalize each series. The paper does not report it separately for each run. Table 1's 3.8 mg m⁻² for the PS-h 575,000 sample is not a per-run Fig. 4 measurement.
- **Blinding provenance:** the 24 h trace shares the combined raster panel. The auditor visually saw the panel during axis inspection but did not digitize its points. No numerical or qualitative heldout result is recorded in this package before forecast lock.

## Heldout recording and forecast access

The decision rule was committed at `e0e93f4`, but the auditor committed this test CSV at `2e8aa3c` before the numeric forecast was locked at `e138ec9`. The earlier audit commit title incorrectly called the decision rule a forecast lock. Neither the model worker nor the forecast author accessed the test values before `e138ec9`; the test-file branch was merged only after the numeric lock. The heldout values are now released in `data/frantz_fig4_heldout_24h.csv`, read only from the Fig. 4 diamond series (24 h age) at the same four fixed times. Values are approximate linear interpolation from the 300-dpi scan in source log units, with ±0.04 log units and ±0.05 h digitization bounds. These are not source-provided experimental errors; the paper reports no error bars or replicate count. The auditor had visually seen the combined figure during axis inspection during axis inspection, but did not communicate the heldout points or trend to the model worker or forecast author before the numerical lock. A fresh replay should use the released file and preserve the original forecast unchanged.
