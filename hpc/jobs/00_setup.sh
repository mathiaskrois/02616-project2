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
# setup job, 1 node
# - env + lscpu
# - check_parallel with P = 32
# - calibration: 1 rank, N = 960, 5 sweeps x3 -> R1_MLUPS (median) in hpc/calibration.env
#   (the other jobs use it for the sweeps)
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
job_init setup 1 32

run_check 32 "$MAP_BLOCK" || exit 1    # stop if check fails

for rep in 1 2 3; do
    run_case calib single 1 "$MAP_SPREAD" auto 960 5 "$rep"
done
[ -n "$DRY_RUN" ] && exit 0

r1=$(grep -h '^CSV,calib' "$OUT_DIR"/calib_*.out | cut -d, -f16 | sort -g | sed -n 2p)
if [ -n "$r1" ]; then
    if ! echo "R1_MLUPS=$r1" > hpc/calibration.env || ! grep -q "^R1_MLUPS=$r1\$" hpc/calibration.env; then
        echo "Could not write hpc/calibration.env (R1_MLUPS=$r1)" >&2
        exit 1
    fi
    echo "Calibration: R1_MLUPS=$r1 Mlup/s (written to hpc/calibration.env)"
    for n in 16 32 64 128 240 256 512 768 960 1024; do
        echo "  sweeps_for $n = $(R1_MLUPS=$r1 sweeps_for $n)"
    done
else
    echo "Calibration FAILED, see $OUT_DIR" >&2
    exit 1
fi
