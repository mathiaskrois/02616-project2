#!/bin/bash
#BSUB -J two_nodes
#BSUB -q hpc
#BSUB -n 64
#BSUB -R "span[ptile=32]"
#BSUB -R "select[model == XeonGold6226R]"
#BSUB -R "rusage[mem=10GB]"
#BSUB -M 10GB
#BSUB -W 1:30
#BSUB -o results/lsf_two_nodes_%J.out
#BSUB -e results/lsf_two_nodes_%J.err
# the 2 node part of the multi node runs (split from three_nodes, 2 nodes are easier to get).
# ~45 min, -W kept short so backfill can start it
# - check_parallel P = 64
# - exp 1c: 32 ranks on 2 nodes (16+16, rankfile) + the same 32 ranks on 1 node in this job (base)
# - exp 3 strong P = 64 and weak P = 64 (N = 960)
# extra (not in the report table):
# - base: P = 32 on 1 node, so 1c and strong scaling compare nodes of the same job
# - exp2x: exp 2 at P = 64, N = 384, block + round robin. network test for H2 in case
#   three_nodes never gets nodes
# - diag96: slabs vs cubes at N = 64, 96, 128 with block and spread on 1 node, to check the
#   odd exp 2 result at N = 96 (slabs 2.5x faster than cubes)
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init two_nodes 2 32

run_check 64 "$MAP_BLOCK"

S960=$(sweeps_for 960)
W=$(sweeps_for 240)
S384=$(sweeps_for 384)
for rep in $(seq 1 "$REPEATS"); do
    run_case base  2nodejob 32 "$MAP_SPREAD"     auto 960 "$S960" "$rep"
    run_case exp1c 2nodes   32 "$MAP_1C_2NODES" auto 960 "$S960" "$rep"

    run_case exp3strong block 64 "$MAP_BLOCK" auto 960 "$S960" "$rep"

    run_case exp2x slabs      64 "$MAP_BLOCK" 64x1x1 384 "$S384" "$rep"
    run_case exp2x pencils    64 "$MAP_BLOCK" 8x8x1  384 "$S384" "$rep"
    run_case exp2x cubes      64 "$MAP_BLOCK" 4x4x4  384 "$S384" "$rep"
    run_case exp2x slabs_rr   64 "$MAP_RR"    64x1x1 384 "$S384" "$rep"
    run_case exp2x pencils_rr 64 "$MAP_RR"    8x8x1  384 "$S384" "$rep"
    run_case exp2x cubes_rr   64 "$MAP_RR"    4x4x4  384 "$S384" "$rep"

    for N in 64 96 128; do
        S=$(sweeps_for "$N")
        run_case diag96 slabs_block  32 "$MAP_BLOCK"  32x1x1 "$N" "$S" "$rep"
        run_case diag96 cubes_block  32 "$MAP_BLOCK"  4x4x2  "$N" "$S" "$rep"
        run_case diag96 slabs_spread 32 "$MAP_SPREAD" 32x1x1 "$N" "$S" "$rep"
        run_case diag96 cubes_spread 32 "$MAP_SPREAD" 4x4x2  "$N" "$S" "$rep"
    done

    run_case exp3weak block 64 "$MAP_BLOCK" auto 960 "$W" "$rep"
done
