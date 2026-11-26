#!/bin/bash
#BSUB -J fb_1node_c
#BSUB -q hpc
#BSUB -n 24
#BSUB -R "span[ptile=24]"
#BSUB -R "select[model == XeonE5_2650v4 && maxmem < 260000]"
#BSUB -R "rusage[mem=5GB]"
#BSUB -M 5GB
#BSUB -W 4:00
#BSUB -o results_fb/lsf_fb_1node_c_%J.out
#BSUB -e results_fb/lsf_fb_1node_c_%J.err
# fallback (see hpc/fallback.sh): exp 2 and exp 3 weak on 1 node (15 settings), ~80-100 min (-W >= 2.4x the slow estimate)
# - exp 2: P = 24 as 24x1x1, 6x4x1, 4x3x2, N = 72..576 (EXP2_N in fallback.sh), block
# - exp 3 weak: P = 1, 8 (spread) and 24 (block, full node), ~240^3 points per rank,
#   same sweeps for all (sweeps_for 240). P = 48 and 72 are in fb_2nodes / fb_3nodes
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh && source hpc/fallback.sh
job_init fb_1node_c 1 24

run_check 24 "$MAP_BLOCK"     # correctness first (~10 s), also when this job runs first

W=$(sweeps_for 240)
for rep in $(seq 1 "$REPEATS"); do
    for N in $EXP2_N; do
        S=$(sweeps_for "$N")
        run_case exp2 slabs   24 "$MAP_BLOCK" 24x1x1 "$N" "$S" "$rep"
        run_case exp2 pencils 24 "$MAP_BLOCK" 6x4x1  "$N" "$S" "$rep"
        run_case exp2 cubes   24 "$MAP_BLOCK" 4x3x2  "$N" "$S" "$rep"
    done
    run_case exp3weak spread 1  "$MAP_SPREAD" auto 240 "$W" "$rep"
    run_case exp3weak spread 8  "$MAP_SPREAD" auto 480 "$W" "$rep"
    run_case exp3weak block  24 "$MAP_BLOCK"  auto 692 "$W" "$rep"
done
