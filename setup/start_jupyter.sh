#!/usr/bin/env bash
# Start JupyterLab in the tutorial folder with the tutorial's virtual environment. Same as
#   cd ICISS_TCS_Tutorial && source env/bin/activate && jupyter lab
#
#   bash setup/start_jupyter.sh                  # opens a browser tab
#   bash setup/start_jupyter.sh --no-browser     # further options go to jupyter lab (WSL2, remote servers)
if [ -z "${BASH_VERSION:-}" ]; then echo "Run it with bash:  bash setup/start_jupyter.sh" >&2; exit 1; fi
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [ ! -e env/bin/python ]; then
  echo "No virtual environment in $ROOT/env: run  bash setup/install.sh  first (INSTALL.md)." >&2
  exit 1
fi
set +u
# shellcheck disable=SC1091
source env/bin/activate
set -u
if ! env/bin/python -c "import jupyterlab" >/dev/null 2>&1; then
  echo "JupyterLab is not installed in env/: run  bash setup/install.sh  (INSTALL.md)." >&2
  exit 1
fi
echo "Kernel Python: $ROOT/env/bin/python. Run 00_reference.ipynb first; stop Jupyter with Ctrl+C."
exec env/bin/python -m jupyterlab "$@"
