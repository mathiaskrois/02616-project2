# 02616 Large-Scale Modelling, Project 2: The Poisson problem

Jacobi solver for the 3D Poisson problem on [-1, 1]^3, sequential (NumPy) and parallel (mpi4py).

## Requirements

Python 3 with numpy and mpi4py, and an MPI library (we used OpenMPI). matplotlib is only needed
for the plots. On the DTU HPC cluster we used the modules
`numpy/1.24.3-python-3.11.4-openblas-0.3.23` and `mpi4py/3.1.4-python-3.11.4-openmpi-4.1.5`.

## Files

| File | What it does |
|---|---|
| `Poisson_modular.py` | sequential Jacobi solver |
| `Poisson_parallel.py` | parallel Jacobi solver (Cartesian communicator, halo exchange) |
| `check_parallel.py` | compares the parallel and the sequential solver for every split of the ranks |
| `poisson_sequential_study.py` | sequential study in the report: convergence, error against the exact solution, slice (uses `Poisson_modular.py`) |
| `results_seq/` | output of the sequential study, see `results_seq/README.md` |
| `hpc/` | LSF job scripts for the experiments and the scripts that collect and plot the results, see `hpc/README.md` |
| `results/` | output of the runs used in the report (`summary.csv`, `stream.csv`, one `.out` file per run) |
| `experiment_plan/make_report_figures.py` | the hardware, roofline and decomposition figures in the report |

## How to run

Sequential solver, run to convergence:

```bash
python Poisson_modular.py --N 64 --tol 1e-9 --max_iter 300000
```

- `--N` interior points per dimension
- `--max_iter` maximum number of Jacobi sweeps
- `--tol` stop when the largest change between two iterations is below `tol` (0 = no check, so
  exactly `max_iter` sweeps are run)

Parallel solver, e.g. 8 ranks as slabs with a fixed number of sweeps:

```bash
mpirun -n 8 python Poisson_parallel.py --N 96 --dims 8 1 1 --tol 0 --max_iter 100
```

- `--dims Px Py Pz` ranks per direction, e.g. `8 1 1` (slabs), `4 2 1` (pencils), `2 2 2` (cubes).
  Default: `MPI.Compute_dims`
- `--warmup k` untimed sweeps before the timed run
- `--no_placement` do not print the node and cores of every rank

Both solvers print the wall-clock time, Mlup/s and the maximum error against the exact solution.
The parallel solver also prints the time spent in the halo exchange and in the stencil, and one
`CSV,...` line that `hpc/collect_results.py` reads.

Check that the parallel solver gives exactly the same result as the sequential one:

```bash
mpirun -n 8 python check_parallel.py
```

It prints `OK` or `FAIL` for every split and `ALL OK` at the end.

## Experiments and figures

The sequential study (table, convergence and slice figures in the report) is run with

```bash
python poisson_sequential_study.py --outdir results_seq
```

or on the cluster from the project folder with `bsub < hpc/jobs/poisson_seq.sub`.

The parallel experiments were run with LSF on DTU HPC (Intel Xeon Gold 6226R nodes). `hpc/README.md`
describes how to submit the jobs. After the jobs have finished:

```bash
python hpc/collect_results.py           # results/summary.csv, results/stream.csv
python hpc/report_figures.py figures/   # the figures of the Results section
python hpc/plot_results.py              # more plots in results/plots/
```

`experiment_plan/make_report_figures.py` writes into `02616___Large_scale_Modelling___Project_2/Billeder/`
(the report folder, not included here), so create that folder in the project folder before running it.
