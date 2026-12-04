"""Finite-grid calibration and immutable scoring for fresh_challenge.

Test covariates are response-free protocol inputs. Only score opens the sealed
response file. These routines never infer a missing measurement or unit.
"""
from __future__ import annotations

import itertools
import math
from pathlib import Path
import time

from . import fresh_challenge as core
from simulations.surface import LABELS, simulate

PARAMETERS = tuple(sorted(core.PARAMETERS))


def covariates(preparation):
    return {k: v for k, v in preparation.items() if k != "technical_reads"}


def _index(units):
    result, groups = {}, set()
    for unit in units:
        pid, group = unit["preparation_id"], unit["independent_group_id"]
        if pid in result or group in groups:
            raise ValueError("duplicate independent preparation in expected units")
        result[pid] = unit
        groups.add(group)
    return result


def _matched(units, expected):
    if _index([covariates(p) for p in units]) != _index(expected):
        raise ValueError("preparation covariates or required denominator differ from protocol")


def _value(quantity):
    return quantity["value"]


def _threshold(protocol, name):
    q = protocol.get(name)
    if q is None:
        return None
    value = core._quantity(q, name, protocol["provenance"])
    if q["unit"] != "fraction":
        raise ValueError("retention threshold must use fraction units")
    if protocol["kind"] == "empirical" and q["origin"] not in {"measured", "source_reported", "derived"}:
        raise ValueError("empirical threshold needs measurement-based justification")
    return value


def _grid(protocol):
    ranges = protocol.get("parameter_ranges", {})
    if not isinstance(ranges, dict) or set(ranges) - set(PARAMETERS) or len(ranges) > 5:
        raise ValueError("at most five existing parameters may vary")
    if protocol["kind"] == "empirical":
        eligibility = protocol.get("eligibility", {})
        if eligibility.get("approved") is not True or not eligibility.get("basis"):
            raise ValueError("empirical calibration requires documented eligibility")
        provenance = protocol.get("parameter_provenance", {})
        if set(provenance) != set(PARAMETERS):
            raise ValueError("empirical parameters need source provenance")
        for name in PARAMETERS:
            item = protocol["provenance"].get(provenance[name], {})
            if item.get("origin") not in {"measured", "source_reported"}:
                raise ValueError("empirical parameters need measurement/source provenance")
            if name in ranges and item.get("origin") == "measured":
                raise ValueError("directly measured parameters must remain fixed")
    axes = []
    for name in PARAMETERS:
        if name not in ranges:
            axes.append([protocol["parameters"][name]])
            continue
        spec = ranges[name]
        if not isinstance(spec, dict) or set(spec) != {"lower", "upper", "origin", "provenance_id"}:
            raise ValueError("parameter range needs bounds, origin and provenance")
        lo = core._finite(spec["lower"], name + ".lower")
        hi = core._finite(spec["upper"], name + ".upper")
        if lo > hi or spec["provenance_id"] not in protocol["provenance"]:
            raise ValueError("unordered or unreferenced parameter bounds")
        if spec["origin"] not in {"measured", "source_reported", "assumed"}:
            raise ValueError("unsupported parameter range origin")
        if protocol["kind"] == "empirical" and spec["origin"] == "assumed":
            raise ValueError("empirical ranges cannot be assumed")
        if protocol["provenance"][spec["provenance_id"]].get("origin") != spec["origin"]:
            raise ValueError("parameter bound origin contradicts its provenance")
        mid = math.exp((math.log(lo) + math.log(hi)) / 2) if lo > 0 else (lo + hi) / 2
        axes.append(sorted(set([lo, mid, hi])))
    return [dict(zip(PARAMETERS, values)) for values in itertools.product(*axes)]


def _scenario(unit, parameters):
    volume = _value(unit["volume_um3"])
    scale = volume * .001
    inlet = [{"until_s": _value(p["until_s"]), **{k: _value(p[k]) for k in LABELS}}
             for p in unit["phases"]]
    return {"volume_um3": volume, "flow_um3_s": _value(unit["flow_um3_s"]), **parameters,
            "initial_uM": {k: _value(unit["pre_state"][k]["bulk"]) / scale for k in LABELS},
            "initial_wall_uM": {k: _value(unit["pre_state"][k]["wall"]) / scale for k in LABELS},
            "inlet": inlet, "observations_s": sorted({0., _value(unit["observation_s"]),
                                                       *[p["until_s"] for p in inlet]}),
            "max_dt_s": .005}


