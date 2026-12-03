"""Replay the pulse-wash suite and independently check balances and field comparisons.

Run with ``python -m simulations.verify --out DIR`` from the repository root.
The output directory must be new or empty; each solver run is kept in its own
subdirectory and ``summary.csv`` is a deterministic record of the checks.
"""

import argparse
import copy
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO = ROOT / "simulations/pulse-wash/scenario.json"
BACKENDS = ("reference", "fipy")
STATE_FIELDS = ("substrate", "product", "uptake")
OBSERVATION_BALANCE_LIMIT = 1e-8
MANIFEST_BALANCE_LIMIT = 1e-8
MIXED_ERROR_LIMIT_UM = 1e-3
SPATIAL_ERROR_LIMIT_UM = 1e-2
EMPTY_BALANCE_DOSE_FRACTION = 1e-12
SUMMARY_COLUMNS = (
    "suite", "backend", "geometry", "cells_per_axis", "max_dt_s", "check",
    "metric", "value", "limit", "status", "run_path", "details",
)


def balance_row(row):
    """Return the signed amount balance residual for one label at one time.

    ``out_amol`` is the full cumulative boundary loss.  The optional
    ``out_substrate_amol`` and ``out_product_amol`` columns are used as a
    separate consistency check by :func:`ledger_metrics`.
    """
    reference = float(row["initial_amol"]) + float(row["in_amol"])
    accounted = sum(float(row[key]) for key in (
        "substrate_amol", "product_amol", "uptake_amol", "out_amol",
    ))
    return reference, accounted, accounted - reference


def ledger_metrics(rows, reference_dose_amol):
    """Measure label balances from observation rows, without using solver stats."""
    max_relative = 0.0
    max_empty = 0.0
    max_partition_error = 0.0
    for row in rows:
        reference, _accounted, residual = balance_row(row)
        absolute = abs(residual)
        if reference > 0.0:
            max_relative = max(max_relative, absolute / reference)
        else:
            max_empty = max(max_empty, absolute)
        if "out_substrate_amol" in row and "out_product_amol" in row:
            partitioned_out = (float(row["out_substrate_amol"])
                               + float(row["out_product_amol"]))
            max_partition_error = max(
                max_partition_error, abs(float(row["out_amol"]) - partitioned_out),
            )
    return {
        "max_balance_relative": max_relative,
        "max_empty_balance_amol": max_empty,
        "max_outflow_partition_error_amol": max_partition_error,
        "empty_balance_limit_amol": reference_dose_amol * EMPTY_BALANCE_DOSE_FRACTION,
    }


def mixed_reference(time_s):
    """Analytic old and fresh substrate concentrations for the mixed pulse wash."""
    old = math.exp(-time_s / 10.0)
    if time_s <= 10.0:
        fresh = 1.0 - old
    else:
        fresh = (1.0 - math.exp(-1.0)) * math.exp(-(time_s - 10.0) / 10.0)
    return old, fresh


def mixed_observation_error(times_s, substrate):
    """Maximum observed-cell error against the analytic mixed-volume solution."""
    values = np.asarray(substrate, dtype=float)
    if values.ndim < 2 or values.shape[1] != 2:
        raise ValueError("substrate fields need an observation axis and old/fresh label axis")
    if values.shape[0] != len(times_s):
        raise ValueError("field observations do not match times_s")
    max_error = 0.0
    for index, time_s in enumerate(times_s):
        expected = mixed_reference(float(time_s))
        for label in range(2):
            max_error = max(max_error, float(np.max(np.abs(values[index, label] - expected[label]))))
    return max_error


def block_average(values, factor, dimension):
    """Average each ``factor**dimension`` fine-cell block on trailing spatial axes."""
    array = np.asarray(values, dtype=float)
    if dimension not in (2, 3):
        raise ValueError("dimension must be 2 or 3")
    if factor < 1:
        raise ValueError("block factor must be positive")
    if array.ndim < dimension:
        raise ValueError("field has fewer axes than its spatial dimension")
    spatial = array.shape[-dimension:]
    if len(set(spatial)) != 1 or spatial[0] % factor:
        raise ValueError("spatial axes must be equal and divisible by the block factor")
    coarse = spatial[0] // factor
    prefix = array.shape[:-dimension]
    shape = prefix + tuple(size for _ in range(dimension) for size in (coarse, factor))
    reshaped = array.reshape(shape)
    block_axes = tuple(len(prefix) + 2 * axis + 1 for axis in range(dimension))
    return reshaped.mean(axis=block_axes)


