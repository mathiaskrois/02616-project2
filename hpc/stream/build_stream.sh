#!/bin/bash
# Compile the STREAM benchmark:  bash hpc/stream/build_stream.sh <output binary>
# Called from jobs/exp1a_ranks.sh on the compute node, so -march=native fits that CPU.
# Arrays of 100 M doubles (0.8 GB each) are far larger than the 2 x 22 MB L3.
src="$(dirname "$0")/stream.c"
out=${1:-"$(dirname "$0")/stream"}
[ -f "$src" ] || { echo "missing $src" >&2; exit 1; }
gcc -O3 -march=native -fopenmp -DSTREAM_ARRAY_SIZE=100000000 -DNTIMES=20 -mcmodel=medium \
    "$src" -o "$out"
