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
