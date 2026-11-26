# HPC runs

Jobs for experiment 1-3 in the report (table "All experiments"). More details in
`experiment_plan/hpc_test_plan.tex`.

Run everything from the project folder on the cluster (where `Poisson_parallel.py` is), also bsub,
since the jobs use it as working dir.

## 1. First time (login node)

Copy these to the cluster:

```
Poisson_modular.py  Poisson_parallel.py  check_parallel.py  hpc/
```

Get STREAM and run preflight:

```bash
wget -O hpc/stream/stream.c https://www.cs.virginia.edu/stream/FTP/Code/stream.c
bash hpc/preflight.sh      # queue limits, cpu model, slots, modules
```

We use the DTU modules (see `MODULES` in `config.sh`: python 3.11.4, numpy 1.24.3, mpi4py 3.1.4,
openmpi 4.1.5) so no need to install anything.

If preflight complains about the model: change `MODEL` in `config.sh` AND `select[model == ...]` in
all the job scripts. If there are less than 32 slots per node then the P values don't fit the report
anymore.

Memory: DTU wants `-M` = `rusage[mem=...]` (per core) for big requests, so all jobs ask for 10 GB per
core (320 GB per node). 1 rank at N = 1024 needs ~45 GB. The calibration run in the setup job
(1 rank, N = 960, ~37 GB) checks that the limit is per node like the docs say.

## 2. Setup job

```bash
bsub < hpc/jobs/00_setup.sh
```

Runs check_parallel for P = 32 and measures 1 rank speed at N = 960 -> `hpc/calibration.env`
(`R1_MLUPS=...`). This decides the sweeps for all the other runs (~200 s for 1 rank).
After that run list_runs again:

```bash
python hpc/list_runs.py    # checks against report table + makes the latex tables
```

## 3. Experiments

```bash
bash hpc/submit_all.sh                 # all 6 jobs (asks first)
bash hpc/submit_all.sh three_nodes     # only some
bash hpc/submit_all.sh --after 1234567 # wait for setup job 1234567
bjobs
```

With `--after` the jobs wait for the setup job (`-w "done(id)"`). If setup fails they just wait
forever so bkill them.

| Job | Nodes | What |
|---|---|---|
| `exp1a_ranks` | 1 | STREAM + exp 1a (P = 1-32, compact/spread, N = 960) |
| `exp1b_gridsize` | 1 | exp 1b (P = 1, 32, N = 16-1024) |
| `exp2_shapes_1node` | 1 | exp 2 P = 32 (slabs/pencils/cubes, N = 96-768) |
| `exp3_weak_1node` | 1 | exp 3 weak P = 1, 8, 27 |
| `two_nodes` | 2 | check P = 64, exp 1c (16+16 w rankfile), exp 3 strong + weak P = 64. extra: 1 node baseline, exp 2 P = 64 at N = 384 (block + round robin), re-check of exp 2 at N = 96 |
| `three_nodes` | 3 | check P = 96, exp 1c (11+11+10 w rankfile), exp 2 P = 96 (block + round robin), exp 3 strong + weak P = 96. extra: 1 node baseline |

Note: queue hpc doesn't allow `-x`, so the jobs take all 32 slots on each node to get the nodes alone.

Output goes to `results/<job>_<jobid>/` (one .out per run, env.txt, lscpu, failures.txt if
something failed). LSF log is `results/lsf_<job>_<jobid>.out`.

## 4. Collect results

```bash
python hpc/collect_results.py
```

-> `results/all_runs.csv`, `results/summary.csv` (median/min/max of the 3 repeats, bandwidth,
time per sweep etc.) and `results/stream.csv`.

## Testing locally

```bash
python hpc/list_runs.py                     # dry run of all jobs
DRY_RUN=1 bash hpc/jobs/three_nodes.sh      # one job
```
