#!/bin/bash
# compile STREAM:  bash hpc/stream/build_stream.sh <output>
# run on the compute node (from exp1a_ranks.sh) bc of -march=native
# 100M doubles = 0.8 GB per array, way bigger than L3
src="$(dirname "$0")/stream.c"
out=${1:-"$(dirname "$0")/stream"}
[ -f "$src" ] || { echo "missing $src" >&2; exit 1; }
gcc -O3 -march=native -fopenmp -DSTREAM_ARRAY_SIZE=100000000 -DNTIMES=20 -mcmodel=medium \
    "$src" -o "$out"
