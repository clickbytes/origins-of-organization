status: needs_review

inputs:
- README.md — SHA-256 7dacc190c4055a5fc627d6044853b8fb5d6e1b94455123e46a661e6d8131e2e6
- figure4-crop.png — SHA-256 03d531d931229638002fdb15cb4f8b69b820d4471a15f0397a7b886eaf3de5e1
- page3-300dpi.png — SHA-256 e3218eb3ceaf0f6855f10b9d8b5451a1abb5b3f294e13070d6c2984c354dfeb5
- blank-annotations.json — SHA-256 0832c94467a0f6bf06fef80ade68b409b4c05aac049ed28f07dd5d6125ae8d09

artifacts: annotations.json, overlay.png, patches/R2-001.png through patches/R2-052.png. Patches are enlarged nearest-neighbor crops of the supplied image; overlay boxes and numbers use crop coordinates.

checks: Inspected the entire plotting area, enlarged both halves, and checked the numbered overlay against the source. 51 candidate symbols and one unreadable region are recorded. Tick bounds are crop pixel positions on the relevant axis, and marker bounds are conservative outline boxes, not fitted point estimates. Caption provides the four shape assignments. The page image is identified by hash but the supplied crop was the visual source for this reading.

unresolved: The early-time cluster obscures the count and ages of constituent points; no count is inferred. Early diamond/triangle neighbors and the two touching squares need independent inspection. Some incomplete outlines and dotted lines make exact outline extents uncertain; bounds are approximate and should be reviewed at source resolution. The log base is not identified in the caption or axis. This reading is frozen pending independent review.
