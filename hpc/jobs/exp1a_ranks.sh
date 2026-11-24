#!/bin/bash
#BSUB -J exp1a_ranks
#BSUB -q hpc
#BSUB -n 32
#BSUB -R "span[ptile=32]"
#BSUB -R "select[model == XeonGold6226R]"
#BSUB -R "rusage[mem=10GB]"
#BSUB -M 10GB
#BSUB -W 4:00
#BSUB -o results/lsf_exp1a_ranks_%J.out
#BSUB -e results/lsf_exp1a_ranks_%J.err
# exp 1a - number of ranks on 1 node (16 settings)
# P = 1..32, N = 960, compact and spread
# STREAM first on same node (1-32 threads)
# also used for exp 1c (1 node) and exp 3 strong P <= 32
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init exp1a_ranks 1 32

RANKS="1 2 4 8 12 16 24 32"

# STREAM
if [ -n "$DRY_RUN" ]; then
    for bind in close spread; do for t in $RANKS; do echo "DRYSTREAM|$JOB_NAME|$bind|$t"; done; done
elif bash hpc/stream/build_stream.sh "$OUT_DIR/stream"; then
    for bind in close spread; do
        for t in $RANKS; do
            OMP_NUM_THREADS=$t OMP_PLACES=cores OMP_PROC_BIND=$bind \
                "$OUT_DIR/stream" > "$OUT_DIR/stream_${bind}_t${t}.txt" 2>&1
            echo "STREAM $bind t=$t: $(grep '^Triad' "$OUT_DIR/stream_${bind}_t${t}.txt")"
        done
    done
else
    echo "STREAM skipped (no hpc/stream/stream.c)" | tee -a "$OUT_DIR/failures.txt"
fi

S=$(sweeps_for 960)
for rep in $(seq 1 "$REPEATS"); do
    for P in $RANKS; do
        run_case exp1a compact "$P" "$MAP_COMPACT" auto 960 "$S" "$rep"
        run_case exp1a spread  "$P" "$MAP_SPREAD"  auto 960 "$S" "$rep"
    done
done
