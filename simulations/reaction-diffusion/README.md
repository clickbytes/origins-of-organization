# When does depth change the result?

Run from the repository root with Python 3.10 or later. The reference needs the standard library only. Its complete sweep writes CSV to standard output. Select a single case to set dimension and grid resolution.

```sh
python3 simulations/reaction-diffusion/benchmark.py
python3 simulations/reaction-diffusion/benchmark.py --case opposed --dimension 3 --cells 32
python3 -m unittest tests.test_framework_benchmarks
```

The square represents the average through a 10 µm slab. The volume is a 10 µm cube. Both have periodic faces. The reference evaluates each shared-face flux once, then applies the local chemical step. Inputs, equations, eligibility and tolerances are fixed in the [protocol](../../iterations/I-0001.md). Scenarios are synthetic. At 1 µM, cells in the finest reference grid contain only about 18 molecules on average. A readout about single events would need a stochastic model. Step count is determined by the diffusion constraint. The script rejects a negative concentration if an explicit chemistry step becomes unsuitable.

One optional comparison uses an independent implementation with FiPy 4.0.3. Tested with Python 3.13.5, NumPy 2.2.4 and SciPy 1.15.3. Install these in a separate environment for replay. From the root on Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install FiPy==4.0.3 numpy==2.2.4 scipy==1.15.3
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 FIPY_SOLVERS=scipy .venv/bin/python simulations/reaction-diffusion/depth_profile.py
```

The FiPy script uses the stored reference CSV for its final discrepancy column. Both reaction partners are transported and converted. Total product is the accumulated reaction extent because the domain is closed. Separate implementations share the initial fields and physical coefficients. The 1D reduction assumes lateral uniformity and reflection symmetry at the two ends of the depth interval. See the [framework study](../../docs/SIMULATION_FRAMEWORK.md) for what would break this equivalence.
