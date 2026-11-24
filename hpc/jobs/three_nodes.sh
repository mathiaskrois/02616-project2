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
# All runs on 3 full nodes (96 slots, 32 per node), block placement unless noted.
# Holding all 96 slots keeps the 3 nodes to ourselves (queue hpc does not accept -x).
#   correctness: every split of P = 96 against the sequential code
#   Exp 1c (2): the same 32 ranks (4x4x2), N = 960, spread, on 2 nodes (16 + 16) and
#               3 nodes (11 + 11 + 10) via rank files; the 1-node point is Exp 1a spread P=32
#   Exp 2, P = 96 (12): slabs 96x1x1, pencils 12x8x1, cubes 6x4x4; N = 96..768
#   Exp 2, round-robin (3): same shapes, N = 384, --map-by node
#   Exp 3 strong (2): P = 64 (4x4x4, fills nodes 1-2) and 96 (6x4x4), N = 960
#   Exp 3 weak (2): P = 64, N = 960 and P = 96, N = 1104, sweeps_for 240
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
