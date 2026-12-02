# Sequential study (Project 2, sequential part)

Produced by `hpc/jobs/poisson_seq.sub`, which runs `poisson_sequential_study.py`
(it imports the building blocks from `Poisson_modular.py`).

## How it was run

- LSF job 30348853, queue `hpc`, Xeon Gold 6226R node, all 32 slots reserved, one process
- Modules: `matplotlib/3.10.3-numpy-2.3.1-python-3.12.11` (Python 3.12.11, NumPy 2.3.1, one thread).
  This is a different software environment from the parallel runs (`hpc/config.sh`: Python 3.11.4,
  NumPy 1.24.3), so absolute times are not comparable between the two.
- Convergence / validation: N = 8, 16, 32, 48, 64, tolerance 1e-9 (maximum norm of the change
  between iterates), start from u = 0

## Used in the report (test 1, validation and convergence)

- `results_convergence.csv`, `table_convergence.tex`
- `fig_convergence`, `fig_error_vs_N`, `fig_slice` (.pdf and .png)
- `convergence_data.npz` (data behind the figures), `summary.json`

## Not used in the report

The same job also ran a sequential performance baseline (N = 16 ... 256, fixed number of sweeps).
It was left out of the report in favour of the 1-rank results of the parallel campaign
(`results/summary.csv`, exp1b with P = 1), which use the same environment as the parallel runs.

- `results_performance.csv`, `table_performance.tex`, `fig_performance` (.pdf and .png)
