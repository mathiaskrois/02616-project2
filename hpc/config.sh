#!/bin/bash
# settings + helper functions for all the jobs. source it, dont run it
#   source hpc/config.sh
# DRY_RUN=1  only print the runs (list_runs.py uses this, works on laptop)
# LOCAL=1    run on laptop, no modules, just mpirun -n P

# paths
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RESULTS_DIR="$PROJECT_DIR/results"

# cluster modules (check with preflight.sh)
# python 3.11.4, numpy 1.24.3, mpi4py 3.1.4, openmpi 4.1.5 (also loads gcc 12.3.0), no venv
MODULES="numpy/1.24.3-python-3.11.4-openblas-0.3.23 mpi4py/3.1.4-python-3.11.4-openmpi-4.1.5"
MODEL="XeonGold6226R"                            # 28 nodes w 32 cores. also in the #BSUB select[] lines!
CORES_PER_NODE=32

# measurement settings (see "How we measure" in report)
TARGET_S=200        # 1 rank run should take ~200 s
MIN_SWEEPS=10
MAX_SWEEPS=50000    # cap for small N in exp 1b
WARMUP=3            # warmup sweeps, not timed
REPEATS=3           # 3 repeats, take median

# 1 rank Mlup/s at N=960, set by jobs/00_setup.sh in calibration.env. leave empty
R1_MLUPS=""
if [ -f "$PROJECT_DIR/hpc/calibration.env" ]; then
    source "$PROJECT_DIR/hpc/calibration.env"
fi

# placements (--map-by)
MAP_COMPACT="core"     # fill socket 0, then socket 1
MAP_SPREAD="socket"    # alternate between the two sockets
MAP_BLOCK="core"       # fill node 1, then node 2, ...
MAP_RR="node"          # round robin, rank r on node r mod nodes
# exp 1c: 32 ranks on 2 or 3 nodes. cant use -x in queue hpc so we take the full nodes
# and use a rankfile with 16+16 or 11+11+10 ranks (alternating sockets)
MAP_1C_2NODES="rankfile_16+16"
MAP_1C_3NODES="rankfile_11+11+10"

PYTHON="python3"       # set to module python in job_init

# sweeps_for N [TARGET_S]
# sweeps = TARGET_S * R1_MLUPS * 1e6 / N^3 (between MIN_SWEEPS and MAX_SWEEPS), same for all P
# gives "S(N)" before calibration (only ok for DRY_RUN)
sweeps_for() {
    local n=$1 target=${2:-$TARGET_S}
    if [ -z "$R1_MLUPS" ]; then
        echo "S($n)"
        return
    fi
    awk -v n="$n" -v t="$target" -v r="$R1_MLUPS" -v lo="$MIN_SWEEPS" -v hi="$MAX_SWEEPS" \
        'BEGIN { s = int(t * r * 1e6 / (n * n * n) + 0.5); if (s < lo) s = lo; if (s > hi) s = hi; print s }'
}

# lscpu on linux, sysctl on mac
cpu_info() {
    lscpu 2>/dev/null || sysctl -n machdep.cpu.brand_string 2>/dev/null || echo "no cpu info"
}

# mpi_flags MAP [DIMS] -> mpirun flags. MAP is a --map-by value, rankfile_A+B+... or grid
# (grid needs DIMS, e.g. 6x4x3)
mpi_flags() {
    if [ -n "$LOCAL" ]; then
        return
    fi
    local env_flags="-x PATH -x LD_LIBRARY_PATH -x OMP_NUM_THREADS -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS"
    case "$1" in
        rankfile_*) echo "--rankfile $(make_rankfile "${1#rankfile_}") --report-bindings $env_flags" ;;
        grid)       echo "--rankfile $(make_gridfile "$2") --report-bindings $env_flags" ;;
        *)          echo "--map-by $1 --bind-to core --report-bindings $env_flags" ;;
    esac
}

# make_rankfile A+B+...  A ranks on first host, B on second etc, alternating socket 0/1
# prints the filename
make_rankfile() {
    local counts=$1 file="$OUT_DIR/rankfile_$1.txt"
    local hosts
    hosts=$(echo ${LSB_MCPU_HOSTS:-$(hostname) 32} | awk '{for (i = 1; i <= NF; i += 2) print $i}')
    echo "$counts" | tr '+' '\n' | paste - <(echo "$hosts" | head -n "$(echo "$counts" | tr '+' '\n' | wc -l)") |
        awk '{ for (j = 0; j < $1; j++) printf "rank %d=%s slot=%d:%d\n", r++, $2, j % 2, int(j / 2) }' > "$file"
    echo "$file"
}

