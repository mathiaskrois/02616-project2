#!/bin/bash
# dress rehearsal of the fallback: submits the 5 hpc/jobs/fb_*.sh jobs w FB_SMOKE=1, so every run
# starts exactly as in the real job (same P, split, N, placement, nodes, memory) but w 2 sweeps,
# warm-up 1 and 1 repeat. ~5-15 min per job (-W 0:30), output in results_fbsmoke/. the jobs are
# named rh_<job> (fallback.sh stops a job if name and FB_SMOKE don't match). check with
#   python3 hpc/verify_runs.py results_fbsmoke --fallback --rehearsal --require-all
# run from a login shell (bsub on the PATH):  bash -l hpc/fb_rehearsal.sh
cd "$(dirname "$0")/.." || exit 1
mkdir -p results_fbsmoke
jobs="fb_1node_a fb_1node_b fb_1node_c fb_2nodes fb_3nodes"
echo "Rehearsal of: $jobs (as rh_<job>, 2 sweeps, 1 repeat, -W 0:30, results_fbsmoke/)"
read -r -p "Submit? [y/N] " answer
[ "$answer" = "y" ] || exit 0
export FB_SMOKE=1        # also passed w -env; the jobs print "REHEARSAL" in their LSF log
for j in $jobs; do
    bsub -J "rh_$j" -env "all, FB_SMOKE=1" -W 0:30 -o "results_fbsmoke/lsf_${j}_%J.out" \
         -e "results_fbsmoke/lsf_${j}_%J.err" < "hpc/jobs/$j.sh"
done
