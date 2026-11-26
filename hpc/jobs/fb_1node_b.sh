#!/bin/bash
#BSUB -J fb_1node_b
#BSUB -q hpc
#BSUB -n 24
#BSUB -R "span[ptile=24]"
#BSUB -R "select[model == XeonE5_2650v4 && maxmem < 260000]"
#BSUB -R "rusage[mem=5GB]"
#BSUB -M 5GB
#BSUB -W 4:30
#BSUB -o results_fb/lsf_fb_1node_b_%J.out
#BSUB -e results_fb/lsf_fb_1node_b_%J.err
# fallback (see hpc/fallback.sh): exp 1b on 1 node (16 settings), ~90-100 min (-W >= 2.4x the slow estimate)
# P = 1 and 24, N = 16..1024, spread. small N is capped at MAX_SWEEPS
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh && source hpc/fallback.sh
job_init fb_1node_b 1 24

run_check 24 "$MAP_BLOCK"     # correctness first (~10 s), also when this job runs first

for rep in $(seq 1 "$REPEATS"); do
    for N in 16 32 64 128 256 512 768 1024; do
        S=$(sweeps_for "$N")
        run_case exp1b spread 1  "$MAP_SPREAD" auto "$N" "$S" "$rep"
        run_case exp1b spread 24 "$MAP_SPREAD" auto "$N" "$S" "$rep"
    done
done
