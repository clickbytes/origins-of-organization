"""Validate chamber experiments before allocating a mesh."""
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


def validate(s):
    keys(s, ("format_version", "units", "geometry", "transport", "initial_uM",
             "inlet", "processes", "observations_s", "numerics"), "scenario")
    if type(s["format_version"]) is not int or s["format_version"] != 1:
        raise ValueError("supported format_version is 1")
    if s["units"] != dict(length="um", time="s", concentration="uM", amount="amol"):
        raise ValueError("use um, s, uM, amol units")
    g = s["geometry"]
    geometry_keys = {"mode", "dimension", "side_um", "depth_um"}
    if "cells_per_axis" in g and "cells_xyz" not in g:
        geometry_keys.add("cells_per_axis")
    elif "cells_xyz" in g and "cells_per_axis" not in g:
        geometry_keys.add("cells_xyz")
    else:
        raise ValueError("geometry must give exactly one of cells_per_axis or cells_xyz")
    keys(g, geometry_keys, "geometry")
    if type(g["dimension"]) is not int or g["dimension"] not in (2, 3):
        raise ValueError("geometry.dimension must be 2 or 3")
    if "cells_per_axis" in g:
        if type(g["cells_per_axis"]) is not int or g["cells_per_axis"] < 1:
            raise ValueError("geometry.cells_per_axis must be a positive integer")
        counts = [g["cells_per_axis"]] * g["dimension"]
    else:
        counts = g["cells_xyz"]
        if (not isinstance(counts, list) or len(counts) != g["dimension"]
                or any(type(n) is not int or n < 1 for n in counts)):
            raise ValueError("geometry.cells_xyz must give positive integer counts in x, y, z order")
    if g["mode"] not in ("mixed", "spatial"):
        raise ValueError("supported geometry modes are mixed and spatial")
    if g["mode"] == "mixed" and any(n != 1 for n in counts):
        raise ValueError("mixed geometry requires one cell per axis")
    for key in ("side_um", "depth_um"):
        number(g[key], key, positive=True)
    if g["dimension"] == 3 and g["depth_um"] != g["side_um"]:
        raise ValueError("3D version-one meshes are cubic, depth_um must equal side_um")
    tr = s["transport"]
    transport_keys = {"boundary", "flow_um3_s", "diffusion_um2_s"}
    if "advection_scheme" in tr:
        transport_keys.add("advection_scheme")
    keys(tr, transport_keys, "transport")
    if tr["boundary"] != "x_feed_advective_outlet_reflecting_walls":
        raise ValueError(f"unsupported boundary {tr['boundary']!r}")
    for key in ("flow_um3_s", "diffusion_um2_s"):
        number(tr[key], key)
    scheme = tr.get("advection_scheme", "upwind")
    if scheme not in ("upwind", "centered"):
        raise ValueError("transport.advection_scheme must be upwind or centered")
    if scheme == "centered":
        nx = g["cells_per_axis"] if "cells_per_axis" in g else g["cells_xyz"][0]
        dx = g["side_um"] / nx
        velocity = tr["flow_um3_s"] / (g["side_um"] * g["depth_um"])
        if tr["diffusion_um2_s"]:
            peclet = abs(velocity) * dx / tr["diffusion_um2_s"]
        else:
            peclet = 0.0 if velocity == 0 else math.inf
        if peclet >= 2:
            raise ValueError("centered advection requires cell Peclet number below 2")
    keys(s["initial_uM"], ("old", "fresh"), "initial_uM")
    for label, amount in s["initial_uM"].items():
        number(amount, label)
    previous = 0
    if not isinstance(s["inlet"], list) or not s["inlet"]:
        raise ValueError("inlet requires a nonempty schedule")
    for phase in s["inlet"]:
        keys(phase, ("until_s", "old_uM", "fresh_uM"), "inlet phase")
        for key, value in phase.items():
            number(value, key)
        if phase["until_s"] <= previous:
            raise ValueError("inlet phase end times must increase from zero")
        previous = phase["until_s"]
    times = s["observations_s"]
    if not isinstance(times, list) or not times:
        raise ValueError("observations_s must be a nonempty list")
    for t in times:
        number(t, "observation time")
    if times[0] != 0 or times[-1] != previous or times != sorted(set(times)):
        raise ValueError("observations must increase from zero through the final inlet time")
    processes = s["processes"]
    if not isinstance(processes, dict) or processes.keys() - {"conversion", "uptake"}:
        raise ValueError(f"unsupported processes {processes!r}")
    if "conversion" in processes:
        keys(processes["conversion"], ("k_s",), "conversion")
        number(processes["conversion"]["k_s"], "k_s")
    if "uptake" in processes:
        uptake = processes["uptake"]
        keys(uptake, ("vmax_uM_s", "km_uM"), "uptake")
        number(uptake["vmax_uM_s"], "vmax_uM_s")
        number(uptake["km_uM"], "km_uM", positive=True)
    keys(s["numerics"], ("max_dt_s",), "numerics")
    number(s["numerics"]["max_dt_s"], "max_dt_s", positive=True)
