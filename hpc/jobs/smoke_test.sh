#!/bin/bash
#BSUB -J smoke_test
#BSUB -q hpc
#BSUB -n 8
#BSUB -R "span[ptile=4]"
#BSUB -R "rusage[mem=2GB]"
#BSUB -M 2GB
#BSUB -W 0:20
#BSUB -o results_smoke/lsf_smoke_test_%J.out
#BSUB -e results_smoke/lsf_smoke_test_%J.err
# small test to see everything works (not for results). 2 hosts x 4 slots, any cpu
# output in results_smoke/
# - modules, mpirun, env.txt, lscpu
# - check_parallel P = 8
# - all the placements (core/socket/node + rankfile 4+4)
# - memory: 1 rank with ~5.4 GB and 2 GB per slot, only works if -M is per host
#   (the real 1 rank runs need 37-45 GB so we need that)
# - STREAM + collect_results.py
# mkdir -p results_smoke && bsub < hpc/jobs/smoke_test.sh
cd "${LS_SUBCWD:-$PWD}" && source hpc/config.sh
RESULTS_DIR="$PROJECT_DIR/results_smoke"
job_init smoke_test 2 4

run_check 8 "$MAP_BLOCK"

run_case smoke block    8 "$MAP_BLOCK"  2x2x2 64 20 1
run_case smoke spread   8 "$MAP_SPREAD" auto  64 20 1
run_case smoke slabs_rr 8 "$MAP_RR"     8x1x1 64 20 1
run_case smoke rankfile 8 rankfile_4+4  auto  64 20 1
run_case smoke memory   1 "$MAP_BLOCK"  auto  512 2 1

[ -n "$DRY_RUN" ] && exit 0
if bash hpc/stream/build_stream.sh "$OUT_DIR/stream"; then
    OMP_NUM_THREADS=4 OMP_PLACES=cores OMP_PROC_BIND=spread "$OUT_DIR/stream" > "$OUT_DIR/stream_spread_t4.txt" 2>&1
    echo "STREAM: $(grep '^Triad' "$OUT_DIR/stream_spread_t4.txt")"
else
    echo "STREAM build FAILED" | tee -a "$OUT_DIR/failures.txt"
fi

python3 hpc/collect_results.py "$RESULTS_DIR"
echo "=== failures"; cat "$OUT_DIR/failures.txt" 2>/dev/null || echo none
echo "=== peak memory of the memory test (from the LSF log after the job): see results_smoke/lsf_*.out"
