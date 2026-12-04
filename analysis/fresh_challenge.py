"""Validated, replayable analysis interface for the frozen fresh-A challenge.

This module deliberately keeps the shared-site integrator in
``simulations.surface``. Empirical locks are refused until an eligible dataset
and sourced parameter ranges are supplied; the checked-in protocol exercises
only the declared synthetic C-0009 branch.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

from simulations.surface import LABELS, simulate

PARAMETERS = tuple(sorted(("capacity_uM", "kon_A_uM_inv_s", "kon_B_uM_inv_s", "koff_A_s", "koff_B_s")))
HISTORIES = ("A_then_B", "B_then_A", "simultaneous")
ALL_HISTORIES = (*HISTORIES,"A_only","B_only","unprepared")
MAX_CPU_SECONDS = 7200.0


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _read_json(path: Path) -> tuple[dict[str, Any], bytes]:
    raw = path.read_bytes()
    if b"\r" in raw:
        raise ValueError(f"{path}: JSON inputs must use explicit LF line endings")
    try:
        def unique_object(pairs):
            result={}
            for key,value in pairs:
                if key in result: raise ValueError(f"duplicate JSON key {key!r}")
                result[key]=value
            return result
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: invalid UTF-8 JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path}: top level must be an object")
    return value, raw


def _finite(value: Any, where: str, *, nonnegative: bool = True) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{where}: expected a finite number")
    if nonnegative and value < 0:
        raise ValueError(f"{where}: must be nonnegative")
    return float(value)


def _keys(obj: dict[str, Any], required: set[str], where: str, optional: set[str] = frozenset()) -> None:
    if not isinstance(obj, dict):
        raise ValueError(f"{where}: expected object")
    missing, extra = required - set(obj), set(obj) - required - optional
    if missing or extra:
        raise ValueError(f"{where}: missing keys {sorted(missing)}, unexpected keys {sorted(extra)}")


def _quantity(q: Any, where: str, provenance: dict[str, Any], *, nullable: bool = False) -> float | None:
    if q is None and nullable:
        return None
    if not isinstance(q, dict):
        raise ValueError(f"{where}: quantity must be an object" + (" or null" if nullable else ""))
    _keys(q, {"value", "unit", "origin", "provenance_id"}, where)
    value = _finite(q["value"], f"{where}.value")
    if not isinstance(q["unit"], str) or not q["unit"]:
        raise ValueError(f"{where}.unit: required nonempty unit")
    if q["origin"] not in {"measured", "source_reported", "derived", "fitted", "assumed"}:
        raise ValueError(f"{where}.origin: unsupported origin")
    if q["provenance_id"] not in provenance:
        raise ValueError(f"{where}: unknown provenance_id {q['provenance_id']!r}")
    if provenance[q["provenance_id"]].get("origin") != q["origin"]:
        raise ValueError(f"{where}: value origin differs from referenced provenance")
    return value


def _quantity_unit(q: Any, where: str, provenance: dict[str, Any], expected: str) -> float:
    value = _quantity(q, where, provenance)
    assert value is not None
    if q["unit"] != expected:
        raise ValueError(f"{where}: unit must be {expected!r}, got {q['unit']!r}")
    return value


def _covariates(p: dict[str, Any]) -> dict[str, Any]:
    """Outcome-free fields which must match the protocol-locked test design."""
    return {key: p[key] for key in ("preparation_id", "independent_group_id", "history", "volume_um3", "flow_um3_s",
                                     "pre_state", "phases", "dose_amol", "observation_s")}


def validate_protocol(protocol: dict[str, Any]) -> None:
    _keys(protocol, {"schema", "protocol_id", "kind", "parameters", "parameter_provenance", "numeric_provenance_id", "histories", "expected_test", "expected_calibration_units",
                     "parameter_ranges", "calibration_threshold", "test_threshold", "grid", "numerical", "aggregation",
                     "measurement_design", "provenance"}, "protocol", {"eligibility", "parameter_provenance"})
    if protocol["schema"] != "fresh-challenge-protocol/1" or protocol["kind"] not in {"synthetic", "empirical"}:
        raise ValueError("protocol schema or kind is unsupported")
    if not isinstance(protocol["protocol_id"], str) or not protocol["protocol_id"]:
        raise ValueError("protocol_id must be nonempty")
    if not isinstance(protocol["provenance"], dict) or not protocol["provenance"]:
        raise ValueError("protocol must provide provenance for numeric constants")
    for pid, item in protocol["provenance"].items():
        if not isinstance(pid, str) or not isinstance(item, dict) or not item.get("origin") or not item.get("locator"):
            raise ValueError(f"protocol provenance {pid!r} needs origin and locator")
    if protocol["numeric_provenance_id"] not in protocol["provenance"] or set(protocol["parameter_provenance"]) != set(PARAMETERS):
        raise ValueError("every fixed numeric parameter and protocol constant needs an explicit provenance mapping")
    if any(pid not in protocol["provenance"] for pid in protocol["parameter_provenance"].values()):
        raise ValueError("unknown parameter provenance mapping")
    params = protocol["parameters"]
    _keys(params, set(PARAMETERS), "protocol.parameters")
    for name, value in params.items():
        _finite(value, f"protocol.parameters.{name}")
    if protocol["kind"] == "synthetic" and params != {"capacity_uM": 1.0, "kon_A_uM_inv_s": 0.8,
            "kon_B_uM_inv_s": 0.4, "koff_A_s": 0.05, "koff_B_s": 0.2}:
        raise ValueError("synthetic parameter vector must remain the C-0009 vector")
    if not isinstance(protocol["histories"], dict) or not set(HISTORIES).issubset(protocol["histories"]):
        raise ValueError("protocol must define the three primary histories")
    for history, spec in protocol["histories"].items():
        _keys(spec, {"phases", "observation_s", "pre_challenge_s"}, f"histories.{history}")
        _finite(spec["observation_s"], f"{history}.observation_s")
        _finite(spec["pre_challenge_s"], f"{history}.pre_challenge_s")
        if not isinstance(spec["phases"], list) or not spec["phases"]:
            raise ValueError(f"{history}.phases must be a nonempty array")
        end = 0.0
        for i, phase in enumerate(spec["phases"]):
            _keys(phase, {"until_s", "role", *LABELS}, f"{history}.phases[{i}]")
            t = _finite(phase["until_s"], f"{history}.phases[{i}].until_s")
            if t <= end:
                raise ValueError(f"{history}: phase boundaries must increase")
            if phase["role"] not in {"prepare", "wash", "challenge"}:
                raise ValueError(f"{history}: invalid phase role")
            for label in LABELS:
                _finite(phase[label], f"{history}.phases[{i}].{label}")
            end = t
        if protocol["kind"] == "synthetic" and not any(p["until_s"] == 5.0 for p in spec["phases"]):
            raise ValueError(f"{history}: exact 5 s boundary is required")
    if protocol["kind"] == "synthetic":
        fixed_feeds = {"A_then_B": [(1., 0.), (0., 1.)],
                       "B_then_A": [(0., 1.), (1., 0.)],
                       "simultaneous": [(.5, .5), (.5, .5)]}
        if set(protocol["histories"]) != set(HISTORIES):
            raise ValueError("synthetic history set must remain C-0009")
        for history, feeds in fixed_feeds.items():
            phases = [{"until_s": end, "role": "prepare", "old_A": a, "old_B": b, "fresh_A": 0.}
                      for end, (a, b) in zip((5., 10.), feeds)]
            phases.extend([{ "until_s": 15., "role": "wash", "old_A": 0., "old_B": 0., "fresh_A": 0.},
                           { "until_s": 17., "role": "challenge", "old_A": 0., "old_B": 0., "fresh_A": 1.},
                           { "until_s": 30., "role": "wash", "old_A": 0., "old_B": 0., "fresh_A": 0.}])
            if protocol["histories"][history] != {"phases": phases, "observation_s": 30., "pre_challenge_s": 15.}:
                raise ValueError("synthetic phases and time origins must remain C-0009")
    expected = protocol["expected_test"]
    _keys(expected, {"sha256", "units"}, "expected_test")
    if not isinstance(expected["sha256"], str) or len(expected["sha256"]) != 64:
        raise ValueError("expected_test.sha256 must be a SHA-256 digest")
    if not isinstance(expected["units"], list) or not expected["units"]:
        raise ValueError("expected_test.units must be a nonempty predeclared list")
    ids = set()
    for unit in expected["units"]:
        if not isinstance(unit,dict) or not {"preparation_id","history"}.issubset(unit):
            raise ValueError("expected test units must be full flat covariate objects")
        if unit["history"] != "B_then_A" or unit["preparation_id"] in ids:
            raise ValueError("expected test units must be unique B_then_A preparations")
        validate_covariates(unit,protocol["provenance"])
        ids.add(unit["preparation_id"])
    cal_units = protocol["expected_calibration_units"]
    if not isinstance(cal_units, list) or not cal_units: raise ValueError("expected calibration units must be predeclared")
    cal_ids=set(); cal_histories=set()
    for unit in cal_units:
        if not isinstance(unit,dict) or not {"preparation_id","history"}.issubset(unit):
            raise ValueError("expected calibration units must be full flat covariate objects")
        if unit["preparation_id"] in cal_ids or unit["history"] not in {"A_then_B","simultaneous","A_only","B_only","unprepared"}:
            raise ValueError("calibration unit IDs/histories invalid or duplicated")
        validate_covariates(unit,protocol["provenance"])
        cal_ids.add(unit["preparation_id"]);cal_histories.add(unit["history"])
    if not {"A_then_B","simultaneous"}.issubset(cal_histories): raise ValueError("calibration requires A_then_B and simultaneous")
    if cal_ids.intersection(ids): raise ValueError("calibration/test preparation IDs overlap")
    ranges=protocol["parameter_ranges"]
    if not isinstance(ranges,dict) or len(ranges)>5 or set(ranges)-set(PARAMETERS): raise ValueError("parameter_ranges may name at most five existing parameters")
    for name,rng in ranges.items():
        _keys(rng,{"lower","upper","origin","provenance_id"},f"parameter_ranges.{name}")
        lo,hi=_finite(rng["lower"],name),_finite(rng["upper"],name)
        allowed_origins={"measured","source_reported"} | ({"assumed"} if protocol["kind"]=="synthetic" else set())
        if hi<lo or rng["origin"] not in allowed_origins or rng["provenance_id"] not in protocol["provenance"]:
            raise ValueError(f"{name}: range must have sourced nonnegative ordered bounds")
    for name in ("calibration_threshold","test_threshold"):
        threshold=protocol[name]
        if threshold is not None:
            _quantity_unit(threshold,name,protocol["provenance"],"fraction")
    if protocol["kind"]=="empirical":
        if protocol.get("eligibility",{}).get("approved") is not True or not protocol["eligibility"].get("basis"):
            raise ValueError("empirical analysis requires an explicit eligibility approval and basis")
        if set(protocol.get("parameter_provenance",{}))!=set(PARAMETERS): raise ValueError("empirical protocol needs provenance for all five parameters")
    _keys(protocol["grid"], {"multipliers", "max_unknown_parameters", "cpu_seconds"}, "grid")
    if protocol["grid"]["multipliers"] != [0.5, 1.0, 2.0] or protocol["grid"]["max_unknown_parameters"] != 5:
        raise ValueError("grid must be the frozen three-point, five-parameter design")
    if protocol["grid"]["cpu_seconds"] != MAX_CPU_SECONDS:
        raise ValueError("parameter exploration CPU limit must be 7200 s")
    _keys(protocol["numerical"], {"balance_amol", "restart_amol", "contrast_factor", "requested_steps_s"}, "numerical")
    for key in ("balance_amol", "restart_amol", "contrast_factor"):
        _finite(protocol["numerical"][key], f"numerical.{key}")
    if protocol["numerical"]!={"balance_amol":2e-10,"restart_amol":1e-10,"contrast_factor":10.0,"requested_steps_s":[0.01,0.005]}:
        raise ValueError("pilot requested steps must be 0.01 and 0.005 s")
    _keys(protocol["aggregation"], {"calibration_histories", "test_history", "technical_read_rule", "missing_policy"}, "aggregation")
    agg=protocol["aggregation"]
    _keys(agg,{"calibration_histories","test_history","technical_read_rule","missing_policy"},"aggregation")
    if agg["test_history"]!="B_then_A" or agg["technical_read_rule"]!="mean_wall_then_divide_by_unit_dose" or agg["missing_policy"]!="incomplete_no_subset_score":
        raise ValueError("aggregation differs from frozen protocol")
    if len(agg["calibration_histories"])!=len(set(agg["calibration_histories"])) or not {"A_then_B","simultaneous"}.issubset(agg["calibration_histories"]) or set(agg["calibration_histories"])!=cal_histories:
        raise ValueError("calibration history set must equal the predeclared unit set")
    _keys(protocol["measurement_design"], {"pairs", "formula"}, "measurement_design")
    if protocol["measurement_design"]["pairs"] != [["A_then_B", "B_then_A"], ["A_then_B", "simultaneous"], ["B_then_A", "simultaneous"]]:
        raise ValueError("all three pairwise contrasts must be listed")


def validate_dataset(dataset: dict[str, Any], protocol: dict[str, Any], *, role: str) -> None:
    _keys(dataset, {"schema", "dataset_id", "protocol_id", "split", "source", "provenance", "preparations"}, "dataset")
    if dataset["schema"] != "fresh-challenge-data/1" or dataset["protocol_id"] != protocol["protocol_id"]:
        raise ValueError("dataset schema/protocol_id mismatch")
    if dataset["split"] != role:
        raise ValueError(f"expected {role} dataset, found {dataset['split']!r}")
    _keys(dataset["source"], {"source_id","uri_or_citation","sha256","reading_level"}, "source")
    if not all(isinstance(dataset["source"][k],str) and dataset["source"][k] for k in ("source_id","uri_or_citation","reading_level")):
        raise ValueError("source ID, citation and reading level must be nonempty strings")
    if dataset["source"]["sha256"] is not None and (not isinstance(dataset["source"]["sha256"],str) or len(dataset["source"]["sha256"])!=64):
        raise ValueError("source sha256 must be a digest or null")
    if not isinstance(dataset["provenance"], dict) or not dataset["provenance"]: raise ValueError("provenance must be a nonempty object")
    for pid,item in dataset["provenance"].items():
        if not isinstance(item,dict) or item.get("origin") not in {"measured","source_reported","derived","fitted","assumed"} or not item.get("locator"):
            raise ValueError(f"provenance {pid!r} requires a valid origin and locator")
    if not isinstance(dataset["preparations"], list) or not dataset["preparations"]:
        raise ValueError("preparations must be a nonempty array")
    ids, groups, histories, all_read_ids = set(), set(), set(), set()
    has_censored=False
    for i, p in enumerate(dataset["preparations"]):
        where = f"preparations[{i}]"
        _keys(p, {"preparation_id", "independent_group_id", "history", "volume_um3", "flow_um3_s", "pre_state",
                  "phases", "dose_amol", "observation_s", "technical_reads"}, where)
        validate_covariates(_covariates(p), dataset["provenance"])
        if p["preparation_id"] in ids or p["independent_group_id"] in groups:
            raise ValueError("exactly one preparation record per unique independent_group_id is required")
        ids.add(p["preparation_id"]); groups.add(p["independent_group_id"])
        if p["history"] not in ALL_HISTORIES:
            raise ValueError(f"{where}: unknown history")
        histories.add(p["history"])
        for key, unit in (("volume_um3", "um3"), ("flow_um3_s", "um3/s"), ("dose_amol", "amol"), ("observation_s", "s")):
            _quantity_unit(p[key], f"{where}.{key}", dataset["provenance"], unit)
        if not isinstance(p["pre_state"], dict) or set(p["pre_state"]) != set(LABELS):
            raise ValueError(f"{where}.pre_state must explicitly state all three labels")
        for label in LABELS:
            state = p["pre_state"][label]
            _keys(state, {"bulk", "wall"}, f"{where}.pre_state.{label}")
            for compartment in ("bulk", "wall"):
                _quantity_unit(state[compartment], f"{where}.pre_state.{label}.{compartment}", dataset["provenance"], "amol")
        if _quantity(p["pre_state"]["fresh_A"]["bulk"],"fresh_A.bulk",dataset["provenance"]) != 0 or _quantity(p["pre_state"]["fresh_A"]["wall"],"fresh_A.wall",dataset["provenance"]) != 0:
            raise ValueError("fresh_A initial inventories must be documented zero before challenge")
        if not isinstance(p["phases"], list) or not p["phases"]:
            raise ValueError(f"{where}.phases must be nonempty")
        previous = 0.0
        for j, phase in enumerate(p["phases"]):
            _keys(phase, {"until_s", "role", *LABELS}, f"{where}.phases[{j}]")
            end = _quantity_unit(phase["until_s"], f"{where}.phases[{j}].until_s", dataset["provenance"], "s")
            if end is None or end <= previous:
                raise ValueError(f"{where}: phase times must increase")
            previous = end
            for label in LABELS:
                _quantity_unit(phase[label], f"{where}.phases[{j}].{label}", dataset["provenance"], "uM")
        if not isinstance(p["technical_reads"], list) or not p["technical_reads"]:
            raise ValueError(f"{where}: at least one technical read required")
        read_ids = set()
        for read in p["technical_reads"]:
            _keys(read, {"read_id", "time_s", "wall_amol", "uncertainty", "censoring"}, f"{where}.technical_reads[]")
            if not isinstance(read["read_id"], str) or not read["read_id"]:
                raise ValueError("technical read IDs must be nonempty strings")
            if read["read_id"] in read_ids: raise ValueError("technical read IDs must be unique within preparation")
            if read["read_id"] in all_read_ids: raise ValueError("technical read IDs must be globally unique")
            read_ids.add(read["read_id"])
            all_read_ids.add(read["read_id"])
            rt = _quantity_unit(read["time_s"], f"{where}.technical_reads.time_s", dataset["provenance"], "s")
            _quantity_unit(read["wall_amol"], f"{where}.technical_reads.wall_amol", dataset["provenance"], "amol")
            if rt != _quantity(p["observation_s"], "observation_s", dataset["provenance"]):
                raise ValueError("technical read time must equal the frozen observation time")
            censor=read["censoring"]
            if censor!="none":
                if not isinstance(censor,dict) or censor.get("kind") not in {"left","right","interval"}:
                    raise ValueError("censored read needs explicit left/right/interval bounds")
                _keys(censor,{"kind"}|({"upper"} if censor["kind"]=="left" else {"lower"} if censor["kind"]=="right" else {"lower","upper"}),"censoring")
                if "lower" in censor:_quantity_unit(censor["lower"],"censoring.lower",dataset["provenance"],"amol")
                if "upper" in censor:_quantity_unit(censor["upper"],"censoring.upper",dataset["provenance"],"amol")
                if censor["kind"]=="interval" and _quantity(censor["lower"],"lower",dataset["provenance"])>_quantity(censor["upper"],"upper",dataset["provenance"]):
                    raise ValueError("censoring interval lower bound exceeds upper bound")
                has_censored=True
            if read["uncertainty"] is not None:
                u = read["uncertainty"]
                if not isinstance(u,dict):raise ValueError("uncertainty must be an object or null")
                if u.get("kind") not in {"SD", "SEM", "CI", "detection_limit", "digitization_bound"}:
                    raise ValueError("unsupported uncertainty kind")
                if u["kind"]=="CI":
                    _keys(u,{"kind","confidence_level","lower","upper"},"uncertainty.CI")
                    level=_finite(u["confidence_level"],"uncertainty.confidence_level")
                    if not 0<level<1:raise ValueError("CI confidence level must be between zero and one")
                    _quantity_unit(u["lower"],"uncertainty.lower",dataset["provenance"],"amol");_quantity_unit(u["upper"],"uncertainty.upper",dataset["provenance"],"amol")
                    if _quantity(u["lower"],"lower",dataset["provenance"])>_quantity(u["upper"],"upper",dataset["provenance"]):raise ValueError("CI lower endpoint exceeds upper endpoint")
                else:
                    _keys(u, {"kind", "value", "unit", "provenance_id"}, "uncertainty")
                    _quantity_unit({"value":u["value"],"unit":u["unit"],"origin":"source_reported","provenance_id":u["provenance_id"]},
                                   "uncertainty", dataset["provenance"], "amol")
        obs_time=_quantity(p["observation_s"],"observation_s",dataset["provenance"])
        if obs_time != previous:
            raise ValueError("observation must be the final supplied wash endpoint; no extrapolation")
        if not math.isclose(sum(_quantity(ph["fresh_A"], "fresh_A", dataset["provenance"]) *
                                (_quantity(ph["until_s"], "until_s", dataset["provenance"]) -
                                 (0 if j == 0 else _quantity(p["phases"][j-1]["until_s"], "prior", dataset["provenance"])))
                                for j, ph in enumerate(p["phases"])) *
                            _quantity(p["flow_um3_s"], "flow", dataset["provenance"]) * 0.001,
                            _quantity(p["dose_amol"], f"{where}.dose_amol", dataset["provenance"]), rel_tol=0, abs_tol=1e-12):
            raise ValueError(f"{where}: declared fresh dose differs from integrated phases")
        validate_covariates(_covariates(p),dataset["provenance"])
    if has_censored:
        raise ValueError("required censored endpoint makes full score incomplete; no favorable subset MAE")
    if role == "calibration" and not {"A_then_B", "simultaneous"}.issubset(histories):
        raise ValueError("calibration requires predeclared A_then_B and simultaneous histories")
    if role == "test":
        expected = {u["preparation_id"]: u for u in protocol["expected_test"]["units"]}
        actual = {p["preparation_id"]: _covariates(p) for p in dataset["preparations"]}
        if set(actual) != set(expected) or any(actual[k] != expected[k] for k in expected):
            raise ValueError("test unit IDs or covariates differ from the frozen protocol")
    if role=="calibration":
        expected={u["preparation_id"]:u for u in protocol["expected_calibration_units"]}
        actual={p["preparation_id"]:_covariates(p) for p in dataset["preparations"]}
        if set(actual)!=set(expected) or any(actual[k]!=expected[k] for k in expected):
            raise ValueError("calibration units/covariates differ from protocol")


def validate_covariates(preparation: dict[str, Any], provenance: dict[str, Any]) -> None:
    """Public fit-layer validation for one response-free preparation record."""
    _keys(preparation, {"preparation_id", "independent_group_id", "history", "volume_um3", "flow_um3_s",
                        "pre_state", "phases", "dose_amol", "observation_s"}, "preparation")
    if not isinstance(preparation["preparation_id"],str) or not preparation["preparation_id"] or not isinstance(preparation["independent_group_id"],str) or not preparation["independent_group_id"]:
        raise ValueError("preparation and independent group IDs must be nonempty")
    if preparation["history"] not in {"A_then_B","B_then_A","simultaneous","A_only","B_only","unprepared"}:
        raise ValueError("unsupported preparation history")
    volume=_quantity_unit(preparation["volume_um3"],"volume_um3",provenance,"um3")
    if volume<=0: raise ValueError("volume must be positive")
    _quantity_unit(preparation["flow_um3_s"],"flow_um3_s",provenance,"um3/s")
    dose=_quantity_unit(preparation["dose_amol"],"dose_amol",provenance,"amol")
    observation=_quantity_unit(preparation["observation_s"],"observation_s",provenance,"s")
    if dose<=0: raise ValueError("fresh dose must be positive")
    if not isinstance(preparation["pre_state"],dict) or set(preparation["pre_state"]) != set(LABELS):
        raise ValueError("pre_state must explicitly state all labels, including fresh_A")
    for label, compartments in preparation["pre_state"].items():
        _keys(compartments, {"bulk", "wall"}, f"pre_state.{label}")
        for compartment, q in compartments.items(): _quantity_unit(q, f"pre_state.{label}.{compartment}", provenance, "amol")
    if _quantity(preparation["pre_state"]["fresh_A"]["bulk"],"fresh_A.bulk",provenance)!=0 or _quantity(preparation["pre_state"]["fresh_A"]["wall"],"fresh_A.wall",provenance)!=0:
        raise ValueError("fresh_A initial bulk and wall inventory must be explicit zero")
    if not isinstance(preparation["phases"],list) or not preparation["phases"]: raise ValueError("at least one future phase required")
    previous=0.0; fresh_dose=0.0; last_fresh_end=None
    flow=_quantity(preparation["flow_um3_s"], "flow", provenance)
    for i,phase in enumerate(preparation["phases"]):
        _keys(phase, {"until_s","role",*LABELS}, f"phases[{i}]")
        end=_quantity_unit(phase["until_s"], f"phases[{i}].until_s", provenance, "s")
        if end<=previous: raise ValueError("future phase times must strictly increase from challenge start")
        if phase["role"] not in {"challenge","wash"}: raise ValueError("empirical future phases may only be challenge or wash")
        for label in LABELS: _quantity_unit(phase[label], f"phases[{i}].{label}", provenance, "uM")
        concentration=_quantity(phase["fresh_A"], "fresh_A", provenance)
        fresh_dose += concentration*(end-previous)*flow*0.001
        if concentration>0:last_fresh_end=end
        previous=end
    declared=_quantity(preparation["dose_amol"],"dose",provenance)
    if not math.isclose(fresh_dose,declared,rel_tol=0,abs_tol=1e-12): raise ValueError("fresh dose does not equal integrated challenge phases")
    if fresh_dose<=0: raise ValueError("fresh dose must be positive for fractional retention")
    if observation>previous:
        raise ValueError("observation time lies beyond supplied future phases")
    if observation!=previous or preparation["phases"][-1]["role"]!="wash" or last_fresh_end is None or last_fresh_end>=observation:
        raise ValueError("required observation must be a post-pulse wash endpoint")


def _scenario(history: str, protocol: dict[str, Any], dt: float, params: dict[str, float] | None = None) -> dict[str, Any]:
    spec = protocol["histories"][history]
    chosen = dict(protocol["parameters"] if params is None else params)
    inlet = [{k: phase[k] for k in LABELS} | {"until_s": phase["until_s"]} for phase in spec["phases"]]
    ends = [phase["until_s"] for phase in spec["phases"]]
    observations = sorted(set([0.0, 5.0, spec["pre_challenge_s"], 17.0, spec["observation_s"]]))
    observations = [x for x in observations if x <= ends[-1]]
    return {"volume_um3": 100.0, "flow_um3_s": 10.0, **chosen,
            "initial_uM": {k: 0.0 for k in LABELS}, "initial_wall_uM": {k: 0.0 for k in LABELS},
            "inlet": inlet, "observations_s": observations, "max_dt_s": dt}


def _at(result: dict[str, Any], label: str, t: float) -> dict[str, Any]:
    return next(row for row in result["ledger"] if row["label"] == label and row["time_s"] == t)


def _write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError("cannot write empty table")
    with path.open("w", encoding="utf-8", newline="") as stream:
        fields = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)


def _new_output(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=False)


def _manifest(protocol_path: Path, command: str, started: float, cpu_start: float, outputs: list[Path], *, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        commit = None
    source_files=[Path(__file__),Path(__file__).resolve().parents[1]/"simulations/surface.py"]
    fit_file=Path(__file__).with_name("fresh_challenge_fit.py")
    if fit_file.exists():source_files.append(fit_file)
    result = {"protocol_sha256": sha256_file(protocol_path), "command": command, "commit": commit,
              "python": platform.python_version(), "numpy": np.__version__, "elapsed_seconds": time.perf_counter()-started,
              "cpu_seconds": time.process_time()-cpu_start, "source_sha256":{p.name:sha256_file(p) for p in source_files},
              "outputs_bytes": {p.name: p.stat().st_size for p in outputs},
              "outputs_sha256":{p.name:sha256_file(p) for p in outputs},"seed": None}
    if extra: result.update(extra)
    return result


def validate_command(data_path: Path, protocol_path: Path, role: str | None) -> None:
    protocol, _ = _read_json(protocol_path); validate_protocol(protocol)
    dataset, _ = _read_json(data_path); validate_dataset(dataset, protocol, role=role or dataset.get("split"))


def controls(protocol_path: Path, out: Path) -> None:
    started, cpu_start = time.perf_counter(), time.process_time()
    protocol, _ = _read_json(protocol_path); validate_protocol(protocol)
    if protocol["kind"] != "synthetic": raise ValueError("controls are only defined for the frozen synthetic branch")
    _new_output(out)
    rows, control_rows = [], []
    cases=[]
    interval_archive=[]
    for history in HISTORIES:
        for dt in protocol["numerical"]["requested_steps_s"]:
            elapsed_start,run_cpu_start=time.perf_counter(),time.process_time()
            result = simulate(_scenario(history, protocol, dt))
            elapsed,cpu=time.perf_counter()-elapsed_start,time.process_time()-run_cpu_start
            cases.append({"history":history,"requested_max_dt_s":dt,"ledger":result["ledger"],"manifest":result["manifest"]})
            _write_json(out/"pilot-cases.json",cases)
            fresh = _at(result, "fresh_A", 30.0)
            if not any(item["start_s"]==0.0 and item["end_s"]==5.0 for item in result["manifest"]["intervals"]):
                raise ArithmeticError("exact 5 s phase-boundary sample was not integrated")
            # Independently integrate prescribed feed concentrations over each actual phase duration.
            manual={label:0.0 for label in LABELS}; previous=0.0
            for phase in _scenario(history,protocol,dt)["inlet"]:
                duration=phase["until_s"]-previous
                for label in LABELS: manual[label]+=phase[label]*10.0*duration*.001
                previous=phase["until_s"]
            ledger_rows={x["label"]:x for x in result["ledger"] if x["time_s"]==30.0}
            if any(not math.isclose(manual[label],ledger_rows[label]["delivered_dose_amol"],rel_tol=0,abs_tol=1e-14) for label in LABELS):
                raise ArithmeticError("phase-integrated dose does not match independent feed calculation")
            rows.append({"history": history, "requested_max_dt_s": dt,
                         "actual_max_dt_s": max(x["dt_s"] for x in result["manifest"]["intervals"]),
                         "steps": sum(x["steps"] for x in result["manifest"]["intervals"]),
                         "retention": fresh["wall_fraction_of_dose"], "fresh_wall_amol": fresh["wall_amol"],
                         "fresh_dose_amol": fresh["delivered_dose_amol"],
                         "max_balance_amol": result["manifest"]["max_balance_amol"],
                         "elapsed_seconds": elapsed,"cpu_seconds":cpu})
            interval_archive.append({"history":history,"requested_dt_s":dt,
                                     "intervals":result["manifest"]["intervals"],"steps":sum(x["steps"] for x in result["manifest"]["intervals"])})
            residual=max(abs(x["balance_amol"]) for x in result["ledger"])
            if residual > protocol["numerical"]["balance_amol"]:
                _write_json(out/"failure.json",{"history":history,"requested_dt_s":dt,"max_balance_amol":residual,"first_failing_ledger":next(x for x in result["ledger"] if abs(x["balance_amol"])>protocol["numerical"]["balance_amol"])})
                raise ArithmeticError(f"balance failure in {history} at requested dt {dt}")
    fine = {r["history"]: r["retention"] for r in rows if r["requested_max_dt_s"] == 0.005}
    coarse = {r["history"]: r["retention"] for r in rows if r["requested_max_dt_s"] == 0.01}
    changes = {h: abs(fine[h]-coarse[h]) for h in HISTORIES}
    pairs = []
    for a, b in (("A_then_B", "B_then_A"), ("A_then_B", "simultaneous"), ("B_then_A", "simultaneous")):
        delta = abs(fine[a]-fine[b]); limit = protocol["numerical"]["contrast_factor"] * max(changes.values())
        pairs.append({"history_a": a, "history_b": b, "fractional_contrast": delta,
                      "largest_step_halving_change": max(changes.values()), "resolution_threshold": limit,
                      "resolved": delta > limit})
    if not all(p["resolved"] for p in pairs):
        _write_json(out/"failure.json",{"control":"pairwise_resolution","contrasts":pairs})
        raise ArithmeticError("synthetic baseline pilot failed a frozen pairwise-resolution gate")
    # Full-run versus restart at 15 s, comparing by label and only future effluent increments.
    restart_errors=[]
    for history in HISTORIES:
        full=simulate(_scenario(history,protocol,.005)); at15={x["label"]:x for x in full["ledger"] if x["time_s"]==15.0}
        restart={"volume_um3":100.,"flow_um3_s":10.,**protocol["parameters"],
                 "initial_uM":{k:at15[k]["bulk_amol"]/.1 for k in LABELS},
                 "initial_wall_uM":{k:at15[k]["wall_amol"]/.1 for k in LABELS},
                 "inlet":[{"until_s":2.,"old_A":0.,"old_B":0.,"fresh_A":1.},
                          {"until_s":15.,"old_A":0.,"old_B":0.,"fresh_A":0.}],
                 "observations_s":[0.,2.,15.],"max_dt_s":.005}
        suffix=simulate(restart); final={x["label"]:x for x in full["ledger"] if x["time_s"]==30.0}
        tail={x["label"]:x for x in suffix["ledger"] if x["time_s"]==15.0}
        errors=[]
        for label in LABELS:
            errors.extend([abs(final[label]["bulk_amol"]-tail[label]["bulk_amol"]),
                           abs(final[label]["wall_amol"]-tail[label]["wall_amol"]),
                           abs((final[label]["effluent_amol"]-at15[label]["effluent_amol"])-tail[label]["effluent_amol"])])
        err=max(errors); restart_errors.append({"history":history,"max_restart_error_amol":err})
        if err>protocol["numerical"]["restart_amol"]: raise ArithmeticError("restart ledger control failed")
    # History labels cannot alter a challenge when the full restart state and forcing are identical.
    shared=simulate(_scenario("A_then_B",protocol,.005)); shared_state={x["label"]:x for x in shared["ledger"] if x["time_s"]==15.0}
    equivalent=[]
    for history in HISTORIES:
        s=_scenario(history,protocol,.005)
        s["initial_uM"]={k:shared_state[k]["bulk_amol"]/.1 for k in LABELS}
        s["initial_wall_uM"]={k:shared_state[k]["wall_amol"]/.1 for k in LABELS}
        s["inlet"]=[{"until_s":2.,"old_A":0.,"old_B":0.,"fresh_A":1.},
                    {"until_s":15.,"old_A":0.,"old_B":0.,"fresh_A":0.}]
        s["observations_s"]=[0.,2.,15.]
        result=simulate(s); value=_at(result,"fresh_A",15.)["wall_amol"]
        equivalent.append({"history_label":history,"fresh_wall_amol":value})
    if max(x["fresh_wall_amol"] for x in equivalent)-min(x["fresh_wall_amol"] for x in equivalent)>1e-12:
        raise ArithmeticError("same-state, same-forcing history-name control failed")
    # Explicit physical controls: no association, zero capacity, closed-box equilibrium.
    for label, params in (("zero_association", {"kon_A_uM_inv_s": 0.0, "kon_B_uM_inv_s": 0.0}),
                          ("zero_capacity", {"capacity_uM": 0.0})):
        s = _scenario("B_then_A", protocol, 0.005); s.update(params)
        r = simulate(s)
        wall_max = max(x["wall_amol"] for x in r["ledger"])
        if wall_max > 1e-12: raise ArithmeticError(f"{label} control bound")
        residual=max(abs(x["balance_amol"]) for x in r["ledger"])
        if residual>protocol["numerical"]["balance_amol"]:raise ArithmeticError(f"{label} control balance failed")
        control_rows.append({"control": label, "max_wall_amol": wall_max,"max_balance_amol": residual})
    # Closed equilibrium: analytic single-label wall/bulk balance in a sealed chamber.
    from simulations.surface import simulate as surface_simulate
    s = _scenario("B_then_A", protocol, 0.01)
    s.update(flow_um3_s=0.0, initial_uM={"old_A": 1.0, "old_B": 0.0, "fresh_A": 0.0},
             inlet=[{"until_s": 100.0, "old_A": 0.0, "old_B": 0.0, "fresh_A": 0.0}],
             observations_s=[0.0, 100.0])
    eq = surface_simulate(s); wall = _at(eq, "old_A", 100.0)["wall_amol"] / 0.1
    bulk = _at(eq, "old_A", 100.0)["bulk_amol"] / 0.1
    free = protocol["parameters"]["capacity_uM"] - wall
    flux_gap = abs(protocol["parameters"]["kon_A_uM_inv_s"]*bulk*free - protocol["parameters"]["koff_A_s"]*wall)
    if flux_gap > 1e-8: raise ArithmeticError("closed equilibrium control failed")
    control_rows.append({"control": "closed_equilibrium", "wall_uM": wall, "bulk_uM": bulk, "flux_gap": flux_gap})
    _write_csv(out/"pilot.csv", rows); _write_csv(out/"controls.csv", control_rows); _write_csv(out/"contrasts.csv", pairs)
    # Replay C-0009 against its archived six rows (the historical script/output remain untouched).
    saved_path=Path(__file__).resolve().parents[1]/"analysis/results/order-challenge-0.4/comparison.csv"
    with saved_path.open(encoding="utf-8",newline="") as stream: saved=list(csv.DictReader(stream))
    for row in rows:
        old=next(x for x in saved if x["history"]==row["history"] and float(x["max_dt_s"])==row["requested_max_dt_s"])
        if not math.isclose(row["retention"],float(old["fresh_wall_fraction"]),rel_tol=0,abs_tol=1e-12):
            raise ArithmeticError("C-0009 replay differs from archived result")
    intervals=interval_archive
    files = [out/"pilot.csv", out/"controls.csv", out/"contrasts.csv",out/"pilot-cases.json"]
    _write_json(out/"manifest.json", _manifest(protocol_path, "controls", started, cpu_start, files,
                extra={"pilot_status": "passed", "intervals": intervals,
                       "dose_hand_check_amol": {"old_each": 1*10*5*0.001, "fresh_A": 1*10*2*0.001},
                       "time_origins_s": {"pre_challenge_absolute": 15, "observation_absolute": 30,
                                           "since_challenge": 15, "since_fresh_pulse_end": 13},
                       "restart_errors":restart_errors,"same_state_equivalent_histories":equivalent,
                       "note": "C-0009 synthetic assumptions; numerical controls are not empirical precision"}))


def _load_dataset(path: Path, protocol: dict[str, Any], role: str) -> tuple[dict[str, Any], bytes]:
    dataset, raw = _read_json(path); validate_dataset(dataset, protocol, role=role); return dataset, raw


def lock(calibration_path: Path, protocol_path: Path, out: Path) -> None:
    from analysis.fresh_challenge_fit import lock as fit_lock
    fit_lock(calibration_path, protocol_path, out)


def score(locked_path: Path, test_path: Path, out: Path) -> None:
    from analysis.fresh_challenge_fit import score as fit_score
    fit_score(locked_path, test_path, out)


def design(protocol_path: Path, out: Path, pilot_path: Path | None = None) -> None:
    """Checkpointed OFAT exploration; never interpret an incomplete grid."""
    started, cpu_start = time.perf_counter(), time.process_time()
    protocol, _ = _read_json(protocol_path)
    validate_protocol(protocol)
    if protocol["kind"] != "synthetic":
        raise ValueError("design requires the approved synthetic protocol")
    _new_output(out)
    if pilot_path is None:
        pilot_path = out / "pilot"
        controls(protocol_path, pilot_path)
    pilot_manifest_path = pilot_path / "manifest.json"
    pilot, _ = _read_json(pilot_manifest_path)
    if pilot.get("pilot_status") != "passed" or pilot.get("protocol_sha256") != sha256_file(protocol_path):
        raise ValueError("design requires a passing pilot for these exact protocol bytes")
    source_files = [Path(__file__), Path(__file__).with_name("fresh_challenge_fit.py"),
                    Path(__file__).resolve().parents[1] / "simulations/surface.py"]
    if any(pilot.get("source_sha256", {}).get(p.name) != sha256_file(p) for p in source_files):
        raise ValueError("pilot source hashes differ from current implementation")
    output_hashes = pilot.get("outputs_sha256", {})
    if not {"pilot.csv", "contrasts.csv", "controls.csv"}.issubset(output_hashes):
        raise ValueError("pilot lacks required artifact hashes")
    for name, digest in output_hashes.items():
        if Path(name).name != name:
            raise ValueError("pilot artifact must be a local filename")
        path = pilot_path / name
        if not path.is_file() or sha256_file(path) != digest or path.stat().st_size != pilot["outputs_bytes"].get(name):
            raise ValueError("pilot artifact hash/size mismatch")
    with (pilot_path / "contrasts.csv").open(encoding="utf-8", newline="") as stream:
        pilot_contrasts = list(csv.DictReader(stream))
    if len(pilot_contrasts) != 3 or not all(r["resolved"] == "True" for r in pilot_contrasts):
        raise ValueError("all three baseline contrasts must pass")
    with (pilot_path / "pilot.csv").open(encoding="utf-8", newline="") as stream:
        pilot_rows = list(csv.DictReader(stream))
    base = {r["history"]: float(r["retention"]) for r in pilot_rows if float(r["requested_max_dt_s"]) == .005}
    if set(base) != set(HISTORIES):
        raise ValueError("pilot baseline denominator is incomplete")
    rows, contrasts, run_files = [], [], []
    completed_vectors = 0
    incomplete = False
    budget = min(MAX_CPU_SECONDS, protocol["grid"]["cpu_seconds"])

    def expired():
        return time.process_time() - cpu_start >= budget

    def checkpoint():
        _write_json(out / "ofat-progress.json", {"completed_vectors": completed_vectors,
                    "rows": rows, "contrasts": contrasts, "incomplete": incomplete})

    for parameter in PARAMETERS:
        for multiplier in protocol["grid"]["multipliers"]:
            if expired():
                incomplete = True
                break
            params = dict(protocol["parameters"])
            params[parameter] *= multiplier
            vector_rows = []
            for history in HISTORIES:
                results = []
                run_started, run_cpu = time.perf_counter(), time.process_time()
                for dt in (.005, .01):
                    if expired():
                        incomplete = True
                        break
                    scenario = _scenario(history, protocol, dt, params)
                    filename = f"run-{parameter}-{multiplier:g}-{history}-{dt:g}.json"
                    path = out / filename
                    # Scenario is retained even if the integrator itself fails.
                    _write_json(path, {"scenario": scenario, "status": "started"})
                    run_files.append(path)
                    try:
                        result = simulate(scenario)
                        _write_json(path, {"scenario": scenario, "status": "computed", "result": result})
                        residuals = [abs(r["initial_amol"] + r["in_amol"] - r["bulk_amol"] - r["wall_amol"] - r["effluent_amol"])
                                     for r in result["ledger"]]
                        if max(residuals) > protocol["numerical"]["balance_amol"]:
                            raise ArithmeticError("OFAT per-label balance gate failed")
                        results.append(result)
                    except (ValueError, ArithmeticError) as exc:
                        _write_json(out / "first-failure.json", {"run_file": filename, "error": str(exc)})
                        incomplete = True
                        checkpoint()
                        raise
                    if expired():
                        incomplete = True
                        break
                if incomplete:
                    break
                fine, coarse = results
                vf = _at(fine, "fresh_A", 30.)["wall_fraction_of_dose"]
                vc = _at(coarse, "fresh_A", 30.)["wall_fraction_of_dose"]
                row = {"parameter": parameter, "multiplier": multiplier, "history": history,
                       "retention_fine": vf, "retention_coarse": vc, "step_halving_change": abs(vf-vc),
                       "max_balance_amol": max(r["manifest"]["max_balance_amol"] for r in results),
                       "fine_steps": sum(i["steps"] for i in fine["manifest"]["intervals"]),
                       "coarse_steps": sum(i["steps"] for i in coarse["manifest"]["intervals"]),
                       "fine_actual_max_dt_s": max(i["dt_s"] for i in fine["manifest"]["intervals"]),
                       "coarse_actual_max_dt_s": max(i["dt_s"] for i in coarse["manifest"]["intervals"]),
                       "elapsed_seconds": time.perf_counter()-run_started, "cpu_seconds": time.process_time()-run_cpu}
                rows.append(row)
                vector_rows.append(row)
                checkpoint()
            if incomplete:
                break
            largest_change = max(r["step_halving_change"] for r in vector_rows)
            values = {r["history"]: r["retention_fine"] for r in vector_rows}
            for a, b in (("A_then_B", "B_then_A"), ("A_then_B", "simultaneous"), ("B_then_A", "simultaneous")):
                delta = abs(values[a]-values[b])
                threshold = protocol["numerical"]["contrast_factor"] * largest_change
                contrasts.append({"parameter": parameter, "multiplier": multiplier, "history_a": a, "history_b": b,
                                  "fractional_contrast": delta, "largest_step_halving_change": largest_change,
                                  "resolution_threshold": threshold, "resolved": bool(delta > threshold)})
            completed_vectors += 1
            checkpoint()
        if incomplete:
            break
    complete = not incomplete and completed_vectors == len(PARAMETERS)*len(protocol["grid"]["multipliers"])
    checkpoint()
    if rows:
        _write_csv(out / "ofat.csv", rows)
    if contrasts:
        _write_csv(out / "contrasts.csv", contrasts)
    if complete:
        ranks = [{"parameter": p, "max_absolute_delta_retention": max(
            abs(r["retention_fine"]-base[r["history"]]) for r in rows if r["parameter"] == p)} for p in PARAMETERS]
        ranks.sort(key=lambda r: (-r["max_absolute_delta_retention"], r["parameter"]))
        _write_csv(out / "ranking.csv", ranks)
    files = run_files + [p for p in (out / "ofat.csv", out / "contrasts.csv", out / "ranking.csv", out / "ofat-progress.json") if p.exists()]
    _write_json(out / "manifest.json", _manifest(protocol_path, "design", started, cpu_start, files, extra={
        "pilot_status": "passed", "pilot_manifest_sha256": sha256_file(pilot_manifest_path),
        "completed_parameter_vectors": completed_vectors, "planned_parameter_vectors": len(PARAMETERS)*3,
        "unique_parameter_vectors_planned": 11, "complete": complete,
        "cpu_limit_seconds": budget, "cpu_budget_exceeded": incomplete,
        "budget_enforcement": "checkpoints before and after each solve; a running solve is not preempted",
        "interpretation": "conditional local sensitivity; repeated baseline rows are not independent observations"}))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("validate"); p.add_argument("--data", type=Path, required=True); p.add_argument("--protocol", type=Path, required=True); p.add_argument("--role", choices=("calibration", "test", "diagnostic"))
    p = sub.add_parser("controls"); p.add_argument("--protocol", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("lock"); p.add_argument("--calibration", type=Path, required=True); p.add_argument("--protocol", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("score"); p.add_argument("--locked", type=Path, required=True); p.add_argument("--test", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("design"); p.add_argument("--protocol", type=Path, required=True); p.add_argument("--pilot",type=Path);p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate": validate_command(args.data, args.protocol, args.role)
        elif args.command == "controls": controls(args.protocol, args.out)
        elif args.command == "lock": lock(args.calibration, args.protocol, args.out)
        elif args.command == "score": score(args.locked, args.test, args.out)
        elif args.command == "design": design(args.protocol,args.out,pilot_path=args.pilot)
    except (ValueError, ArithmeticError, FileExistsError) as exc:
        parser.exit(2, f"error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
