#!/usr/bin/env bash
set -euo pipefail

IMAGE="${OPENCOURANT_IMAGE:-ale10tech/opencourant-core:latest-20261011}"
THREADS="${OMP_NUM_THREADS:-1}"

if [ "$#" -ne 1 ]; then
    echo "Usage: run_opencourant.sh <jobname>"
    exit 1
fi

JOBNAME="$1"
STARTER="${JOBNAME}_0000.rad"
ENGINE="${JOBNAME}_0001.rad"

for INPUT in "$STARTER" "$ENGINE"; do
    if [ ! -f "$INPUT" ]; then
        echo "ERROR: $INPUT not found"
        exit 2
    fi
done

run_container() {
    docker run --rm \
        --user "$(id -u):$(id -g)" \
        -e OMP_NUM_THREADS="$THREADS" \
        -e OMP_STACKSIZE=400m \
        -v "$PWD:/work" \
        -w /work \
        "$IMAGE" "$@"
}

echo "=== OpenCourant Starter ==="
run_container starter -i "$STARTER" -np 1

echo "=== OpenCourant Engine ==="
run_container engine -i "$ENGINE"

echo "=== Solver commands completed ==="