# make_gridfile DXxDYxDZ  round robin where every neighbour is on another node: rank r w coords
# (x, y, z) (row major, as MPI Create_cart) goes to node (x+y+z) mod #nodes (the job's first
# JOB_NODES hosts), so ranks
# that differ by 1 in one coord are never on the same node. (--map-by node only does this when
# the strides of the split are not multiples of #nodes, e.g. not for 6x4x3 on 3 nodes.) inside a
# node the ranks alternate socket 0/1. prints the filename
make_gridfile() {
    local dims=$1 file="$OUT_DIR/gridfile_$1.txt"
    local hosts
    if ! [[ $dims =~ ^[0-9]+x[0-9]+x[0-9]+$ ]] || ! [[ $JOB_NODES =~ ^[0-9]+$ ]]; then
        echo "make_gridfile: needs dims like 6x4x3 and JOB_NODES (got '$dims', '$JOB_NODES')" >&2
        return 1
    fi
    hosts=$(echo ${LSB_MCPU_HOSTS:-$(hostname) 32} | awk '{for (i = 1; i <= NF; i += 2) print $i}' |
            head -n "$JOB_NODES" | tr '\n' ' ')
    awk -v dims="$dims" -v hosts="$hosts" 'BEGIN {
        split(dims, d, "x"); n = split(hosts, h, " ")
        for (r = 0; r < d[1] * d[2] * d[3]; r++) {
            k = (int(r / (d[2] * d[3])) + int(r / d[3]) % d[2] + r % d[3]) % n
            j = c[k]++
            printf "rank %d=%s slot=%d:%d\n", r, h[k + 1], j % 2, int(j / 2)
        } }' > "$file"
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

# job_init NAME NODES PTILE
# loads modules, makes results/<NAME>_<jobid>/, saves env.txt + lscpu of each host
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
    # Stop at once if results cannot be written (e.g. home quota full): otherwise
    # every run fails silently and LSF still reports "Done successfully".
    if ! mkdir -p "$OUT_DIR" ||
       ! dd if=/dev/zero of="$OUT_DIR/.space_test" bs=1M count=50 status=none 2>/dev/null; then
        rm -f "$OUT_DIR/.space_test"
        echo "ERROR: cannot write 50 MB to $OUT_DIR (home quota full? run getquota_zhome.sh)" >&2
        exit 2
    fi
    rm -f "$OUT_DIR/.space_test"
    JOB_FAILS=0
    trap job_exit EXIT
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
        # lscpu from each node
        mpirun --map-by ppr:1:node bash -c "lscpu > '$OUT_DIR'/lscpu_\$(hostname).txt"
    else
        cpu_info > "$OUT_DIR/lscpu_$(hostname).txt"
    fi
    echo "Results go to $OUT_DIR"
}

# job_exit: EXIT trap set by job_init. The job ends with a non-zero code if any
# run or check failed, so bjobs/bhist show "Exit" instead of "Done", and jobs
# waiting on -w "done(...)" do not start.
job_exit() {
    local rc=$?
    if [ "${JOB_FAILS:-0}" -gt 0 ] || [ -s "$OUT_DIR/failures.txt" ]; then
        echo "=== $JOB_FAILS failed step(s), see $OUT_DIR/failures.txt" >&2
        [ "$rc" -eq 0 ] && rc=1
    fi
    exit "$rc"
}

# run_case EXP VARIANT P MAP DIMS N SWEEPS REP
# one run of Poisson_parallel.py. DIMS = auto or fx 8x4x1
# output in results/<job>/<EXP>_<VARIANT>_P<P>_<DIMS>_N<N>_r<REP>.out
# if it fails its written in failures.txt and the job keeps going
run_case() {
    local exp=$1 variant=$2 p=$3 map=$4 dims=$5 n=$6 sweeps=$7 rep=$8
    local label="$exp:$variant:r$rep"
    if [ -n "$DRY_RUN" ]; then
        echo "DRYRUN|$JOB_NAME|$JOB_NODES|$JOB_PTILE|$exp|$variant|$p|$map|$dims|$n|$sweeps|$rep"
        return
    fi
    local out="$OUT_DIR/${exp}_${variant}_P${p}_${dims}_N${n}_r${rep}.out"
    # array bc of spaces in paths
    local pre=()
    # Under LSF, OpenMPI 4.1 replaces --rankfile with LSF's own affinity file
    # (LSB_AFFINITY_HOSTFILE), so hide that file from mpirun for rank-file runs
    if [[ "$map" == rankfile_* || "$map" == grid ]] && [ -z "$LOCAL" ]; then
        pre=(env -u LSB_AFFINITY_HOSTFILE)
    fi
    local cmd=("${pre[@]}" mpirun -n "$p" $(mpi_flags "$map" "$dims")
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
        JOB_FAILS=$((JOB_FAILS + 1))
        echo "FAILED rc=$rc $out" | tee -a "$OUT_DIR/failures.txt"
    fi
}

# run_check P MAP: runs check_parallel.py
run_check() {
    local p=$1 map=$2
    if [ -n "$DRY_RUN" ]; then
        echo "DRYCHECK|$JOB_NAME|$p|$map"
        return
    fi
    local out="$OUT_DIR/check_parallel_P${p}.txt"
    mpirun -n "$p" $(mpi_flags "$map") "$PYTHON" "$PROJECT_DIR/check_parallel.py" > "$out" 2>&1
    local rc=$?
    # not tail -1: mpirun may print notes after the last line of a multi node run
    echo "check_parallel P=$p: rc=$rc, $(grep -x 'ALL OK' "$out" || grep -m1 'FAILED' "$out" || tail -1 "$out")"
    if [ $rc -ne 0 ] || ! grep -qx 'ALL OK' "$out"; then
        JOB_FAILS=$((JOB_FAILS + 1))
        echo "FAILED check_parallel P=$p, see $out" | tee -a "$OUT_DIR/failures.txt"
        return 1
    fi
}
