#!/bin/bash
#BSUB -J smoke_test
#BSUB -q hpc
#BSUB -n 72
#BSUB -R "span[ptile=24]"
#BSUB -R "select[model == XeonE5_2650v4]"
#BSUB -R "rusage[mem=2GB]"
#BSUB -M 2GB
#BSUB -W 0:15
#BSUB -o results_smoke/lsf_smoke_rankfile_%J.out
#BSUB -e results_smoke/lsf_smoke_rankfile_%J.err
# Functional test of the rank files used in Exp 1c, on 3 FULL nodes (2 x 12 cores,
# a node type that is usually free). Each run's PLACEMENT table must show the
# ranks split over the hosts as in the file name, alternating sockets.
#   - first, without the fix: plain mpirun --rankfile (LSF's affinity file wins)
#   - then run_case with rank files 4+4, 16+16 and 11+11+10 (as Exp 1c)
# Submit from the project folder:  mkdir -p results_smoke && bsub < hpc/jobs/smoke_test_rankfile.sh
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
RESULTS_DIR="$PROJECT_DIR/results_smoke"
job_init smoke_test 3 24

if [ -z "$DRY_RUN" ]; then
    echo "LSB_AFFINITY_HOSTFILE=$LSB_AFFINITY_HOSTFILE"
    echo "=== plain mpirun --rankfile (no fix), 4+4:"
    mpirun -n 8 --rankfile "$(make_rankfile 4+4)" --report-bindings true 2>&1 |
        grep -o '\[[^]]*\] MCW rank [0-9]* bound to socket [0-9]*\[core [0-9]*' | sort -t' ' -k3n
fi

run_case smokerf rf4+4     8  rankfile_4+4      auto 64 20 1
run_case smokerf rf16+16   32 rankfile_16+16    auto 96 20 1
run_case smokerf rf11+11+10 32 rankfile_11+11+10 auto 96 20 1

[ -n "$DRY_RUN" ] && exit 0
for f in "$OUT_DIR"/smokerf_*.out; do
    echo "=== $(basename "$f"): ranks per host / socket"
    grep -o '\[[^]]*\] MCW rank [0-9]* bound to socket [0-9]' "$f" |
        awk '{print $1, "socket", $NF}' | sort | uniq -c
done
echo "=== failures"; cat "$OUT_DIR/failures.txt" 2>/dev/null || echo none
