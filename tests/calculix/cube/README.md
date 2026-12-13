# CalculiX analytical cube verification

Date: 2026-12-13

## Configuration

- CalculiX 2.23
- SPOOLES
- C3D8, full integration
- 1 CPU
- Units: N, mm, MPa

## Analytical reference

- Young's modulus: 210000 MPa
- Poisson's ratio: 0.3
- Force: 100 N
- Stress XX: 100 MPa
- Displacement X: 4.7619047619e-4 mm
- Transverse strain: -1.4285714286e-4
- Reaction force X: -100 N

## Verification

Installation: PASS
Execution: PASS
Analytical comparison: PASS

The reference.dat file contains the observed
CalculiX output from the successful verification run.

## Usage

OMP_NUM_THREADS=1 ~/fem-docker/scripts/run_ccx.sh cube

Run the command in a separate working directory
containing cube.inp.
