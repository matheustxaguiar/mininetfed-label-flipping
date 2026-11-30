#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
VENV="${MNIST_VENV:-$ROOT/.venv}"
"$PYTHON" -c 'import sys; assert sys.version_info >= (3,10), "Python>=3.10 necessário"'
"$PYTHON" -m venv --system-site-packages "$VENV"
"$VENV/bin/python" -m pip install --upgrade pip wheel
"$VENV/bin/python" -m pip install -r "$ROOT/requirements.txt"
# Expor módulos dos snapshots sem sobrescrever o comando de sistema /usr/local/bin/mn.
"$VENV/bin/python" - "$ROOT" <<'PYVENDOR'
import sys, sysconfig
from pathlib import Path
root=Path(sys.argv[1]).resolve()
paths=[root/'third_party/containernet',root/'third_party/mininet-wifi']
(Path(sysconfig.get_paths()['purelib'])/'mnist_vendor.pth').write_text('\n'.join(map(str,paths))+'\n')
PYVENDOR
"$VENV/bin/python" -m pip install --no-build-isolation --no-deps -e "$ROOT/third_party/mininetfed"
"$VENV/bin/python" -c 'from mininetfed.sim.net import MininetFed; from mininetfed.sim.nodes import FedClientNode; import numpy; print("Imports OK; NumPy", numpy.__version__)'
echo "Ambiente preparado: $VENV. Próximo passo: bash scripts/testar.sh"
