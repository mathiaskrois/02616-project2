#!/bin/bash
# Submit the experiment jobs.
#   bash hpc/submit_all.sh                     all jobs (needs hpc/calibration.env from 00_setup)
#   bash hpc/submit_all.sh exp1a_ranks         only the named job(s)
#   bash hpc/submit_all.sh --after <jobid> ... queue now, start when setup job <jobid> is done;
#                                              the jobs read the calibration when they start
cd "$(dirname "$0")/.." && source hpc/config.sh

after=""
if [ "$1" = "--after" ]; then
    after=$2
    shift 2
    [ -n "$after" ] || { echo "--after needs a job id" >&2; exit 1; }
fi
if [ -z "$R1_MLUPS" ] && [ -z "$after" ]; then
    echo "R1_MLUPS is not set: run 'bsub < hpc/jobs/00_setup.sh' first, or use --after <setup jobid>." >&2
    exit 1
fi
mkdir -p "$RESULTS_DIR"
jobs=${*:-"exp1a_ranks exp1b_gridsize exp2_shapes_1node exp3_weak_1node three_nodes"}

if [ -n "$R1_MLUPS" ]; then
    echo "R1_MLUPS = $R1_MLUPS Mlup/s ->"
    for n in 16 64 96 240 384 768 960 1024; do echo "  sweeps_for $n = $(sweeps_for $n)"; done
else
    echo "Sweeps: read from hpc/calibration.env when each job starts (after job $after)."
fi
echo "Jobs: $jobs"
read -r -p "Submit? [y/N] " answer
[ "$answer" = "y" ] || exit 0
for j in $jobs; do
    if [ -n "$after" ]; then
        bsub -w "done($after)" < "hpc/jobs/$j.sh"
    else
        bsub < "hpc/jobs/$j.sh"
    fi
done
bjobs
