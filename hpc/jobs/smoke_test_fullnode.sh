#!/bin/bash
#BSUB -J smoke_test
#BSUB -q hpc
#BSUB -n 48
#BSUB -R "span[ptile=24]"
#BSUB -R "select[model == XeonE5_2650v4]"
#BSUB -R "rusage[mem=2GB]"
#BSUB -M 2GB
#BSUB -W 0:20
#BSUB -o results_smoke/lsf_smoke_fullnode_%J.out
#BSUB -e results_smoke/lsf_smoke_fullnode_%J.err
# Second functional test: 2 FULL nodes (2 sockets x 12 cores each, a node type that is
# usually free), like the real jobs hold full XeonGold6226R nodes.
#   - spread (--map-by socket) and compact inside a full node
#   - rank file over 2 nodes using both sockets (4 + 4, as Exp 1c)
#   - memory limit over ~90 s: one rank using ~5.4 GB with 2 GB per slot
# Submit from the project folder:  mkdir -p results_smoke && bsub < hpc/jobs/smoke_test_fullnode.sh
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
RESULTS_DIR="$PROJECT_DIR/results_smoke"
job_init smoke_test 2 24

run_case smokefull spread   8  "$MAP_SPREAD"  auto 64 20 1
run_case smokefull compact  8  "$MAP_COMPACT" auto 64 20 1
run_case smokefull spread   24 "$MAP_SPREAD"  auto 96 20 1
run_case smokefull rankfile 8  rankfile_4+4   auto 64 20 1
run_case smokefull memory   1  "$MAP_BLOCK"   auto 512 30 1

[ -n "$DRY_RUN" ] && exit 0
echo "=== failures"; cat "$OUT_DIR/failures.txt" 2>/dev/null || echo none
