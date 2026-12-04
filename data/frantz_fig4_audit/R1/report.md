status: needs_review

inputs:
- README.md: sha256 7dacc190c4055a5fc627d6044853b8fb5d6e1b94455123e46a661e6d8131e2e6
- figure4-crop.png: sha256 03d531d931229638002fdb15cb4f8b69b820d4471a15f0397a7b886eaf3de5e1
- page3-300dpi.png: sha256 e3218eb3ceaf0f6855f10b9d8b5451a1abb5b3f294e13070d6c2984c354dfeb5
- blank-annotations.json: sha256 ab8e10ac5dadafe0b9dbc6c3c2c5f657364eba89c1e96b8d29bd3b63968a488b

artifacts: annotations.json, overlay.png, patches/R1-001.png through patches/R1-051.png.

checks: Inspected the entire plotting area at 3x scale, then visually checked the numbered overlay against the original. Coordinates and tick bounds are in figure4-crop.png pixels with origin at the upper left; individual patches retain the original pixels enlarged fourfold and include surrounding context. Bounds are conservative approximate outline boxes, not fitted point estimates. Axis labels 0, 2, 4, 6 and 0.0, -0.5, -1.0 are recorded. Caption supplies age/symbol associations.

unresolved: The dense early-time cluster obscures individual shapes and their number; R1-001 records the whole region. A triangle and diamond overlap at R1-039 (number may be checked against JSON) and cannot be individually localized confidently; the region carries both candidate series. Two overlapping squares are separately outlined. Pixel bounds are manually estimated and require independent checking against each patch before numerical use. The log base is not identified in the supplied caption or axis.
