#!/bin/bash
#BSUB -J fb_2nodes
#BSUB -q hpc
#BSUB -n 48
#BSUB -R "span[ptile=24]"
#BSUB -R "select[model == XeonE5_2650v4 && maxmem < 260000]"
#BSUB -R "rusage[mem=5GB]"
#BSUB -M 5GB
#BSUB -W 2:30
#BSUB -o results_fb/lsf_fb_2nodes_%J.out
#BSUB -e results_fb/lsf_fb_2nodes_%J.err
# fallback (see hpc/fallback.sh): the 2 node runs (3 settings + baseline), ~40-55 min (-W >= 2.4x the slow estimate)
# - check_parallel P = 48
# - exp 1c: 24 ranks on 2 nodes (12+12, rankfile) + the same 24 ranks on 1 node in this job (base)
# - exp 3 strong P = 48 (N = 960) and weak P = 48 (N = 872)
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh && source hpc/fallback.sh
job_init fb_2nodes 2 24

run_check 48 "$MAP_BLOCK"

S960=$(sweeps_for 960)
W=$(sweeps_for 240)
for rep in $(seq 1 "$REPEATS"); do
    run_case base  2nodejob 24 "$MAP_SPREAD"     auto 960 "$S960" "$rep"
    run_case exp1c 2nodes   24 "$MAP_1C_2NODES" auto 960 "$S960" "$rep"

    run_case exp3strong block 48 "$MAP_BLOCK" auto 960 "$S960" "$rep"

    run_case exp3weak block 48 "$MAP_BLOCK" auto 872 "$W" "$rep"
done
