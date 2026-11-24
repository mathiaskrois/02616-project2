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
# Exp 1a - ranks on one node (report Table "All experiments", 16 settings).
#   P = 1, 2, 4, 8, 12, 16, 24, 32; N = 960; cubes (MPI.Compute_dims)
#   placements: compact (--map-by core) and spread (--map-by socket)
#   STREAM reference on the same node first: threads 1..32, close and spread.
# Reused by: Exp 1c (1 node) = spread P=32; Exp 3 strong P<=16 = spread,
#            Exp 3 strong P=32 (block) = compact P=32.
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init exp1a_ranks 1 32

RANKS="1 2 4 8 12 16 24 32"

# STREAM triad bandwidth on this node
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
