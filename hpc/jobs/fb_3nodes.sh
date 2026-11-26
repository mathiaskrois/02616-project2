#!/bin/bash
#BSUB -J fb_3nodes
#BSUB -q hpc
#BSUB -n 72
#BSUB -R "span[ptile=24]"
#BSUB -R "select[model == XeonE5_2650v4 && maxmem < 260000]"
#BSUB -R "rusage[mem=5GB]"
#BSUB -M 5GB
#BSUB -W 3:00
#BSUB -o results_fb/lsf_fb_3nodes_%J.out
#BSUB -e results_fb/lsf_fb_3nodes_%J.err
# fallback (see hpc/fallback.sh): the 3 node runs (18 settings + baseline), ~55-75 min (-W >= 2.4x the slow estimate)
# - check_parallel P = 72
# - exp 1c: 24 ranks on 3 nodes (8+8+8, rankfile) + the same 24 ranks on 1 node in this job (base)
# - exp 2 P = 72: 72x1x1, 9x8x1, 6x4x3, N = 72..576 + round robin at N = 288 (grid rank
#   file: every neighbour on another node), see fallback.sh
# - exp 3 strong P = 72 (N = 960) and weak P = 72 (N = 998)
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh && source hpc/fallback.sh
job_init fb_3nodes 3 24

run_check 72 "$MAP_BLOCK"

S960=$(sweeps_for 960)
W=$(sweeps_for 240)
for rep in $(seq 1 "$REPEATS"); do
    run_case base  3nodejob 24 "$MAP_SPREAD"     auto 960 "$S960" "$rep"
    run_case exp1c 3nodes   24 "$MAP_1C_3NODES" auto 960 "$S960" "$rep"

    for N in $EXP2_N; do
        S=$(sweeps_for "$N")
        run_case exp2 slabs   72 "$MAP_BLOCK" 72x1x1 "$N" "$S" "$rep"
        run_case exp2 pencils 72 "$MAP_BLOCK" 9x8x1  "$N" "$S" "$rep"
        run_case exp2 cubes   72 "$MAP_BLOCK" 6x4x3  "$N" "$S" "$rep"
    done
    S=$(sweeps_for "$RR_N")
    run_case exp2 slabs_rr   72 "$MAP_RR" 72x1x1 "$RR_N" "$S" "$rep"
    run_case exp2 pencils_rr 72 "$MAP_RR" 9x8x1  "$RR_N" "$S" "$rep"
    run_case exp2 cubes_rr   72 "$MAP_RR" 6x4x3  "$RR_N" "$S" "$rep"

    run_case exp3strong block 72 "$MAP_BLOCK" auto 960 "$S960" "$rep"

    run_case exp3weak block 72 "$MAP_BLOCK" auto 998 "$W" "$rep"
done
