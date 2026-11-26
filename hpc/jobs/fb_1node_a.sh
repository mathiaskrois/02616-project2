#!/bin/bash
#BSUB -J fb_1node_a
#BSUB -q hpc
#BSUB -n 24
#BSUB -R "span[ptile=24]"
#BSUB -R "select[model == XeonE5_2650v4 && maxmem < 260000]"
#BSUB -R "rusage[mem=8GB]"
#BSUB -M 8GB
#BSUB -W 2:30
#BSUB -o results_fb/lsf_fb_1node_a_%J.out
#BSUB -e results_fb/lsf_fb_1node_a_%J.err
# fallback (see hpc/fallback.sh): exp 1a on 1 node (16 settings), ~75 min
# P = 1..24, N = 960, compact and spread. correctness P = 24 and STREAM (1-24 threads) first
# also used for exp 1c (1 node) and exp 3 strong P <= 24
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh && source hpc/fallback.sh
job_init fb_1node_a 1 24

run_check 24 "$MAP_BLOCK"

RANKS="1 2 4 6 8 12 18 24"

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