def depth_average(values):
    """Average z cells in a ``time,label,z,y,x`` field, preserving both labels."""
    array = np.asarray(values, dtype=float)
    if array.ndim != 5:
        raise ValueError("3D fields must have time,label,z,y,x axes")
    if array.shape[1] != 2:
        raise ValueError("field label axis must contain old and fresh")
    return array.mean(axis=-3)


def max_field_difference(left, right):
    """Compare all saved state fields, all labels, observations, and cells."""
    if set(left) != set(right):
        raise ValueError("field sets differ: %s vs %s" % (sorted(left), sorted(right)))
    worst = (0.0, "")
    for name in STATE_FIELDS:
        if name not in left:
            raise ValueError("missing field %s" % name)
        a = np.asarray(left[name], dtype=float)
        b = np.asarray(right[name], dtype=float)
        if a.shape != b.shape:
            raise ValueError("%s field shapes differ: %s vs %s" % (name, a.shape, b.shape))
        if a.ndim < 2 or a.shape[1] != 2:
            raise ValueError("%s fields need old and fresh label axes" % name)
        difference = float(np.max(np.abs(a - b))) if a.size else 0.0
        if difference > worst[0]:
            worst = (difference, name)
    return worst


def reference_dose_amol(scenario):
    """Largest initial or scheduled inlet dose, in attomoles, from scenario units."""
    geometry = scenario["geometry"]
    side = float(geometry["side_um"])
    if int(geometry["dimension"]) == 3:
        volume_um3 = side ** 3
    else:
        volume_um3 = side ** 2 * float(geometry["depth_um"])
    amount_scale = volume_um3 * 1e-3  # µM × µm³ -> amol
    initial = max(float(value) for value in scenario["initial_uM"].values()) * amount_scale
    flow = float(scenario["transport"]["flow_um3_s"])
    previous_until = 0.0
    inlet = {"old": 0.0, "fresh": 0.0}
    for segment in scenario.get("inlet", []):
        until = float(segment["until_s"])
        duration = max(0.0, until - previous_until)
        previous_until = until
        for label in inlet:
            inlet[label] += flow * duration * float(segment.get(label + "_uM", 0.0)) * 1e-3
    return max([initial] + list(inlet.values()))


def _scenario(base, mode, dimension, cells, max_dt, processes=None, flow_off=False):
    scenario = copy.deepcopy(base)
    scenario["geometry"]["mode"] = mode
    scenario["geometry"]["dimension"] = dimension
    scenario["geometry"]["cells_per_axis"] = cells
    scenario["numerics"]["max_dt_s"] = max_dt
    if processes is not None:
        scenario["processes"] = copy.deepcopy(processes)
    if flow_off:
        scenario["transport"]["flow_um3_s"] = 0.0
        scenario["transport"]["diffusion_um2_s"] = 0.0
    return scenario


def _slug_dt(value):
    return ("%.3f" % value).replace(".", "p")


def _format(value):
    return "%.12g" % float(value)


def _append(rows, suite, backend, geometry, cells, max_dt, check, metric,
            value, limit, passed, run_path="", details=""):
    rows.append({
        "suite": suite,
        "backend": backend,
        "geometry": geometry,
        "cells_per_axis": str(cells),
        "max_dt_s": _format(max_dt),
        "check": check,
        "metric": metric,
        "value": _format(value),
        "limit": _format(limit) if limit is not None else "",
        "status": ("FAIL" if limit is not None and not passed else
                   "PASS" if limit is not None else "INFO"),
        "run_path": run_path,
        "details": details,
    })