def _predict(unit, parameters, balance_tolerance):
    start, cpu = time.perf_counter(), time.process_time()
    result = simulate(_scenario(unit, parameters))
    if result["manifest"]["max_balance_amol"] > balance_tolerance:
        raise ArithmeticError("prediction violates label balance")
    row = core._at(result, "fresh_A", _value(unit["observation_s"]))
    dose = _value(unit["dose_amol"])
    return {"preparation_id": unit["preparation_id"], "history": unit["history"],
            "predicted_wall_amol": row["wall_amol"], "predicted_dose_amol": dose,
            "predicted_retention": row["wall_amol"] / dose,
            "actual_steps": result["manifest"]["intervals"], "ledger": result["ledger"],
            "max_balance_amol": result["manifest"]["max_balance_amol"],
            "elapsed_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu}


def _observations(dataset):
    result = {}
    for p in dataset["preparations"]:
        # Validation has already required every technical read at the endpoint.
        values = [_value(r["wall_amol"]) for r in p["technical_reads"]]
        wall = math.fsum(values) / len(values)
        result[p["preparation_id"]] = {"history": p["history"], "wall_amol": wall,
                                      "retention": wall / _value(p["dose_amol"])}
    return result


def _equal_history_mean(values, observations, histories):
    if not histories or len(histories) != len(set(histories)):
        raise ValueError("histories must be unique for equal-history weighting")
    means = []
    for history in histories:
        group = [values[pid] for pid, row in observations.items() if row["history"] == history]
        if not group:
            raise ValueError("missing predeclared history; no reduced-denominator mean")
        means.append(math.fsum(group) / len(group))
    return math.fsum(means) / len(means)


def _sidecar(lock_path):
    return lock_path.with_suffix(lock_path.suffix + ".sha256")


def lock(calibration_path: Path, protocol_path: Path, out: Path) -> None:
    started, cpu_start = time.perf_counter(), time.process_time()
    protocol, protocol_raw = core._read_json(protocol_path)
    core.validate_protocol(protocol)
    calibration, calibration_raw = core._read_json(calibration_path)
    core.validate_dataset(calibration, protocol, role="calibration")
    expected_cal = protocol.get("expected_calibration_units")
    if not expected_cal:
        raise ValueError("protocol must predeclare calibration covariates and units")
    _matched(calibration["preparations"], expected_cal)
    expected_test = protocol["expected_test"]["units"]
    for unit in expected_test:
        core.validate_covariates(unit, protocol["provenance"])
    cal_groups = {p["independent_group_id"] for p in expected_cal}
    test_groups = {p["independent_group_id"] for p in expected_test}
    if cal_groups & test_groups or set(_index(expected_cal)) & set(_index(expected_test)):
        raise ValueError("calibration and test share an independent unit")
    histories = protocol["aggregation"]["calibration_histories"]
    if set(p["history"] for p in expected_cal) != set(histories):
        raise ValueError("calibration histories differ from predeclared set")
    # The reference mean must refer to the same elapsed wash duration.
    def wash_duration(unit):
        challenge_ends = [_value(p["until_s"]) for p in unit["phases"] if _value(p["fresh_A"]) > 0]
        if not challenge_ends:
            raise ValueError("a fresh challenge is required for every scored unit")
        return _value(unit["observation_s"]) - max(challenge_ends)
    wash_times = {wash_duration(u) for u in expected_cal + expected_test}
    if len(wash_times) != 1:
        raise ValueError("baseline requires the same wash duration for all units")
    grid = _grid(protocol)
    if protocol["kind"] == "empirical":
        def measured_tree(value):
            if isinstance(value, dict):
                if {"value", "unit", "origin", "provenance_id"}.issubset(value):
                    if value["origin"] not in {"measured", "source_reported", "derived"}:
                        raise ValueError("empirical covariates and outcomes cannot be assumed or fitted")
                else:
                    for child in value.values(): measured_tree(child)
            elif isinstance(value, list):
                for child in value: measured_tree(child)
        measured_tree(expected_cal)
        measured_tree(expected_test)
        measured_tree(calibration["preparations"])
    cal_threshold = _threshold(protocol, "calibration_threshold")
    _threshold(protocol, "test_threshold")
    observations = _observations(calibration)
    baseline = _equal_history_mean({pid: row["retention"] for pid, row in observations.items()}, observations, histories)
    core._new_output(out)
    # Copies have no path to the response file. Preserve exact protocol input bytes.
    (out / "protocol.json").write_bytes(protocol_raw)
    (out / "calibration.json").write_bytes(calibration_raw)
    points = []
    budget = min(protocol["grid"]["cpu_seconds"], core.MAX_CPU_SECONDS)
    for parameters in grid:
        if time.process_time() - cpu_start >= budget:
            break
        point = {"parameters": parameters, "status": "failed"}
        try:
            predictions = []
            for unit in expected_cal:
                if time.process_time() - cpu_start >= budget:
                    raise TimeoutError("CPU budget reached during grid point")
                predictions.append(_predict(unit, parameters, protocol["numerical"]["balance_amol"]))
                if time.process_time() - cpu_start >= budget:
                    raise TimeoutError("CPU budget reached after solve; point not admitted")
            errors = {p["preparation_id"]: abs(p["predicted_retention"] - observations[p["preparation_id"]]["retention"])
                      for p in predictions}
            point.update(status="computed", calibration_mae=_equal_history_mean(errors, observations, histories),
                         calibration_predictions=predictions)
        except (ValueError, ArithmeticError, TimeoutError) as exc:
            point["failure"] = str(exc)
        points.append(point)
        # Persist every completed point, including failures, before another run.
        core._write_json(out / "grid.json", points)
    complete = len(points) == len(grid) and all(p["status"] == "computed" for p in points)
    valid = [p for p in points if p["status"] == "computed"]
    if not complete or not valid:
        core._write_json(out / "incomplete.json", {"status": "incomplete_grid_no_lock", "planned": len(grid),
                          "attempted": len(points), "cpu_seconds": time.process_time()-cpu_start})
        raise ArithmeticError("grid incomplete; saved points, no predictive lock issued")
    chosen = min(valid, key=lambda p: (p["calibration_mae"], tuple(p["parameters"][k] for k in PARAMETERS)))
    compatible = [p for p in valid if cal_threshold is not None and p["calibration_mae"] <= cal_threshold]
    selected_vectors = [chosen] + [p for p in compatible if p is not chosen]
    forecasts = []
    for point in selected_vectors:
        if time.process_time() - cpu_start >= budget:
            core._write_json(out / "incomplete.json", {"status": "forecast_budget_exhausted_no_lock"})
            raise ArithmeticError("forecast CPU budget exhausted; no lock issued")
        predicted = []
        for unit in expected_test:
            if time.process_time() - cpu_start >= budget:
                core._write_json(out / "incomplete.json", {"status": "forecast_budget_exhausted_no_lock"})
                raise ArithmeticError("forecast CPU budget exhausted; no lock issued")
            predicted.append(_predict(unit, point["parameters"], protocol["numerical"]["balance_amol"]))
            if time.process_time() - cpu_start >= budget:
                core._write_json(out / "incomplete.json", {"status": "forecast_budget_exhausted_no_lock"})
                raise ArithmeticError("forecast CPU budget exhausted after solve; no lock issued")
        forecasts.append({"parameters": point["parameters"], "predictions": predicted})
    locked = {"schema": "fresh-challenge-lock/1", "kind": protocol["kind"],
              "protocol_sha256": core.sha256_bytes(protocol_raw), "calibration_sha256": core.sha256_bytes(calibration_raw),
              "expected_test_sha256": protocol["expected_test"]["sha256"],
              "expected_test_covariates": expected_test, "calibration_groups": sorted(cal_groups),
              "parameters": chosen["parameters"], "calibration_mae": chosen["calibration_mae"],
              "baseline_retention": baseline, "predictions": forecasts[0]["predictions"],
              "compatible_grid_forecasts": [f for f in forecasts if any(f["parameters"] == p["parameters"] for p in compatible)],
              "compatible_parameter_vectors": [p["parameters"] for p in compatible],
              "grid_points": len(points), "grid_complete": complete,
              "calibration_threshold": cal_threshold, "test_threshold": _threshold(protocol, "test_threshold"),
              "parameter_tie_order": list(PARAMETERS),
              "scope": "finite grid only; compatible spread is sensitivity, not a confidence interval",
              "test_responses_opened": False}
    core._write_json(out / "lock.json", locked)
    _sidecar(out / "lock.json").write_text(core.sha256_file(out / "lock.json") + "\n", encoding="utf-8", newline="\n")
    files = [out / name for name in ("lock.json", "lock.json.sha256", "protocol.json", "calibration.json", "grid.json")]
    core._write_json(out / "manifest.json", core._manifest(protocol_path, "lock", started, cpu_start, files, extra={
        "calibration_sha256": core.sha256_bytes(calibration_raw), "lock_sha256": core.sha256_file(out / "lock.json"),
        "source_hashes": {str(p.name): core.sha256_file(p) for p in (Path(__file__), Path(core.__file__))},
        "test_responses_opened": False, "cpu_budget_seconds": budget}))


def score(locked_path: Path, test_path: Path, out: Path) -> None:
    started, cpu_start = time.perf_counter(), time.process_time()
    locked, raw = core._read_json(locked_path)
    expected_lock = _sidecar(locked_path).read_text(encoding="utf-8").strip()
    if expected_lock != core.sha256_bytes(raw):
        raise ValueError("locked forecast hash mismatch")
    protocol_path = locked_path.parent / "protocol.json"
    protocol, protocol_raw = core._read_json(protocol_path)
    core.validate_protocol(protocol)
    if locked.get("schema") != "fresh-challenge-lock/1" or locked.get("protocol_sha256") != core.sha256_bytes(protocol_raw):
        raise ValueError("locked protocol hash mismatch")
    if core.sha256_file(locked_path.parent / "calibration.json") != locked["calibration_sha256"]:
        raise ValueError("locked calibration hash mismatch")
    test_raw = test_path.read_bytes()
    if core.sha256_bytes(test_raw) != locked["expected_test_sha256"] or locked["expected_test_sha256"] != protocol["expected_test"]["sha256"]:
        raise ValueError("sealed test-file hash mismatch")
    test, _ = core._read_json(test_path)
    core.validate_dataset(test, protocol, role="test")
    _matched(test["preparations"], locked["expected_test_covariates"])
    if locked["expected_test_covariates"] != protocol["expected_test"]["units"]:
        raise ValueError("test covariates differ from protocol")
    if set(locked["calibration_groups"]) & {p["independent_group_id"] for p in test["preparations"]}:
        raise ValueError("independent group crosses calibration/test")
    observations = _observations(test)
    predictions = {p["preparation_id"]: p for p in locked["predictions"]}
    if set(predictions) != set(observations) or len(predictions) != len(locked["predictions"]):
        raise ValueError("prediction/test denominator mismatch")
    rows = []
    for pid in sorted(predictions):
        pred, observed = predictions[pid], observations[pid]
        rows.append({"preparation_id": pid, "history": observed["history"],
                     "observed_wall_amol": observed["wall_amol"], "observed_retention": observed["retention"],
                     "predicted_wall_amol": pred["predicted_wall_amol"], "predicted_retention": pred["predicted_retention"],
                     "absolute_wall_error_amol": abs(pred["predicted_wall_amol"]-observed["wall_amol"]),
                     "absolute_fractional_error": abs(pred["predicted_retention"]-observed["retention"]),
                     "baseline_retention": locked["baseline_retention"],
                     "baseline_fractional_error": abs(locked["baseline_retention"]-observed["retention"])})
    mean = lambda key: math.fsum(r[key] for r in rows) / len(rows)
    mae = mean("absolute_fractional_error")
    threshold = locked["test_threshold"]
    verdict = "no_threshold_no_verdict" if threshold is None else ("within_threshold" if mae <= threshold else "outside_threshold")
    result = {"schema": "fresh-challenge-score/1", "kind": locked["kind"], "n_independent_preparations": len(rows),
              "n_technical_reads": sum(len(p["technical_reads"]) for p in test["preparations"]),
              "model_mae_fractional_retention": mae, "model_mae_wall_amol": mean("absolute_wall_error_amol"),
              "baseline_mae_fractional_retention": mean("baseline_fractional_error"),
              "threshold": threshold, "verdict": verdict, "denominator_complete": True,
              "lock_sha256": core.sha256_bytes(raw), "test_sha256": core.sha256_bytes(test_raw),
              "parameters_refit": False, "scope": "synthetic interface check" if locked["kind"] == "synthetic" else "held-out series evaluation"}
    core._new_output(out)
    core._write_csv(out / "score.csv", rows)
    core._write_json(out / "score.json", result)
    files = [out / "score.csv", out / "score.json"]
    core._write_json(out / "manifest.json", core._manifest(protocol_path, "score", started, cpu_start, files, extra={
        "lock_sha256": core.sha256_bytes(raw), "test_sha256": core.sha256_bytes(test_raw), "parameters_refit": False}))
