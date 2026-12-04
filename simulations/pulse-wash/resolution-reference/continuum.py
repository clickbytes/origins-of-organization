"""Numerically invert the continuum step response, independently of any spatial mesh.
Run: python continuum.py continuum.csv (requires mpmath==1.3.0).
"""
import csv
from functools import lru_cache
import sys
import mpmath as mp

mp.mp.dps = 45
D, v, L = mp.mpf("0.1"), mp.mpf("1"), mp.mpf("10")
N = 32
h = L/N
times = [0,10,15,20,30,60]


@lru_cache(maxsize=None)
def step(t, j, degree):
    if t <= 0:
        return 0.0
    a, b = j*h, (j+1)*h

    def transform(s):
        # Laplace-domain solution of D c''-v c'-s c=0. Inlet flux v/s
        # (unit step), zero outlet gradient. Average exactly over [a,b].
        root = mp.sqrt(v*v+4*D*s)
        rp, rm = (v+root)/(2*D), -2*s/(v+root)
        amplitude = (v/s) / (D*(rp-rm*rm/rp*mp.exp((rm-rp)*L)))
        left = (mp.exp(rm*b)-mp.exp(rm*a))/(rm*h)
        right = mp.exp(rm*L)*(mp.exp(rp*(b-L))-mp.exp(rp*(a-L)))/(rp*h)
        return amplitude*(left-rm/rp*right)

    return float(mp.invertlaplace(transform, t, method="talbot", degree=degree))


with open(sys.argv[1], "x", newline="") as stream:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["time_s", "bin", "old_uM", "fresh_uM"])
    for t in times:
        for j in range(N):
            # Old is a uniform initial state with its steady feed switched off.
            # Fresh is the difference of two inlet steps spaced by ten seconds.
            for age in {t, t-10}:
                assert abs(step(age,j,56)-step(age,j,80)) < 1e-8, (age,j)
            writer.writerow([t, j, 1-step(t,j,80), step(t,j,80)-step(t-10,j,80)])
