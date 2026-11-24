#!/bin/bash
# Run on the login node before submitting anything:  bash hpc/preflight.sh
# Checks the facts the job scripts rely on and warns about mismatches.
cd "$(dirname "$0")/.." && source hpc/config.sh
mkdir -p "$RESULTS_DIR"
warn=0

echo "=== Queue hpc limits (look for PROCLIMIT / HOSTLIMIT / slots per host)"
bqueues -l hpc | grep -iE "PROCLIMIT|HOSTLIMIT|PJOB|SLOT|RUNLIMIT|MEMLIMIT" -A1

echo
echo "=== Hosts with model $MODEL (lshosts: model string and ncpus)"
lshosts -w | awk -v m="$MODEL" 'NR == 1 || $3 == m && $8 == "Yes"'
nhosts=$(lshosts -w | awk -v m="$MODEL" '$3 == m && $8 == "Yes"' | wc -l)
if [ "$nhosts" -lt 3 ]; then
    echo "WARNING: fewer than 3 hosts with model '$MODEL'. Models available:"
    lshosts -w | awk 'NR > 1 {print $3}' | sort | uniq -c
    warn=1
fi

echo
echo "=== Job slots per host (bhosts MAX) for those hosts"
hosts=$(lshosts -w | awk -v m="$MODEL" '$3 == m && $8 == "Yes" {print $1}')
if [ -n "$hosts" ]; then
    bhosts -w $hosts
    maxslots=$(bhosts -w $hosts | awk 'NR > 1 {print $4}' | sort -n | head -1)
    if [ -n "$maxslots" ] && [ "$maxslots" != "-" ] && [ "$maxslots" -lt "$CORES_PER_NODE" ]; then
        echo "WARNING: only $maxslots job slots per host, the jobs assume $CORES_PER_NODE."
        echo "         The P lists and ptile values no longer match the report: stop and adapt."
        warn=1
    fi
fi

echo
echo "=== Modules: $MODULES"
if ( module purge >/dev/null 2>&1; module load $MODULES >/dev/null 2>&1 &&
     python3 -c "import sys, numpy, mpi4py; print('ok      python', sys.version.split()[0], 'numpy', numpy.__version__, 'mpi4py', mpi4py.__version__)" &&
     echo "ok      $(mpirun --version | head -1)" && echo "ok      $(gcc --version | head -1)" ); then
    :
else
    echo "MISSING modules or imports failed (module avail numpy mpi4py)"
    warn=1
fi

echo
echo "=== Files"
[ -f hpc/stream/stream.c ] && echo "ok      hpc/stream/stream.c" || { echo "MISSING hpc/stream/stream.c (see hpc/README.md)"; warn=1; }
[ -n "$R1_MLUPS" ] && echo "ok      R1_MLUPS=$R1_MLUPS" || echo "info    R1_MLUPS not set yet: submit jobs/00_setup.sh first"

echo
[ $warn -eq 0 ] && echo "PREFLIGHT OK" || echo "PREFLIGHT: fix the warnings above before submitting"
