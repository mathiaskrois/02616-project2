#!/bin/bash
#BSUB -J exp1b_gridsize
#BSUB -q hpc
#BSUB -n 32
#BSUB -R "span[ptile=32]"
#BSUB -R "select[model == XeonGold6226R]"
#BSUB -R "rusage[mem=10GB]"
#BSUB -M 10GB
#BSUB -W 4:00
#BSUB -o results/lsf_exp1b_gridsize_%J.out
#BSUB -e results/lsf_exp1b_gridsize_%J.err
# Exp 1b - grid size (16 settings).
#   P = 1 and 32 (cubes), N = 16, 32, 64, 128, 256, 512, 768, 1024, spread, 1 node.
#   Sweeps: sweeps_for N (one-rank run ~200 s), capped at MAX_SWEEPS for N <= 64.
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init exp1b_gridsize 1 32

for rep in $(seq 1 "$REPEATS"); do
    for N in 16 32 64 128 256 512 768 1024; do
        S=$(sweeps_for "$N")
        run_case exp1b spread 1  "$MAP_SPREAD" auto "$N" "$S" "$rep"
        run_case exp1b spread 32 "$MAP_SPREAD" auto "$N" "$S" "$rep"
    done
done
