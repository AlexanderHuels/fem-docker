# OpenCourant Core

## Version

- Release: latest-20261011
- Commit: cb760c206e346eff12161a2268b134ef9d48a4ef
- Architecture: amd64
- Precision: double precision (default)
- Base image: ghcr.io/opencourant/opencourant
- Base digest: sha256:31f53aab37da92e77831e6d276280cac34dfa9b415d3e3f7d495c3b07b2b8093

## Build

docker build -t ale10tech/opencourant-core:latest-20261011 images/opencourant-core

## Usage

OMP_NUM_THREADS=1 ~/fem-docker/scripts/run_opencourant.sh JOBNAME

## Verification

Date: 2026-12-13

- Installation: PASS
- Execution: PASS
- TWISBEAM numerical reference comparison: PASS
- Reference cycle: 16750
- Total cycles: 16796
- Starter errors: 0
- Starter warnings: 1 (100214, /IOFLAG)
- Engine: NORMAL TERMINATION
- Starter + Engine runtime: 11.30 s

Reference model:
qa-tests/miniqa/SMOKE_TEST/data/

The reference model is licensed under CC BY-NC 4.0
and is not redistributed in this repository.

## Limitations

- Numerical agreement verified at printed precision.
- Full upstream QA suite not executed.
- MPI and multithreading not verified.
- Postprocessing converter execution not verified.
