#!/usr/bin/env bash
set -euo pipefail

if (( $# < 2 || $# > 4 )); then
    echo "Usage: run_explicit.sh SOLVER JOB [THREADS] [RANKS]"
    exit 2
fi

SOLVER="$1"
JOB="$2"
THREADS="${3:-1}"
RANKS="${4:-1}"

[[ $JOB =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ ]] || exit 2
[[ $THREADS =~ ^[1-9][0-9]*$ ]] || exit 2
[[ $RANKS =~ ^[1-9][0-9]*$ ]] || exit 2

case "$SOLVER" in
    opencourant)
        IMAGE="${OPENCOURANT_IMAGE:-ale10tech/opencourant-core:latest-20261011}"
        STARTER=starter
        ENGINE=engine
        MPI=engine_ompi
        ;;
    openradioss)
        IMAGE="${OPENRADIOSS_IMAGE:-ale10tech/openradioss-core:ubuntu24.04}"
        STARTER=starter_linux64_gf
        ENGINE=engine_linux64_gf
        MPI=engine_linux64_gf_ompi
        ;;
    *)
        echo "Unknown solver: $SOLVER"
        exit 2
        ;;
esac

for INPUT in "${JOB}_0000.rad" "${JOB}_0001.rad"; do
    if [[ ! -f "$INPUT" ]]; then
        echo "Missing input: $INPUT"
        exit 2
    fi
done

if (( THREADS * RANKS > $(env -u OMP_NUM_THREADS -u OMP_THREAD_LIMIT nproc) )); then
    echo "Requested more CPUs than available in VM"
    exit 2
fi

shopt -s nullglob
OLD=("${JOB}"_*.rst "${JOB}"_*.out)

if (( ${#OLD[@]} > 0 )); then
    echo "Use a fresh run directory."
    exit 2
fi

run_container() {
    docker run --rm \
        --user "$(id -u):$(id -g)" \
        -e HOME=/tmp \
        -e OMP_NUM_THREADS="$THREADS" \
        -e OMP_STACKSIZE=400m \
        -v "$PWD:/work" \
        -w /work \
        "$IMAGE" "$@"
}

echo "Solver=$SOLVER"
echo "Threads=$THREADS Ranks=$RANKS"
echo "Image=$IMAGE"

run_container "$STARTER" \
    -i "${JOB}_0000.rad" \
    -np "$RANKS" -nt "$THREADS" \
    2>&1 | tee starter.log

if (( RANKS == 1 )); then
    run_container "$ENGINE" \
        -i "${JOB}_0001.rad" \
        -nt "$THREADS" \
        2>&1 | tee engine.log
else
    run_container mpiexec \
        --bind-to none \
        -np "$RANKS" "$MPI" \
        -i "${JOB}_0001.rad" \
        -nt "$THREADS" \
        2>&1 | tee engine.log
fi

grep -q "NORMAL TERMINATION" engine.log || exit 3

echo "Engine completed."