def _load_run(run_dir, scenario):
    with (run_dir / "manifest.json").open(encoding="utf-8") as source:
        manifest = json.load(source)
    with (run_dir / "ledger.csv").open(encoding="utf-8", newline="") as source:
        ledger = list(csv.DictReader(source))
    with np.load(run_dir / "fields.npz", allow_pickle=False) as archive:
        times = np.asarray(archive["times_s"], dtype=float)
        fields = {name: np.asarray(archive[name], dtype=float) for name in STATE_FIELDS}

    expected_times = np.asarray(scenario["observations_s"], dtype=float)
    if not np.array_equal(times, expected_times):
        raise ValueError("saved times_s differ from scenario observations_s")
    expected_labels = ("old", "fresh")
    if len(ledger) != len(expected_times) * len(expected_labels):
        raise ValueError("ledger needs one row per label at every observation")
    observed_keys = set()
    for row in ledger:
        time_s = float(row["time_s"])
        label = row["label"]
        if label not in expected_labels:
            raise ValueError("unknown ledger label %s" % label)
        if not any(math.isclose(time_s, float(expected), abs_tol=1e-12)
                   for expected in expected_times):
            raise ValueError("ledger time_s differs from fields.npz times_s")
        key = (time_s, label)
        if key in observed_keys:
            raise ValueError("duplicate ledger row for %s at %s s" % key)
        observed_keys.add(key)
    expected_keys = {(float(time_s), label)
                     for time_s in expected_times for label in expected_labels}
    if observed_keys != expected_keys:
        raise ValueError("ledger labels/times do not cover the observations")
    expected_dimension = int(scenario["geometry"]["dimension"])
    expected_spatial_shape = (1,) * expected_dimension if scenario["geometry"]["mode"] == "mixed" else (
        int(scenario["geometry"]["cells_per_axis"]),
    ) * expected_dimension
    for name, array in fields.items():
        if array.shape[:2] != (len(expected_times), 2):
            raise ValueError("%s array needs time and two-label axes" % name)
        if array.shape[2:] != expected_spatial_shape:
            raise ValueError("%s has spatial shape %s, expected %s" % (
                name, array.shape[2:], expected_spatial_shape,
            ))
        if not np.all(np.isfinite(array)):
            raise ValueError("%s contains non-finite concentrations" % name)
    return {"manifest": manifest, "ledger": ledger, "times": times, "fields": fields}


def _expected_inlet(scenario, time_s, label):
    """Integrate the specified feed schedule to one observation time."""
    flow = float(scenario["transport"]["flow_um3_s"])
    start = 0.0
    amount = 0.0
    for phase in scenario["inlet"]:
        end = min(float(phase["until_s"]), time_s)
        if end > start:
            amount += flow * (end - start) * float(phase[label + "_uM"]) * 1e-3
        if time_s <= float(phase["until_s"]):
            break
        start = float(phase["until_s"])
    return amount


def _cell_volume_um3(scenario):
    geometry = scenario["geometry"]
    total = _chamber_volume_um3(scenario)
    if geometry["mode"] == "mixed":
        cells = 1
    else:
        cells = int(geometry["cells_per_axis"])
    return total / cells ** int(geometry["dimension"])


def _chamber_volume_um3(scenario):
    geometry = scenario["geometry"]
    total = (float(geometry["side_um"]) ** 2 * float(geometry["depth_um"]))
    if int(geometry["dimension"]) == 3:
        total = float(geometry["side_um"]) ** 3
    return total


