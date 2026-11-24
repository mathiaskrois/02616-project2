#!/bin/bash
#BSUB -J exp3_weak_1node
#BSUB -q hpc
#BSUB -n 32
#BSUB -R "span[ptile=32]"
#BSUB -R "select[model == XeonGold6226R]"
#BSUB -R "rusage[mem=10GB]"
#BSUB -M 10GB
#BSUB -W 3:00
#BSUB -o results/lsf_exp3_weak_1node_%J.out
#BSUB -e results/lsf_exp3_weak_1node_%J.err
# Exp 3 - weak scaling, the part that fits on 1 node (3 of 5 settings), spread.
#   ~240^3 points per rank: P = 1, 8, 27 with N = 240, 480, 720 (cubes).
#   One fixed sweep count for all weak runs: sweeps_for 240.
#   P = 64 and 96 run in three_nodes.sh with the same sweep count.
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init exp3_weak_1node 1 32

W=$(sweeps_for 240)
for rep in $(seq 1 "$REPEATS"); do
    run_case exp3weak spread 1  "$MAP_SPREAD" auto 240 "$W" "$rep"
    run_case exp3weak spread 8  "$MAP_SPREAD" auto 480 "$W" "$rep"
    run_case exp3weak spread 27 "$MAP_SPREAD" auto 720 "$W" "$rep"
done
