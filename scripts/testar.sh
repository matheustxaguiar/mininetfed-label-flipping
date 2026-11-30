#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${MNIST_PYTHON:-$ROOT/.venv/bin/python}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/matplotlib-mininetfed}"
"$PY" -m pytest -q "$ROOT/implementacao/MNIST/tests"