def _independent_record_checks(rows, scenario, result, dose):
    """Return ledger schedule and saved-field inventory errors by observation."""
    label_index = {"old": 0, "fresh": 1}
    by_time_label = {(float(row["time_s"]), row["label"]): row for row in rows}
    amount_scale = _cell_volume_um3(scenario) * 1e-3
    maximum_schedule_error = 0.0
    maximum_field_relative = 0.0
    maximum_field_empty = 0.0
    empty_limit = dose * EMPTY_BALANCE_DOSE_FRACTION
    initial = scenario["initial_uM"]
    for time_index, time_s in enumerate(result["times"]):
        for label in label_index:
            row = by_time_label[float(time_s), label]
            expected_initial = (float(initial[label]) * _chamber_volume_um3(scenario) * 1e-3)
            expected_input = _expected_inlet(scenario, float(time_s), label)
            schedule_error = max(
                abs(float(row["initial_amol"]) - expected_initial),
                abs(float(row["in_amol"]) - expected_input),
            )
            maximum_schedule_error = max(maximum_schedule_error, schedule_error)
            available = expected_initial + expected_input
            for name in STATE_FIELDS:
                measured = float(result["fields"][name][time_index, label_index[label]].sum()) * amount_scale
                expected = float(row[name + "_amol"])
                error = abs(measured - expected)
                if available > 0.0:
                    maximum_field_relative = max(maximum_field_relative, error / available)
                else:
                    maximum_field_empty = max(maximum_field_empty, error)
    return {
        "max_schedule_dose_error_amol": maximum_schedule_error,
        "max_field_inventory_relative": maximum_field_relative,
        "max_field_inventory_empty_amol": maximum_field_empty,
        "empty_limit_amol": empty_limit,
    }


def _check_run(rows, suite, backend, geometry, cells, max_dt, run_dir,
               scenario, result):
    prefix = run_dir.name
    dose = reference_dose_amol(scenario)
    metrics = ledger_metrics(result["ledger"], dose)
    _append(rows, suite, backend, geometry, cells, max_dt, "ledger", "max_balance_relative",
            metrics["max_balance_relative"], OBSERVATION_BALANCE_LIMIT,
            metrics["max_balance_relative"] <= OBSERVATION_BALANCE_LIMIT, prefix)
    _append(rows, suite, backend, geometry, cells, max_dt, "ledger", "max_empty_balance_amol",
            metrics["max_empty_balance_amol"], metrics["empty_balance_limit_amol"],
            metrics["max_empty_balance_amol"] <= metrics["empty_balance_limit_amol"], prefix)
    _append(rows, suite, backend, geometry, cells, max_dt, "ledger", "max_outflow_partition_error_amol",
            metrics["max_outflow_partition_error_amol"], metrics["empty_balance_limit_amol"],
            metrics["max_outflow_partition_error_amol"] <= metrics["empty_balance_limit_amol"], prefix)

    independent = _independent_record_checks(result["ledger"], scenario, result, dose)
    _append(rows, suite, backend, geometry, cells, max_dt, "schedule", "max_dose_error_amol",
            independent["max_schedule_dose_error_amol"], metrics["empty_balance_limit_amol"],
            independent["max_schedule_dose_error_amol"] <= metrics["empty_balance_limit_amol"], prefix,
            "initial amount and cumulative inflow from scenario")
    _append(rows, suite, backend, geometry, cells, max_dt, "saved-fields", "max_inventory_relative",
            independent["max_field_inventory_relative"], OBSERVATION_BALANCE_LIMIT,
            independent["max_field_inventory_relative"] <= OBSERVATION_BALANCE_LIMIT, prefix,
            "sum substrate/product/uptake concentrations by label")
    _append(rows, suite, backend, geometry, cells, max_dt, "saved-fields", "max_empty_inventory_amol",
            independent["max_field_inventory_empty_amol"], independent["empty_limit_amol"],
            independent["max_field_inventory_empty_amol"] <= independent["empty_limit_amol"], prefix,
            "empty-label absolute tolerance")

    manifest = result["manifest"]
    relative = float(manifest["max_balance_relative"])
    empty = float(manifest["max_empty_balance_amol"])
    _append(rows, suite, backend, geometry, cells, max_dt, "manifest-every-step",
            "max_balance_relative", relative, MANIFEST_BALANCE_LIMIT,
            relative <= MANIFEST_BALANCE_LIMIT, prefix)
    _append(rows, suite, backend, geometry, cells, max_dt, "manifest-every-step",
            "max_empty_balance_amol", empty, metrics["empty_balance_limit_amol"],
            empty <= metrics["empty_balance_limit_amol"], prefix)
    return prefix


