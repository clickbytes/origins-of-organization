"""Local conservative transfers between substrate, mobile product and retained uptake."""
import math


def advance(mobile, retained, processes, dt):
    substrate, product = mobile
    converted = None
    if "conversion" in processes:
        converted = substrate * -math.expm1(-processes["conversion"]["k_s"] * dt)
        substrate -= converted
        product += converted
    if "uptake" in processes:
        p = processes["uptake"]
        fraction = dt * p["vmax_uM_s"] / (p["km_uM"] + substrate.sum(axis=0))
        consumed = substrate * fraction
        substrate -= consumed
        retained += consumed
    return converted
