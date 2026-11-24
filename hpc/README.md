# HPC runs for Project 2

Scripts and LSF jobs for Experiments 1–3 of the report (Table "All experiments").
The full description is in `experiment_plan/hpc_test_plan.tex`.

All commands are run from the project folder on the cluster (the folder that holds
`Poisson_parallel.py`). Always submit from that folder: the jobs use it as their working directory.

## 1. Once, on the login node

Copy the project to the cluster (only these files are needed):

```
Poisson_modular.py  Poisson_parallel.py  check_parallel.py  hpc/
```

Get the STREAM source (official site) and check the cluster:

```bash
wget -O hpc/stream/stream.c https://www.cs.virginia.edu/stream/FTP/Code/stream.c
bash hpc/preflight.sh      # queue limits, model string, slots per node, modules
```

The environment comes from DTU's own modules (`MODULES` in `hpc/config.sh`: Python 3.11.4,
numpy 1.24.3, mpi4py 3.1.4 on OpenMPI 4.1.5), so nothing has to be installed.

If `preflight.sh` warns about the model string, change `MODEL` in `hpc/config.sh`
**and** `select[model == ...]` in every `hpc/jobs/*.sh`. If it reports fewer than 32 job slots
per node, stop: the P lists no longer match the report.

Memory: DTU only accepts `-M` equal to `rusage[mem=...]` at this size (both per core), so every
job asks for 10 GB per core = 320 GB per node. A single rank at N = 1024 needs about 45 GB; the
calibration run in the setup job (one rank, N = 960, ~37 GB) shows whether the limit is applied
per node (as DTU's docs describe) before the long jobs start.

## 2. Setup job (correctness + calibration)

```bash
bsub < hpc/jobs/00_setup.sh
```

It checks every split of P = 32 against the sequential code and measures the one-rank speed at
N = 960. The result is written to `hpc/calibration.env` (`R1_MLUPS=...`). It sets the sweep count of
every other run so that a one-rank run takes about 200 s. Then regenerate the run list:

```bash
python hpc/list_runs.py    # checks coverage of the report table, writes the LaTeX tables
```

## 3. Experiment jobs

```bash
bash hpc/submit_all.sh                 # all 5 jobs (asks before submitting)
bash hpc/submit_all.sh three_nodes     # or only some
bash hpc/submit_all.sh --after 1234567 # queue them now, start after setup job 1234567 is done
bjobs                                  # status
```

With `--after`, the jobs wait for the setup job (`-w "done(id)"`) and read the calibration when
they start. If the setup job fails, they wait forever: kill them with `bkill`.

| Job | Nodes | Content |
|---|---|---|
| `exp1a_ranks` | 1 | STREAM, Exp 1a (P = 1…32, compact / spread, N = 960) |
| `exp1b_gridsize` | 1 | Exp 1b (P = 1, 32; N = 16…1024) |
| `exp2_shapes_1node` | 1 | Exp 2, P = 32 (slabs / pencils / cubes, N = 96…768) |
| `exp3_weak_1node` | 1 | Exp 3 weak, P = 1, 8, 27 |
| `three_nodes` | 3 | correctness P = 96, Exp 1c (32 ranks as 16 + 16 and 11 + 11 + 10, rank files), Exp 2 P = 96 (block + round-robin), Exp 3 strong P = 64, 96, weak P = 64, 96 |

Queue `hpc` does not accept exclusive jobs (`-x`). Every job therefore asks for all 32 slots of each
node it uses, so no other job can share those nodes, even when a run uses fewer ranks.

Each job writes to `results/<job>_<jobid>/`: one `.out` file per run, `env.txt`, `lscpu_<host>.txt`,
and `failures.txt` if a run failed. LSF's own log is `results/lsf_<job>_<jobid>.out`.

## 4. Collect

```bash
python hpc/collect_results.py
```

Writes `results/all_runs.csv` (every run), `results/summary.csv` (median / min / max of the
3 repeats per setting, bandwidth at 190–260 B per update, time per sweep and per point) and
`results/stream.csv`.

## Testing without the cluster

```bash
python hpc/list_runs.py                     # DRY_RUN of every job, nothing is executed
DRY_RUN=1 bash hpc/jobs/three_nodes.sh      # see the runs of one job
```
