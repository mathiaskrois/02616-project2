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
# Small functional test of the whole pipeline (not a measurement): 2 hosts x 4 slots,
# any CPU model, so it starts quickly. Results go to results_smoke/, not results/.
#   - modules, mpirun under LSF, env.txt and lscpu of both hosts
#   - correctness: every split of P = 8 against the sequential code
#   - every placement used in the experiments: --map-by core / socket / node and a
#     rank file over 2 hosts (4 + 4), explicit and automatic splits
#   - memory limit: one rank using ~5.4 GB with 2 GB per slot (4 slots on its host).
#     It survives only if -M is applied per host (4 x 2 GB = 8 GB), as the real
#     one-rank runs (37-45 GB at 10 GB per slot) assume.
#   - STREAM build and a short run, then collect_results.py
# Submit from the project folder:  mkdir -p results_smoke && bsub < hpc/jobs/smoke_test.sh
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
