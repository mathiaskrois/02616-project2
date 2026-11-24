#!/bin/bash
# Shared settings and helpers for every HPC job (sourced, not run).
#
#   source hpc/config.sh
#
# Environment switches:
#   DRY_RUN=1  only print what would run (used by hpc/list_runs.py, works on a laptop)
#   LOCAL=1    run for real on a laptop: no modules, plain "mpirun -n P"

# --- Paths -----------------------------------------------------------------
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RESULTS_DIR="$PROJECT_DIR/results"

# --- Cluster environment (check with hpc/preflight.sh) ---------------------
# DTU's own builds: Python 3.11.4, numpy 1.24.3, mpi4py 3.1.4 on OpenMPI 4.1.5
# (built with LSF support); they also load gcc 12.3.0. No venv needed.
MODULES="numpy/1.24.3-python-3.11.4-openblas-0.3.23 mpi4py/3.1.4-python-3.11.4-openmpi-4.1.5"
MODEL="XeonGold6226R"                            # 28 nodes, 32 cores; also in every #BSUB select[]
CORES_PER_NODE=32

# --- Measurement rules (report, "How we measure") --------------------------
TARGET_S=200        # sweeps chosen so a one-rank run takes ~3-4 min (200 s timed)
MIN_SWEEPS=10
MAX_SWEEPS=50000    # cap for tiny grids (Exp 1b, N <= 64), see hpc_test_plan.tex
WARMUP=3            # untimed warm-up sweeps before every timed run
REPEATS=3           # every setting 3 times, interleaved, median reported

# Single-rank speed at N=960 in Mlup/s, measured by jobs/00_setup.sh, which
# writes it to hpc/calibration.env. Leave empty here.
R1_MLUPS=""
if [ -f "$PROJECT_DIR/hpc/calibration.env" ]; then
    source "$PROJECT_DIR/hpc/calibration.env"
fi

# --- Placements -> OpenMPI 4.1 --map-by -------------------------------------
MAP_COMPACT="core"     # fill socket 0, then socket 1
MAP_SPREAD="socket"    # alternate between the two sockets
MAP_BLOCK="core"       # fill node 1, then node 2, ...
MAP_RR="node"          # round-robin: rank r on node r mod (#nodes)
# Exp 1c: same 32 ranks on 2 or 3 full nodes. Queue hpc does not accept -x, so
# the job holds whole nodes (32 slots each) and an explicit rank file places
# 16 + 16 or 11 + 11 + 10 ranks, alternating sockets inside each node.
MAP_1C_2NODES="rankfile_16+16"
MAP_1C_3NODES="rankfile_11+11+10"

PYTHON="python3"       # replaced by the module python in job_init

# ---------------------------------------------------------------------------
# sweeps_for N [TARGET_S]: fixed sweep count for grid size N, the same for
# every P, so that one rank would need about TARGET_S seconds:
#     sweeps = TARGET_S * R1_MLUPS * 1e6 / N^3, clamped to [MIN_SWEEPS, MAX_SWEEPS]
# Before calibration it returns the placeholder "S(N)" (fine for DRY_RUN only).
sweeps_for() {
    local n=$1 target=${2:-$TARGET_S}
    if [ -z "$R1_MLUPS" ]; then
        echo "S($n)"
        return
    fi
    awk -v n="$n" -v t="$target" -v r="$R1_MLUPS" -v lo="$MIN_SWEEPS" -v hi="$MAX_SWEEPS" \
        'BEGIN { s = int(t * r * 1e6 / (n * n * n) + 0.5); if (s < lo) s = lo; if (s > hi) s = hi; print s }'
}

# cpu_info: lscpu on Linux, sysctl on a Mac
cpu_info() {
    lscpu 2>/dev/null || sysctl -n machdep.cpu.brand_string 2>/dev/null || echo "no cpu info"
}

# mpi_flags MAP: placement flags for mpirun (none in LOCAL mode).
# MAP is an OpenMPI --map-by value, or rankfile_A+B+... (see make_rankfile).
mpi_flags() {
    if [ -n "$LOCAL" ]; then
        return
    fi
    local env_flags="-x PATH -x LD_LIBRARY_PATH -x OMP_NUM_THREADS -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS"
    case "$1" in
        rankfile_*) echo "--rankfile $(make_rankfile "${1#rankfile_}") --report-bindings $env_flags" ;;
        *)          echo "--map-by $1 --bind-to core --report-bindings $env_flags" ;;
    esac
}

# make_rankfile A+B+...: writes an OpenMPI rank file with A ranks on the job's
# first host, B on the second, ...; inside a node the ranks alternate between
# socket 0 and 1 (spread). Prints the file name.
make_rankfile() {
    local counts=$1 file="$OUT_DIR/rankfile_$1.txt"
    local hosts
    hosts=$(echo ${LSB_MCPU_HOSTS:-$(hostname) 32} | awk '{for (i = 1; i <= NF; i += 2) print $i}')
    echo "$counts" | tr '+' '\n' | paste - <(echo "$hosts" | head -n "$(echo "$counts" | tr '+' '\n' | wc -l)") |
        awk '{ for (j = 0; j < $1; j++) printf "rank %d=%s slot=%d:%d\n", r++, $2, j % 2, int(j / 2) }' > "$file"
    echo "$file"
}

