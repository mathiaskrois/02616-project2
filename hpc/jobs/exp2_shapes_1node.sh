#!/bin/bash
#BSUB -J exp2_shapes_1node
#BSUB -q hpc
#BSUB -n 32
#BSUB -R "span[ptile=32]"
#BSUB -R "select[model == XeonGold6226R]"
#BSUB -R "rusage[mem=10GB]"
#BSUB -M 10GB
#BSUB -W 2:00
#BSUB -o results/lsf_exp2_shapes_1node_%J.out
#BSUB -e results/lsf_exp2_shapes_1node_%J.err
# exp 2 - slabs/pencils/cubes, P = 32 on 1 node (12 settings)
# 32x1x1, 8x4x1, 4x4x2, N = 96..768
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init exp2_shapes_1node 1 32

for rep in $(seq 1 "$REPEATS"); do
    for N in 96 192 384 768; do
        S=$(sweeps_for "$N")
        run_case exp2 slabs   32 "$MAP_BLOCK" 32x1x1 "$N" "$S" "$rep"
        run_case exp2 pencils 32 "$MAP_BLOCK" 8x4x1  "$N" "$S" "$rep"
        run_case exp2 cubes   32 "$MAP_BLOCK" 4x4x2  "$N" "$S" "$rep"
    done
done
