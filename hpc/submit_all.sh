#!/bin/bash
# submit the jobs
#   bash hpc/submit_all.sh                     all (needs calibration.env from 00_setup)
#   bash hpc/submit_all.sh exp1a_ranks         only some
#   bash hpc/submit_all.sh --after <jobid> ... wait for setup job to finish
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
if [ -n "$FB_SMOKE" ]; then
    echo "FB_SMOKE is set in this shell: the jobs would run as a rehearsal. 'unset FB_SMOKE' first." >&2
    exit 1
fi
mkdir -p "$RESULTS_DIR" "$PROJECT_DIR/results_fb"
jobs=${*:-"exp1a_ranks exp1b_gridsize exp2_shapes_1node exp3_weak_1node two_nodes three_nodes"}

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
