"""Validate compartment-network scenarios; ValueError names the path."""
import copy
import hashlib
import json
import math


def keys(value, expected, path):
    if not isinstance(value, dict):
        raise ValueError(f"{path} must be an object")
    missing = set(expected) - value.keys()
    extra = value.keys() - set(expected)
    if missing or extra:
        raise ValueError(f"{path}: missing {sorted(missing)}, unsupported {sorted(extra)}")


def number(value, path, *, positive=False):
    if (type(value) not in (int, float) or not math.isfinite(value)
            or value < 0 or (positive and value == 0)):
        domain = "positive" if positive else "nonnegative"
        raise ValueError(f"{path} must be a finite {domain} number")
    return value


def integer(value, path, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{path} must be an integer >= {minimum}")
    return value


def in_range(value, path, lo, hi):
    number(value, path)
    if not lo <= value <= hi:
        raise ValueError(f"{path} must lie in [{lo}, {hi}]")


def default_scenario():
    return {
        "format_version": 1,
        "units": {"time": "tu", "amount": "monomer", "concentration": "rho_p"},
        "network": {"model": "binary_polymer", "n_max": 6, "food_max": 2,
                    "catalysis_per_species": 1.5},
        "kinetics": {"drive": 1.0, "enhancement": 1000, "food_exchange": 10,
                     "food_conc": 0.1, "leak": 0.01, "scaffold_fraction": 0.05,
                     "Ea_lig_kJ_mol": 50, "Ea_cleave_kJ_mol": 80, "T_ref_K": 298.15},
        "compartment": {"division_mass": 1000, "partition": "binomial"},
        "population": {"size": 96, "founders": 8, "burn_in_generations": 5,
                       "fusion_rate": 0.01, "transfer_interval": 5.0},
        "history": {"cycle": True, "phases": [
            {"duration": 5.0, "T_K": 298.15, "drive_mult": 1.0, "fusion_mult": 1.0}]},
        "numerics": {"method": "tau_leap", "epsilon": 0.03, "sync_dt": 0.05,
                     "test_generation": 10, "replicates": 8},
        "seed": 12345,
    }


def validate(s):
    keys(s, ("format_version", "units", "network", "kinetics", "compartment",
             "population", "history", "numerics", "seed"), "scenario")
    if type(s["format_version"]) is not int or s["format_version"] != 1:
        raise ValueError("supported format_version is 1")
    if s["units"] != dict(time="tu", amount="monomer", concentration="rho_p"):
        raise ValueError("use tu, monomer, rho_p units")
    net = s["network"]
    keys(net, ("model", "n_max", "food_max", "catalysis_per_species"), "network")
    if net["model"] != "binary_polymer":
        raise ValueError("network.model must be binary_polymer")
    integer(net["n_max"], "network.n_max", 2)
    if net["n_max"] > 7:
        raise ValueError("network.n_max must be at most 7")
    integer(net["food_max"], "network.food_max", 1)
    if net["food_max"] >= net["n_max"]:
        raise ValueError("network.food_max must be less than network.n_max")
    number(net["catalysis_per_species"], "network.catalysis_per_species")
    k = s["kinetics"]
    keys(k, ("drive", "enhancement", "food_exchange", "food_conc", "leak",
             "scaffold_fraction", "Ea_lig_kJ_mol", "Ea_cleave_kJ_mol", "T_ref_K"),
         "kinetics")
    for name in ("drive", "enhancement"):
        number(k[name], f"kinetics.{name}", positive=True)
    for name in ("food_exchange", "food_conc", "leak", "Ea_lig_kJ_mol", "Ea_cleave_kJ_mol"):
        number(k[name], f"kinetics.{name}")
    in_range(k["scaffold_fraction"], "kinetics.scaffold_fraction", 0, 1)
    in_range(k["T_ref_K"], "kinetics.T_ref_K", 250, 400)
    c = s["compartment"]
    keys(c, ("division_mass", "partition"), "compartment")
    integer(c["division_mass"], "compartment.division_mass", 1)
    if c["partition"] != "binomial":
        raise ValueError("compartment.partition must be binomial")
    p = s["population"]
    keys(p, ("size", "founders", "burn_in_generations", "fusion_rate",
             "transfer_interval"), "population")
    integer(p["size"], "population.size", 1)
    integer(p["founders"], "population.founders", 1)
    if p["size"] % p["founders"]:
        raise ValueError("population.founders must divide population.size")
    integer(p["burn_in_generations"], "population.burn_in_generations", 0)
    number(p["fusion_rate"], "population.fusion_rate")
    number(p["transfer_interval"], "population.transfer_interval", positive=True)
    h = s["history"]
    keys(h, ("cycle", "phases"), "history")
    if type(h["cycle"]) is not bool:
        raise ValueError("history.cycle must be a boolean")
    if not isinstance(h["phases"], list) or not h["phases"]:
        raise ValueError("history.phases must be a nonempty list")
    n = s["numerics"]
    keys(n, ("method", "epsilon", "sync_dt", "test_generation", "replicates"), "numerics")
    if n["method"] not in ("tau_leap", "ssa"):
        raise ValueError("numerics.method must be tau_leap or ssa")
    number(n["epsilon"], "numerics.epsilon", positive=True)
    if n["epsilon"] > 0.1:
        raise ValueError("numerics.epsilon must lie in (0, 0.1]")
    number(n["sync_dt"], "numerics.sync_dt", positive=True)
    integer(n["test_generation"], "numerics.test_generation", 1)
    integer(n["replicates"], "numerics.replicates", 1)
    for i, ph in enumerate(h["phases"]):
        where = f"history.phases[{i}]"
        keys(ph, ("duration", "T_K", "drive_mult", "fusion_mult"), where)
        number(ph["duration"], f"{where}.duration", positive=True)
        ratio = ph["duration"] / n["sync_dt"]
        if abs(ratio - round(ratio)) > 1e-9 * max(1.0, ratio):
            raise ValueError(f"{where}.duration must be a multiple of numerics.sync_dt")
        in_range(ph["T_K"], f"{where}.T_K", 250, 400)
        number(ph["drive_mult"], f"{where}.drive_mult", positive=True)
        number(ph["fusion_mult"], f"{where}.fusion_mult")
    integer(s["seed"], "seed", 0)
    return s


def checksum(s):
    text = json.dumps(s, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()
