#!/usr/bin/env bash
set -euo pipefail

IMAGE="${CCX_IMAGE:-ale10tech/calculix-core:ccx2.23-spoolesmt-ubuntu24.04}"
THREADS="${OMP_NUM_THREADS:-1}"

if [ "$#" -ne 1 ]; then
    echo "Usage: run_ccx.sh <jobname_without_inp>"
    exit 1
fi

JOBNAME="${1%.inp}"

if [ ! -f "${JOBNAME}.inp" ]; then
    echo "ERROR: ${JOBNAME}.inp not found"
    exit 2
fi

exec docker run --rm \
    --user "$(id -u):$(id -g)" \
    -e OMP_NUM_THREADS="$THREADS" \
    -v "$PWD:/work" \
    -w /work \
    --entrypoint ccx \
    "$IMAGE" \
    -i "$JOBNAME"
