#!/bin/bash
# fallback campaign: the whole plan (exp 1-3, 75 settings) on XeonE5_2650v4 nodes (2 x 12 cores)
# instead of XeonGold6226R, so all results come from one node type even if the 6226R multi node
# jobs never start. sourced after config.sh by the hpc/jobs/fb_*.sh jobs:
#   source hpc/config.sh && source hpc/fallback.sh
# same N and sweeps as the main runs (calibration.env), so a 1 rank run takes ~4 min here
# (~50 Mlup/s measured in the smoke test) instead of ~3.5 min. results go to results_fb/
# the jobs only use the 85 nodes w 251 GB (select[... && maxmem < 260000]), so the nodes are identical
MODEL="XeonE5_2650v4"
CORES_PER_NODE=24
RESULTS_DIR="$PROJECT_DIR/results_fb"
MAP_1C_2NODES="rankfile_12+12"
MAP_1C_3NODES="rankfile_8+8+8"
# round robin as a grid rank file (see make_gridfile in config.sh): w 72 ranks on 3 nodes,
# --map-by node would keep the x and y neighbours of 6x4x3 on the same node
MAP_RR="grid"
# exp 2 grids: N = 72 x (1, 2, 4, 8), so every split of 24 and 72 ranks divides N exactly
# (the main plan uses N = 96 x (1, 2, 4, 8) for 32 and 96 ranks); round robin at 288 (main: 384)
EXP2_N="72 144 288 576"
RR_N=288

# dress rehearsal (hpc/fb_rehearsal.sh submits the fb jobs w FB_SMOKE=1): every run starts exactly
# as in the real job (same P, split, N, placement, nodes, memory) but w 2 sweeps, warm-up 1 (so that
# code path runs too) and 1 repeat. results go to results_fbsmoke/
# rehearsal and real runs never mix: rehearsal jobs are named rh_<job> by fb_rehearsal.sh, and
# FB_SMOKE must be set in exactly those jobs, else the job stops before doing anything
if [ -n "$LSB_JOBNAME" ] && [ -z "$DRY_RUN" ]; then
    case "$LSB_JOBNAME" in
        rh_*) [ -n "$FB_SMOKE" ] || { echo "rehearsal job $LSB_JOBNAME without FB_SMOKE=1: stopping" >&2; exit 1; } ;;
        *)    [ -z "$FB_SMOKE" ] || { echo "FB_SMOKE is set in the real job $LSB_JOBNAME: stopping" >&2; exit 1; } ;;
    esac
fi
if [ -n "$FB_SMOKE" ]; then
    RESULTS_DIR="$PROJECT_DIR/results_fbsmoke"
    REPEATS=1
    WARMUP=1
    sweeps_for() { echo 2; }
    [ -z "$DRY_RUN" ] && echo "REHEARSAL (FB_SMOKE=1): 2 sweeps, warm-up 1, 1 repeat -> $RESULTS_DIR"
fi
