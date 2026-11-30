#!/usr/bin/env bash
set -Eeuo pipefail
BASE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$BASE/.." && pwd)"
CASE_DIR="$BASE/MNIST"
PY="${MNIST_PYTHON:-$ROOT/.venv/bin/python}"
MODE="${1:-smoke}"
case "$MODE" in
 smoke) CLIENTS=4; TRAIN=4000; TEST=1000; DATA="$CASE_DIR/prepared/p0-quick-seed42" ;;
 pilot8|matrix) CLIENTS=8; TRAIN=60000; TEST=10000; DATA="$CASE_DIR/prepared/seed42-n8-exact" ;;
 *) echo 'Uso: bash implementacao/EXECUTAR_ATAQUES.sh [smoke|pilot8|matrix]'; exit 2 ;;
esac
[[ -x "$PY" ]] || { echo 'Execute bash scripts/instalar.sh ou defina MNIST_PYTHON com caminho absoluto.'; exit 1; }
[[ -n "${DISPLAY:-}" ]] || { echo 'Execute em Linux com sessão gráfica, xterm e DISPLAY.'; exit 1; }
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/matplotlib-mininetfed}"
mkdir -p "$BASE/logs"
STAMP="$(date +%Y%m%dT%H%M%S)-$$"
exec > >(tee "$BASE/logs/ataques-$MODE-$STAMP.log") 2>&1
trap 'echo "Falha na linha $LINENO. Preserve logs, runs e err.txt."' ERR
"$PY" -m pytest -q "$CASE_DIR/tests"
if [[ ! -e "$DATA" ]]; then
 "$PY" "$CASE_DIR/prepare_data.py" --download --output "$DATA" --clients "$CLIENTS" --seed 42 --train-limit "$TRAIN" --test-limit "$TEST"
fi
"$PY" "$CASE_DIR/validar_p0.py" partitions "$DATA" --train "$TRAIN" --test "$TEST"
"$PY" "$CASE_DIR/run_attacks.py" "$MODE" --data-dir "$DATA" --preflight-only
sudo -v
sudo docker info --format '{{.ServerVersion}}'
sudo ovs-vsctl show
command -v xterm
{ date --iso-8601=seconds; uname -a; lscpu; free -h; "$PY" -m pip freeze; } > "$BASE/logs/ambiente-$STAMP.txt"
sudo --preserve-env=DISPLAY,XAUTHORITY env PATH="$BASE/bin:$(dirname "$PY"):$PATH" \
 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MNIST_TERMINAL_FONT_SIZE="${MNIST_TERMINAL_FONT_SIZE:-12}" \
 "$PY" "$CASE_DIR/run_attacks.py" "$MODE" --data-dir "$DATA"
