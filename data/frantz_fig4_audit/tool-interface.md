# Figure 4 audit tool interface

Run with Python 3:

```sh
python3 -m analysis.frantz_fig4_audit map --reading ANNOTATIONS.json --out NEW_DIRECTORY
python3 -m analysis.frantz_fig4_audit score --curves NEW_DIRECTORY/accepted.csv --locked LOCKED_FORECAST.json --out NEW_DIRECTORY
```

Both commands refuse an existing output directory. `map` expects the
`frantz-annotations/1` JSON contract in `annotation-contract.json`. Source
paths resolve from the annotation file and their SHA-256 values are verified.
Axis and marker `low`/`high` values are inclusive pixel coordinates. Axis
calibration uses the extreme labeled ticks and checks that every intermediate
tick's linearly predicted pixel lies inside its annotated interval. The x axis
must increase to the right; the plotted y values must increase upward while
pixel y increases downward.

`map` writes `accepted.csv` with exactly 16 rows (four ages by times 0.5, 1, 2,
and 3 hours), `mapped_markers.csv`, and `map.json`. Decimal interval endpoints
are rounded outward to 12 places. Marker overlap series are all retained.
Clipped or unreadable markers make affected age/time estimates missing; no
extrapolation is performed. Missing values have blank bounds and nominal.
Markers listed under more than one candidate series are optional in each
individual series; all assignments are retained, and finite intervals require
guaranteed support on both sides (or an exact, mandatory marker at the target).
`may_be_absent: true` may additionally mark a marker as optional. A clipped or
unreadable marker with no usable x bounds makes its series unresolved.

For historical readings with rounded time and value tolerances, the public
`interpolation_envelope(points, time_low, time_high)` helper accepts mapped
point dictionaries with Fraction-valued `x=(low, high)` and `y=(low, high)`
pairs. It returns a conservative y envelope across the closed time interval,
or `None` when no supported point/segment intersects. This lets a caller
compare both dimensions of an old reading without sampling only its nominal
time.

`score` reads the exact columns `age_h,time_h,log_low,log_nominal,log_high,
status,point_ids`. The locked JSON has `score_threshold_log` equal to the frozen
value `0.13505263157894737` and four `predictions`, each with `time_h`,
`model_log`, and `reference_12h_log`. The score uses only the 24-hour rows and
never refits. It writes a per-time `score.csv` and `report.json`. Missing any
24-hour interval yields `incomplete_source`; otherwise the frozen model verdict
is persistent discrepancy when the lower MAE bound is greater than the frozen
threshold, accurate when the upper bound is at most 0.05, and inconclusive in
all other cases. MAE bounds are conservative endpoint-distance bounds, not
confidence intervals.
