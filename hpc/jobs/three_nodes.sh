#!/bin/bash
#BSUB -J three_nodes
#BSUB -q hpc
#BSUB -n 96
#BSUB -R "span[ptile=32]"
#BSUB -R "select[model == XeonGold6226R]"
#BSUB -R "rusage[mem=10GB]"
#BSUB -M 10GB
#BSUB -W 5:00
#BSUB -o results/lsf_three_nodes_%J.out
#BSUB -e results/lsf_three_nodes_%J.err
# everything on 3 nodes (96 slots). we take all slots so we have the nodes alone (no -x in hpc)
# - check_parallel P = 96
# - exp 1c: 32 ranks on 2 nodes (16+16) and 3 nodes (11+11+10) w rankfiles
# - exp 2 P = 96: 96x1x1, 12x8x1, 6x4x4, N = 96..768 + round robin at N = 384
# - exp 3 strong P = 64, 96 (N = 960) and weak P = 64, 96 (N = 960, 1104)
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init three_nodes 3 32

run_check 96 "$MAP_BLOCK"

S960=$(sweeps_for 960)
W=$(sweeps_for 240)
for rep in $(seq 1 "$REPEATS"); do
    run_case exp1c 2nodes 32 "$MAP_1C_2NODES" auto 960 "$S960" "$rep"
    run_case exp1c 3nodes 32 "$MAP_1C_3NODES" auto 960 "$S960" "$rep"

    for N in 96 192 384 768; do
        S=$(sweeps_for "$N")
        run_case exp2 slabs   96 "$MAP_BLOCK" 96x1x1 "$N" "$S" "$rep"
        run_case exp2 pencils 96 "$MAP_BLOCK" 12x8x1 "$N" "$S" "$rep"
        run_case exp2 cubes   96 "$MAP_BLOCK" 6x4x4  "$N" "$S" "$rep"
    done
    S=$(sweeps_for 384)
    run_case exp2 slabs_rr   96 "$MAP_RR" 96x1x1 384 "$S" "$rep"
    run_case exp2 pencils_rr 96 "$MAP_RR" 12x8x1 384 "$S" "$rep"
    run_case exp2 cubes_rr   96 "$MAP_RR" 6x4x4  384 "$S" "$rep"

    run_case exp3strong block 64 "$MAP_BLOCK" auto 960 "$S960" "$rep"
    run_case exp3strong block 96 "$MAP_BLOCK" auto 960 "$S960" "$rep"

    run_case exp3weak block 64 "$MAP_BLOCK" auto 960  "$W" "$rep"
    run_case exp3weak block 96 "$MAP_BLOCK" auto 1104 "$W" "$rep"
done
