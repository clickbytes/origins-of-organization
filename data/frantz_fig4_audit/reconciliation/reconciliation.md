status: needs_review

inputs:
- R1/annotations.json and R1/report.md; R2/annotations.json and R2/report.md; source/figure4-crop.png and source/page3-300dpi.png. Source crop SHA-256 03d531d931229638002fdb15cb4f8b69b820d4471a15f0397a7b886eaf3de5e1; page SHA-256 e3218eb3ceaf0f6855f10b9d8b5451a1abb5b3f294e13070d6c2984c354dfeb5. The reader reports identify the same source hashes.

artifacts:
- reconciliation.csv: one row for every labeled axis tick and every R1 marker, with corresponding R2 entries, original boxes, decision, and source patch paths.
- accepted-annotations.json: provisional reconciliation in the original schema; source and patch paths are relative to this directory. IDs of both readers are retained in each marker's notes.
- critical-pixels.png: nearest-neighbor enlargement of source crop x=385–459, y=40–109, without overlays.

checks:
- The full source plot was inspected, including its entire plotting rectangle and caption. The caption identifies squares, circles, triangles and diamonds with 30-minute, 6-hour, 12-hour and 24-hour aging. Both readings include every individually discernible candidate apparent in the plot; the overprinted origin is deliberately not decomposed into a count. The extent of that cluster is the union x=339–399, y=32–86; the adjacent square at x=350–368, y=74–92 overlaps this region, reflecting uncertain boundaries, not an additional inferred cluster member.
- All seven labeled ticks were compared: x=0, 2, 4, 6 and y=0.0, -0.5, -1.0. Their intervals differ by at most one pixel on each edge. The output preserves their union and does not assume a uniform correction.
- All 51 R1 and 52 R2 entries are accounted for. The differing counts arise from R1-039 recording one mixed overlap while R2-029 and R2-041 separately propose outlines. They are reconciled as one overlap region, not as one or two established quantitative observations. R1-028/R2-028 and R1-040/R2-040 also retain R2's uncertain candidate series and overlap status. Two touching squares remain separate overlap candidates. No reader variant is rejected; the resulting envelopes include every submitted bound.
- Direct pixel check near one hour: the enlarged crop shows a diamond immediately above a triangle at approximately crop x=418–435, with a dark shared contact near y=80; the triangle's horizontal base lies lower, around y=90. Thus the triangle exists, but contact precludes precise separation at this resolution. The accepted mixed region contains R1-039, R2-029 and R2-041; no center or number was inferred.
- Ordinary marker boxes use the union of the two submitted boxes, not an average. CSV gives all boundary and status differences, including identical bounds. Both reports describe approximate extents; no claim is made that every union has been independently demonstrated to equal the genuine symbol outline plus one pixel.

unresolved:
- This is not ready to freeze: every finite marker boundary still needs independent source-pixel confirmation against genuine outline plus one pixel. Reader boxes show systematic size differences, and retaining the union alone cannot establish that acceptance criterion. A full-size plot inspection does not replace checking each outline at pixel resolution. In particular, guide-line intersections and contact at the early square pair and diamond/triangle pairs require care.
- The mixed near-one-hour region contains visually recognizable touching shapes, but their individual boundaries and quantitative assignments remain unresolved; the separate early pair at x≈406 also touches. The dense origin has unknown count. Logarithm base is unspecified in the supplied axis/caption.
