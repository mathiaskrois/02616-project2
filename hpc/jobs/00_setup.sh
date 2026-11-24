#!/bin/bash
#BSUB -J setup
#BSUB -q hpc
#BSUB -n 32
#BSUB -R "span[ptile=32]"
#BSUB -R "select[model == XeonGold6226R]"
#BSUB -R "rusage[mem=10GB]"
#BSUB -M 10GB
#BSUB -W 1:00
#BSUB -o results/lsf_setup_%J.out
#BSUB -e results/lsf_setup_%J.err
# Job 00 - setup, 1 node.
#   1. environment and lscpu
#   2. correctness: every split of P = 32 against the sequential code
#   3. calibration: one rank, N = 960, 5 sweeps, 3 times -> R1_MLUPS (median)
#      written to hpc/calibration.env, which sets the sweep counts of all other jobs
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init setup 1 32

run_check 32 "$MAP_BLOCK" || exit 1    # no calibration (and no dependent jobs) if wrong

for rep in 1 2 3; do
    run_case calib single 1 "$MAP_SPREAD" auto 960 5 "$rep"
done
[ -n "$DRY_RUN" ] && exit 0

r1=$(grep -h '^CSV,calib' "$OUT_DIR"/calib_*.out | cut -d, -f16 | sort -g | sed -n 2p)
if [ -n "$r1" ]; then
    echo "R1_MLUPS=$r1" > hpc/calibration.env
    echo "Calibration: R1_MLUPS=$r1 Mlup/s (written to hpc/calibration.env)"
    for n in 16 32 64 128 240 256 512 768 960 1024; do
        echo "  sweeps_for $n = $(R1_MLUPS=$r1 sweeps_for $n)"
    done
else
    echo "Calibration FAILED, see $OUT_DIR" >&2
    exit 1
fi