load_cluster_env() {
    if ! command -v module >/dev/null 2>&1; then
        source /etc/profile >/dev/null 2>&1 || true
    fi
    module purge >/dev/null 2>&1
    module load $MODULES >/dev/null 2>&1 || { echo "module load failed: $MODULES" >&2; exit 1; }
    PYTHON="$(command -v python3)"
}

# ---------------------------------------------------------------------------
# job_init NAME NODES PTILE
#   Loads the environment, creates results/<NAME>_<jobid>/, saves env.txt and
#   lscpu of every host. In DRY_RUN mode it only records the job layout.
job_init() {
    JOB_NAME=$1
    JOB_NODES=$2
    JOB_PTILE=$3
    cd "$PROJECT_DIR" || exit 1
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
    if [ -n "$DRY_RUN" ]; then
        echo "DRYJOB|$JOB_NAME|$JOB_NODES|$JOB_PTILE"
        return
    fi
    if [ -z "$R1_MLUPS" ] && [ "$JOB_NAME" != "setup" ] && [ "$JOB_NAME" != "smoke_test" ]; then
        echo "R1_MLUPS is not set (no hpc/calibration.env): run jobs/00_setup.sh first" >&2
        exit 1
    fi
    if [ -z "$LOCAL" ]; then
        load_cluster_env
    fi
    OUT_DIR="$RESULTS_DIR/${JOB_NAME}_${LSB_JOBID:-local$$}"
    mkdir -p "$OUT_DIR"
    {
        echo "job: $JOB_NAME  id: ${LSB_JOBID:-local}  date: $(date)"
        echo "hosts: $(echo ${LSB_HOSTS:-$(hostname)} | tr ' ' '\n' | sort | uniq -c | tr '\n' ' ')"
        echo "R1_MLUPS=$R1_MLUPS  TARGET_S=$TARGET_S  WARMUP=$WARMUP  REPEATS=$REPEATS"
        echo "--- modules";  module list 2>&1
        echo "--- mpirun";   mpirun --version 2>&1 | head -3
        echo "--- python";   "$PYTHON" -c "import sys, numpy, mpi4py; from mpi4py import MPI; print(sys.version); print('numpy', numpy.__version__, 'mpi4py', mpi4py.__version__); print(MPI.Get_library_version().strip())"
        echo "--- pip freeze"; "$PYTHON" -m pip freeze 2>/dev/null
    } > "$OUT_DIR/env.txt" 2>&1
    if [ -z "$LOCAL" ]; then
        # one process per node writes that node's lscpu
        mpirun --map-by ppr:1:node bash -c "lscpu > '$OUT_DIR'/lscpu_\$(hostname).txt"
    else
        cpu_info > "$OUT_DIR/lscpu_$(hostname).txt"
    fi
    echo "Results go to $OUT_DIR"
}

# ---------------------------------------------------------------------------
# run_case EXP VARIANT P MAP DIMS N SWEEPS REP
#   One timed run of Poisson_parallel.py. DIMS is "auto" (MPI.Compute_dims) or
#   e.g. "8x4x1". Output: results/<job>/<EXP>_<VARIANT>_P<P>_<DIMS>_N<N>_r<REP>.out,
#   starting with the command and lscpu of the first host. A failed run is
#   logged in failures.txt and the job continues.
run_case() {
    local exp=$1 variant=$2 p=$3 map=$4 dims=$5 n=$6 sweeps=$7 rep=$8
    local label="$exp:$variant:r$rep"
    if [ -n "$DRY_RUN" ]; then
        echo "DRYRUN|$JOB_NAME|$JOB_NODES|$JOB_PTILE|$exp|$variant|$p|$map|$dims|$n|$sweeps|$rep"
        return
    fi
    local out="$OUT_DIR/${exp}_${variant}_P${p}_${dims}_N${n}_r${rep}.out"
    # array, so paths with spaces stay one argument
    local cmd=(mpirun -n "$p" $(mpi_flags "$map")
               "$PYTHON" "$PROJECT_DIR/Poisson_parallel.py"
               --N "$n" --max_iter "$sweeps" --tol 0 --warmup "$WARMUP" --label "$label")
    if [ "$dims" != "auto" ]; then
        cmd+=(--dims ${dims//x/ })
    fi
    {
        echo "# $(date)  $label"
        echo "# ${cmd[*]}"
        cpu_info | sed 's/^/# lscpu: /'
    } > "$out"
    echo "$(date +%T) $label  P=$p map=$map dims=$dims N=$n sweeps=$sweeps"
    "${cmd[@]}" >> "$out" 2>&1
    local rc=$?
    if [ $rc -ne 0 ] || ! grep -q '^CSV,' "$out"; then
        echo "FAILED rc=$rc $out" | tee -a "$OUT_DIR/failures.txt"
    fi
}

# run_check P MAP: correctness check (every split of P vs the sequential code)
run_check() {
    local p=$1 map=$2
    if [ -n "$DRY_RUN" ]; then
        echo "DRYCHECK|$JOB_NAME|$p|$map"
        return
    fi
    local out="$OUT_DIR/check_parallel_P${p}.txt"
    mpirun -n "$p" $(mpi_flags "$map") "$PYTHON" "$PROJECT_DIR/check_parallel.py" > "$out" 2>&1
    echo "check_parallel P=$p: $(tail -1 "$out")"
    if [ "$(tail -1 "$out")" != "ALL OK" ]; then
        echo "FAILED check_parallel P=$p, see $out" | tee -a "$OUT_DIR/failures.txt"
        return 1
    fi
}