def _run(simulate, out_root, rows, base, suite, backend, geometry, dimension,
         cells, max_dt, processes=None, flow_off=False):
    scenario = _scenario(base, geometry, dimension, cells, max_dt,
                         processes=processes, flow_off=flow_off)
    name = "%s-%s-%s-n%02d-dt%s-%s" % (
        suite, geometry, "2d" if dimension == 2 else "3d", cells, _slug_dt(max_dt), backend,
    )
    run_dir = out_root / name
    if run_dir.exists():
        raise FileExistsError("refusing to overwrite simulation run %s" % run_dir)
    simulate(scenario, backend, run_dir)
    result = _load_run(run_dir, scenario)
    _check_run(rows, suite, backend, geometry, cells, max_dt, run_dir, scenario, result)
    result.update({"path": run_dir, "scenario": scenario, "backend": backend,
                   "geometry": geometry, "dimension": dimension, "cells": cells,
                   "max_dt": max_dt, "suite": suite})
    return result


def _compare(rows, suite, left, right, limit=None, label=""):
    error, field = max_field_difference(left["fields"], right["fields"])
    _append(rows, suite, left["backend"], left["geometry"], left["cells"], left["max_dt"],
            "field-comparison", "max_abs_%s_uM" % label if label else "max_abs_uM",
            error, limit, limit is None or error <= limit,
            str(left["path"].name) + " vs " + str(right["path"].name), "field=%s" % field)
    return error


def run_verification(out_dir, scenario_path=DEFAULT_SCENARIO):
    """Replay all protocol suites. Return detailed summary rows and overall status."""
    out_root = Path(out_dir).resolve()
    if out_root.exists() and any(out_root.iterdir()):
        raise FileExistsError("output directory must be new or empty: %s" % out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    with Path(scenario_path).open(encoding="utf-8") as source:
        base = json.load(source)
    from simulations.run import simulate

    rows = []
    spatial = {}
    for dimension in (2, 3):
        for cells in (8, 16, 32):
            for backend in BACKENDS:
                result = _run(simulate, out_root, rows, base, "spatial", backend,
                              "spatial", dimension, cells, 0.05)
                spatial[backend, dimension, cells, 0.05] = result

    temporal = {}
    for dimension in (2, 3):
        for backend in BACKENDS:
            result = _run(simulate, out_root, rows, base, "timestep", backend,
                          "spatial", dimension, 32, 0.025)
            temporal[backend, dimension] = result
            _compare(rows, "timestep-sensitivity", spatial[backend, dimension, 32, 0.05],
                     result, label="dt_sensitivity")

    for backend in BACKENDS:
        mixed = _run(simulate, out_root, rows, base, "mixed", backend,
                     "mixed", 2, 1, 0.02, processes={})
        observed_error = mixed_observation_error(mixed["times"], mixed["fields"]["substrate"])
        _append(rows, "mixed", backend, "mixed", 1, 0.02, "analytic-observations",
                "max_mixed_error_uM", observed_error, MIXED_ERROR_LIMIT_UM,
                observed_error <= MIXED_ERROR_LIMIT_UM, str(mixed["path"].name))
        every_step = float(mixed["manifest"]["max_mixed_error_uM"])
        _append(rows, "mixed", backend, "mixed", 1, 0.02, "manifest-every-step",
                "max_mixed_error_uM", every_step, MIXED_ERROR_LIMIT_UM,
                every_step <= MIXED_ERROR_LIMIT_UM, str(mixed["path"].name))

    base_dimension = int(base["geometry"]["dimension"])
    base_cells = int(base["geometry"]["cells_per_axis"])
    base_dt = float(base["numerics"]["max_dt_s"])
    if base_dimension not in (2, 3):
        raise ValueError("base geometry dimension must be 2 or 3")
    if base_cells not in (8, 16, 32):
        raise ValueError("base cells_per_axis must be one of 8, 16, or 32")
    process_defs = {
        "chemistry-only": {"conversion": {"k_s": 0.1}},
        "uptake-only": {"uptake": {"vmax_uM_s": 0.1, "km_uM": 0.5}},
        "coupled": {
            "conversion": {"k_s": 0.1},
            "uptake": {"vmax_uM_s": 0.1, "km_uM": 0.5},
        },
    }
    for process_name, process_map in process_defs.items():
        for dimension in (2, 3):
            for backend in BACKENDS:
                # The two single-process controls use a closed, uniform box.
                # The coupled run retains the labelled open pulse and wash.
                closed = process_name != "coupled"
                result = _run(simulate, out_root, rows, base, process_name, backend,
                              "spatial", dimension, base_cells, base_dt,
                              processes=process_map, flow_off=closed)
                by_label = {}
                for row in result["ledger"]:
                    by_label.setdefault(row["label"], []).append(row)
                tolerance = reference_dose_amol(result["scenario"]) * EMPTY_BALANCE_DOSE_FRACTION
                expects_product = process_name in ("chemistry-only", "coupled")
                expects_uptake = process_name in ("uptake-only", "coupled")
                maximum_product = max(float(row["product_amol"]) for row in result["ledger"])
                maximum_uptake = max(float(row["uptake_amol"]) for row in result["ledger"])
                maximum_converted = max(float(row["converted_amol"]) for row in result["ledger"])
                _append(rows, process_name, backend, "%dd" % dimension, base_cells, base_dt,
                        "process-attribution", "max_product_amol", maximum_product, tolerance,
                        maximum_product > tolerance if expects_product else maximum_product <= tolerance,
                        result["path"].name, "conversion enabled=%s" % expects_product)
                _append(rows, process_name, backend, "%dd" % dimension, base_cells, base_dt,
                        "process-attribution", "max_uptake_amol", maximum_uptake, tolerance,
                        maximum_uptake > tolerance if expects_uptake else maximum_uptake <= tolerance,
                        result["path"].name, "uptake enabled=%s" % expects_uptake)
                _append(rows, process_name, backend, "%dd" % dimension, base_cells, base_dt,
                        "process-attribution", "max_converted_amol", maximum_converted, tolerance,
                        maximum_converted > tolerance if expects_product else maximum_converted <= tolerance,
                        result["path"].name, "conversion enabled=%s" % expects_product)

                converted_error = 0.0
                for label_rows in by_label.values():
                    for row in label_rows:
                        inventory = float(row["product_amol"]) + float(row["out_product_amol"])
                        converted_error = max(
                            converted_error, abs(float(row["converted_amol"]) - inventory),
                        )
                _append(rows, process_name, backend, "%dd" % dimension, base_cells, base_dt,
                        "process-attribution", "max_converted_inventory_error_amol",
                        converted_error, tolerance, converted_error <= tolerance,
                        result["path"].name,
                        "converted = retained product + discharged product, by label")
                max_input = max(float(row["in_amol"]) for row in result["ledger"])
                max_output = max(float(row["out_amol"]) for row in result["ledger"])
                boundary_value = (max_input if closed else min(max_input, max_output))
                boundary_pass = (boundary_value <= tolerance if closed
                                 else boundary_value > tolerance)
                _append(rows, process_name, backend, "%dd" % dimension, base_cells, base_dt,
                        "process-attribution", "boundary_exchange_amol", boundary_value,
                        tolerance, boundary_pass, result["path"].name,
                        "closed box" if closed else "open flow requires inlet and outlet")

    for backend in BACKENDS:
        plane = spatial[backend, 2, 32, 0.05]
        volume = spatial[backend, 3, 32, 0.05]
        plane_fields = plane["fields"]
        volume_depth_mean = {name: depth_average(array) for name, array in volume["fields"].items()}
        error, field = max_field_difference(plane_fields, volume_depth_mean)
        _append(rows, "depth-reduction", backend, "2d-vs-3d-depth-mean", 32, 0.05,
                "field-comparison", "max_abs_uM", error, SPATIAL_ERROR_LIMIT_UM,
                error <= SPATIAL_ERROR_LIMIT_UM,
                plane["path"].name + " vs depth mean of " + volume["path"].name,
                "field=%s; both labels, all observations/cells" % field)

    for dimension in (2, 3):
        for backend in BACKENDS:
            _compare(rows, "backend-comparison",
                     spatial["reference", dimension, 32, 0.05],
                     spatial["fipy", dimension, 32, 0.05],
                     limit=SPATIAL_ERROR_LIMIT_UM,
                     label="reference_vs_fipy")

    for dimension in (2, 3):
        for backend in BACKENDS:
            for coarse_n, fine_n in ((8, 16), (16, 32)):
                coarse_result = spatial[backend, dimension, coarse_n, 0.05]
                fine_result = spatial[backend, dimension, fine_n, 0.05]
                averaged = {name: block_average(array, fine_n // coarse_n, dimension)
                            for name, array in fine_result["fields"].items()}
                block_error, field = max_field_difference(coarse_result["fields"], averaged)
                _append(rows, "mesh-sensitivity", backend, "%dd" % dimension, coarse_n, 0.05,
                        "block-average", "max_abs_%d_vs_%d_uM" % (coarse_n, fine_n),
                        block_error, None, True,
                        coarse_result["path"].name + " vs averaged " + fine_result["path"].name,
                        "field=%s" % field)

    summary_path = out_root / "summary.csv"
    with summary_path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=SUMMARY_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows, not any(row["status"] == "FAIL" for row in rows), summary_path


def print_summary(rows, summary_path, stream=sys.stdout):
    """Print one quantitative line per run or comparison; keep details in CSV."""
    groups = {}
    for row in rows:
        key = (row["suite"], row["backend"], row["geometry"], row["cells_per_axis"],
               row["max_dt_s"], row["run_path"])
        group = groups.setdefault(key, {
            "status": "INFO", "balance": "", "empty": "", "results": {},
        })
        if row["status"] == "FAIL":
            group["status"] = "FAIL"
        elif row["status"] == "PASS" and group["status"] != "FAIL":
            group["status"] = "PASS"
        value = row["value"]
        if row["metric"] in ("max_balance_relative", "max_inventory_relative"):
            group["balance"] = max(float(group["balance"] or 0), float(value))
        if row["metric"] in ("max_empty_balance_amol", "max_empty_inventory_amol"):
            group["empty"] = max(float(group["empty"] or 0), float(value))
        if (row["check"] in ("field-comparison", "block-average", "analytic-observations")
                or row["metric"] in ("max_product_amol", "max_uptake_amol",
                                     "max_converted_inventory_error_amol",
                                     "boundary_exchange_amol")):
            group["results"][row["metric"]] = value
    headers = ("suite", "backend", "geometry", "n", "max_dt_s", "max_balance_rel",
               "max_empty_amol", "key_results", "status")
    printable = []
    for key, group in groups.items():
        suite, backend, geometry, cells, max_dt, _run_path = key
        def display(value):
            return _format(value) if value != "" else "—"
        results = ", ".join("%s=%s" % item for item in group["results"].items()) or "—"
        printable.append((suite, backend, geometry, cells, max_dt,
                          display(group["balance"]), display(group["empty"]),
                          results, group["status"]))
    widths = [max(len(headers[i]), max((len(item[i]) for item in printable), default=0))
              for i in range(len(headers))]
    fmt = "  ".join("{:<%d}" % width for width in widths)
    print(fmt.format(*headers), file=stream)
    print(fmt.format(*("-" * width for width in widths)), file=stream)
    for item in printable:
        print(fmt.format(*item), file=stream)
    print("\nDetailed CSV: %s" % summary_path, file=stream)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path,
                        help="new or empty directory for run outputs and summary.csv")
    parser.add_argument("--scenario", type=Path, default=DEFAULT_SCENARIO,
                        help="shared scenario JSON (default: %(default)s)")
    args = parser.parse_args(argv)
    try:
        rows, passed, summary_path = run_verification(args.out, args.scenario)
    except Exception as exc:
        print("verification could not complete: %s" % exc, file=sys.stderr)
        return 2
    print_summary(rows, summary_path)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
